#!/usr/bin/env python3
"""33ai.top 真代理验证：用每个节点当代理去访问外国网站，通了才保留。

只在有真实网络的地方跑（GitHub Actions，见 .github/workflows/validate.yml）。
本机沙箱跑不了：沙箱出口会接管任意公网 TCP，连不存在的 IP 都 0ms
"接通"，sing-box 在这里测出来的全是假的。

输入：output/nodes.json（HTTP 初筛通过的节点）+ sub/v2ray.txt
（base64 的重命名后链接，两者顺序一一对应）。
流程：对每个节点生成一个 sing-box 配置（该节点为唯一 outbound，
本地 mixed 入口 127.0.0.1:PORT），启动 sing-box，用 curl 经该入口拉
https://www.google.com 和 https://www.youtube.com，两个都返回 200
且拿到页面才算通过；另拉 https://api.ipify.org 记出口 IP（只记录，
不计入通过与否）。
输出：只保留通过的节点，重写 output/nodes.json（追加 real_* 字段）、
output/real_validation.json（逐节点结果）、sub/v2ray.txt、output/clash.yaml
及 sub/ 下的订阅副本；summary.json 追加 real_* 统计。
失败、超时、sing-box 起不来的节点一律不保留，不静默：结果文件里有
每条失败原因。

用法（Actions 里）：
  python3 validate_real.py --workers 20
本地只校验链接转 sing-box 配置（不启动 sing-box）：
  python3 validate_real.py --check-config-only --limit 5
"""
import argparse
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output")
sys.path.insert(0, BASE)
from fetch_nodes import parse_line, clash_proxy  # noqa: E402  (import only; main() not run)

GOOGLE_URL = "https://www.google.com"
YOUTUBE_URL = "https://www.youtube.com"
IPIFY_URL = "https://api.ipify.org"
PER_URL_TIMEOUT = 12


def link_to_outbound(node):
    """Parsed node dict (from fetch_nodes.parse_line) -> sing-box outbound."""
    proto = node["protocol"]
    host, port = node["host"], node["port"]
    if proto == "vmess":
        j = node["extra"]
        ob = {"type": "vmess", "tag": "node", "server": host, "server_port": port,
              "uuid": j.get("id", ""), "alter_id": int(j.get("aid") or 0),
              "security": j.get("scy") or "auto"}
        net = j.get("net") or "tcp"
        if net == "ws":
            ob["transport"] = {"type": "ws", "path": j.get("path") or "/",
                               "headers": {"Host": j.get("host") or host}}
        elif net == "grpc":
            ob["transport"] = {"type": "grpc", "service_name": j.get("path") or ""}
        if (j.get("tls") or "") == "tls":
            ob["tls"] = {"enabled": True, "server_name": j.get("sni") or j.get("host") or host}
        return ob
    if proto == "vless":
        ex = node["extra"]
        q = ex.get("query", {})
        ob = {"type": "vless", "tag": "node", "server": host, "server_port": port,
              "uuid": ex.get("user", "")}
        if q.get("flow"):
            ob["flow"] = q["flow"]
        net = q.get("type") or "tcp"
        if net == "ws":
            ob["transport"] = {"type": "ws", "path": q.get("path") or "/",
                               "headers": {"Host": q.get("host") or host}}
        elif net == "grpc":
            ob["transport"] = {"type": "grpc", "service_name": q.get("serviceName") or ""}
        if q.get("security") == "reality":
            ob["tls"] = {"enabled": True, "server_name": q.get("sni") or host,
                         "reality": {"enabled": True, "public_key": q.get("pbk", ""),
                                     "short_id": q.get("sid", "")}}
        elif q.get("security") == "tls":
            ob["tls"] = {"enabled": True, "server_name": q.get("sni") or host}
        return ob
    if proto == "trojan":
        ex = node["extra"]
        q = ex.get("query", {})
        ob = {"type": "trojan", "tag": "node", "server": host, "server_port": port,
              "password": ex.get("user", ""),
              "tls": {"enabled": True, "server_name": q.get("sni") or host}}
        return ob
    if proto == "ss":
        ex = node["extra"]
        return {"type": "shadowsocks", "tag": "node", "server": host, "server_port": port,
                "method": ex.get("cipher") or "aes-128-gcm",
                "password": ex.get("password") or ""}
    raise ValueError(f"unsupported protocol {proto}")


def curl_via_proxy(proxy_port, url, timeout=PER_URL_TIMEOUT):
    """curl through the sing-box mixed inbound; return (http_code, ms, body_snippet)."""
    t0 = time.time()
    try:
        r = subprocess.run(
            ["curl", "-s", "-m", str(timeout), "-o", "/dev/stdout", "-w", "\n%{http_code}",
             "--proxy", f"http://127.0.0.1:{proxy_port}", url],
            capture_output=True, text=True, timeout=timeout + 5)
        ms = (time.time() - t0) * 1000
        out = r.stdout or ""
        code = out.rsplit("\n", 1)[-1].strip() if "\n" in out else ""
        body = out[:200]
        return code, round(ms, 1), body
    except Exception as e:
        return "000", round((time.time() - t0) * 1000, 1), f"curl error: {e}"


def wait_port(port, timeout=8):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def test_one(args):
    idx, name, link, sing_box, base_port, require_youtube = args
    node = parse_line(link)
    if not node:
        return {"index": idx, "name": name, "ok": False, "error": "link unparsable"}
    node["name"] = name
    try:
        outbound = link_to_outbound(node)
    except Exception as e:
        return {"index": idx, "name": name, "ok": False, "error": f"outbound build: {e}"}
    port = base_port + (idx % 200)
    cfg = {"log": {"level": "error"},
           "inbounds": [{"type": "mixed", "tag": "in", "listen": "127.0.0.1", "listen_port": port}],
           "outbounds": [outbound, {"type": "direct", "tag": "direct"}],
           "route": {"final": "node"}}
    tmpdir = tempfile.mkdtemp(prefix="sb33ai-")
    cfg_path = os.path.join(tmpdir, "config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    proc = subprocess.Popen([sing_box, "run", "-c", cfg_path, "-D", tmpdir],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_port(port, timeout=8):
            return {"index": idx, "name": name, "ok": False, "error": "sing-box did not listen"}
        g_code, g_ms, g_body = curl_via_proxy(port, GOOGLE_URL)
        y_code, y_ms, _ = curl_via_proxy(port, YOUTUBE_URL)
        ip_code, _, ip_body = curl_via_proxy(port, IPIFY_URL, timeout=8)
        ip = ip_body.strip().splitlines()[0] if ip_code == "200" else ""
        ok = (g_code == "200" and "google" in g_body.lower()) and (
            (not require_youtube) or y_code == "200")
        err = "" if ok else f"google={g_code} youtube={y_code}"
        return {"index": idx, "name": name, "ok": ok, "error": err,
                "google_ms": g_ms, "youtube_ms": y_ms, "google_code": g_code,
                "youtube_code": y_code, "exit_ip": ip}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0, help="only test first N nodes (0 = all)")
    ap.add_argument("--sing-box", default=os.environ.get("SING_BOX", "sing-box"))
    ap.add_argument("--base-port", type=int, default=18080)
    ap.add_argument("--require-youtube", action="store_true", default=True)
    ap.add_argument("--no-require-youtube", dest="require_youtube", action="store_false")
    ap.add_argument("--check-config-only", action="store_true",
                    help="only convert links to sing-box outbounds, do not run sing-box")
    args = ap.parse_args()

    with open(os.path.join(OUT, "nodes.json"), encoding="utf-8") as f:
        nodes = json.load(f)
    with open(os.path.join(BASE, "sub", "v2ray.txt"), encoding="utf-8") as f:
        links = base64.b64decode(f.read()).decode("utf-8").strip().splitlines()
    if len(nodes) != len(links):
        print(f"ABORT: nodes.json has {len(nodes)} entries but sub/v2ray.txt has {len(links)} links",
              file=sys.stderr)
        return 2
    if args.limit:
        nodes, links = nodes[:args.limit], links[:args.limit]
    print(f"testing {len(nodes)} nodes (workers={args.workers}, require_youtube={args.require_youtube})")

    if args.check_config_only:
        ok_n, bad = 0, []
        for i, (n, link) in enumerate(zip(nodes, links)):
            parsed = parse_line(link)
            try:
                link_to_outbound(parsed)
                ok_n += 1
            except Exception as e:
                bad.append((n["name"], str(e)))
        print(f"config conversion: {ok_n}/{len(nodes)} ok")
        for name, e in bad[:20]:
            print(f"  BAD {name}: {e}")
        return 0 if ok_n == len(nodes) else 1

    sing_box = shutil.which(args.sing_box) or args.sing_box
    if not shutil.which(args.sing_box):
        print(f"ABORT: sing-box binary not found: {args.sing_box} "
              "(install it first; see .github/workflows/validate.yml)", file=sys.stderr)
        return 2

    jobs = [(i, n["name"], links[i], sing_box, args.base_port, args.require_youtube)
            for i, n in enumerate(nodes)]
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for r in as_completed([ex.submit(test_one, j) for j in jobs]):
            res = r.result()
            results.append(res)
            if len(results) % 50 == 0:
                print(f"  ... {len(results)}/{len(jobs)} tested, "
                      f"passing so far: {sum(1 for x in results if x['ok'])}", flush=True)
    results.sort(key=lambda x: x["index"])
    passed = [r for r in results if r["ok"]]
    print(f"real proxy validation: {len(passed)}/{len(results)} passed "
          f"({len(passed)/max(1, len(results))*100:.1f}%)")

    with open(os.path.join(OUT, "real_validation.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                   "tested": len(results), "passed": len(passed),
                   "require_youtube": args.require_youtube,
                   "results": results}, f, ensure_ascii=False, indent=2)

    # keep only passing nodes, in original order; rebuild subscriptions
    keep = {r["index"] for r in passed}
    by_index = {r["index"]: r for r in results}
    kept_nodes, kept_links = [], []
    for i, n in enumerate(nodes):
        if i not in keep:
            continue
        r = by_index[i]
        n = dict(n)
        n["real_ok"] = True
        n["real_latency_ms"] = r["google_ms"]
        n["real_google_ms"] = r["google_ms"]
        n["real_youtube_ms"] = r["youtube_ms"]
        n["real_exit_ip"] = r.get("exit_ip", "")
        n["latency_ms"] = r["google_ms"]
        kept_nodes.append(n)
        kept_links.append(links[i])
    with open(os.path.join(OUT, "nodes.json"), "w", encoding="utf-8") as f:
        json.dump(kept_nodes, f, ensure_ascii=False, indent=2)
    b64sub = base64.b64encode("\n".join(kept_links).encode()).decode() if kept_links else ""
    with open(os.path.join(OUT, "sub-v2ray.txt"), "w", encoding="utf-8") as f:
        f.write(b64sub)
    try:
        import yaml
        parsed_kept = []
        for link in kept_links:
            nd = parse_line(link)
            nd["name"] = kept_nodes[len(parsed_kept)]["name"]
            parsed_kept.append(nd)
        names = [n["name"] for n in parsed_kept]
        clash = {"port": 7890, "socks-port": 7891, "allow-lan": False,
                 "mode": "rule", "log-level": "info",
                 "proxies": [clash_proxy(n) for n in parsed_kept],
                 "proxy-groups": [
                     {"name": "自动选择", "type": "url-test", "proxies": names,
                      "url": "http://www.gstatic.com/generate_204", "interval": 300, "tolerance": 50},
                     {"name": "故障转移", "type": "fallback", "proxies": names,
                      "url": "http://www.gstatic.com/generate_204", "interval": 300},
                     {"name": "PROXY", "type": "select",
                      "proxies": ["自动选择", "故障转移", "DIRECT"] + names}],
                 "rules": ["MATCH,PROXY"]}
        with open(os.path.join(OUT, "clash.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(clash, f, allow_unicode=True, sort_keys=False)
    except Exception as e:
        print(f"[clash] yaml regeneration failed: {e}", file=sys.stderr)
    for src, dst in [("sub-v2ray.txt", "v2ray"), ("sub-v2ray.txt", "v2ray.txt"),
                     ("clash.yaml", "clash"), ("clash.yaml", "clash.yaml")]:
        shutil.copyfile(os.path.join(OUT, src), os.path.join(BASE, "sub", dst))
    summary_path = os.path.join(OUT, "summary.json")
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as f:
            summary = json.load(f)
        summary["real_tested"] = len(results)
        summary["real_ok"] = len(passed)
        summary["real_rate"] = round(len(passed) / max(1, len(results)) * 100, 1)
        summary["sub_nodes"] = len(kept_nodes)
        summary["probe"] = "sing-box real proxy: google.com + youtube.com via node"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"kept {len(kept_nodes)} nodes; subscriptions rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
