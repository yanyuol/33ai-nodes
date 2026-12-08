#!/usr/bin/env python3
"""33ai.top 中国侧可达检查：测“中国 -> 节点”这一段，再与 sing-box
“节点 -> Google/YouTube”拼成完整链路。

背景（2026-12-08，boss 在中国实测线上 19 条全部连不上）：Actions 的
sing-box 验证只证明了节点能访问 Google/YouTube（runner 在美国/欧洲），
完全没测“中国 -> 节点”这一段——而这才是 boss 真正用的那一段。

方法：ping.pe（https://ping.pe，170+ 探针，其中中国大陆 13 个：
成都/重庆/广州/南京/上海 Tencent，江苏电信/移动/联通，丽水电信/
联通/移动，青岛/上海 Aliyun）。对每个节点做一次 TCP 端口检查，
中国大陆探针 >= 2 个通才算过。端口不限 443（boss 2026-12-08 纠正：
2053、8443、2096、25555 等只要中国侧能通就留）；地区偏好
HK/TW/JP/SG/KR 只影响排序，不淘汰。

ping.pe 的调用方式（2026-12-08 实测，逆向站内 JS）：
  1. GET https://ping.pe/，从内联 JS 取 antiflood cookie 值；
  2. GET https://tcp.ping.pe/<host>:<port>?browsercheck=ok（带 cookie），
     页内含 taskStartToken（JWT，绑定本次请求的出口 IP，有效期约 15 分钟）
     与 170 个探针的行（data-pinger-id / data-location / data-provider）；
  3. POST https://tcp.ping.pe/ajax_startTask_v1.php
     （form: query=<host:port>, start_token=<token>，带 Origin +
     X-Requested-With 头），返回 stream_id；
  4. 轮询 GET /ajax_getPingResults_v2.php?type=tcp&totalPolls=N&stream_id=...
     直到 outstandingNodeCount == 0；每项 result：0=成功（无延迟）、
     1=失败、>1=成功（延迟，微秒）；
  5. GET /ajax_stopTask.php?stream_id=... 释放服务端流（站内 JS 在
     beforeunload 时做，不调会占着流、很快报
     "Unable to create TCP stream for this client"）。
关键：整流程必须走同一条 TCP 连接——start_token 绑定了取页那次请求的
出口 IP，换连接（出口 IP 轮换）就会报 "Invalid start token"。所以用
http.client 的持久 CONNECT 隧道（Actions 里直连；本机沙箱走
https_proxy 环境代理）完成全部请求，绝不用每请求一次的 curl。
ping.pe 有单客户端并发流限制：严格串行，每节点之间 sleep 10 秒，
失败重试最多 3 次（退避 30/60 秒）。

输入：output/nodes.json（validate_real.py 已筛过的真验证节点）+
sub/v2ray.txt（base64 重命名后链接，两者顺序一一对应）。
输出：只保留中国侧通过的节点，重写 output/nodes.json（追加 china_*
字段）、output/china_check.json（逐节点 13 个中国探针明细）、
sub/v2ray.txt、output/clash.yaml 及 sub/ 下的订阅副本；
summary.json 追加 china_* 统计；排序：HK/TW/JP/SG/KR 优先，其次按
中国侧通过探针数降序、real_latency 升序。

诚实局限（写进报告，不要夸大）：
- ping.pe 只做 TCP connect，不做 TLS 握手。TCP 通只证明 IP:端口没被
  封，不等于 VLESS/VMess 握手一定能过墙：SNI 特征仍可能被 RST，
  域名解析在中国也可能被污染。最终以 boss 在自己电脑上的实测为准。
- 探针是机房节点（腾讯云/阿里云等），不是住宅宽带；住宅宽带的
  封锁情况可能更严。曾试过一个上海电信住宅探针的第三方免费
  API（china-reach-audit，2026-12-08），对 8.6.112.0:443 三次都报
  blocked_or_unreachable，但每次都带 cold_start_failure，结论不可信，
  未采用；check-host.net 无中国大陆节点（其 /locations 端点全部 404，
  check-tcp 接口在本机还会超时），itdog.cn 自 2026-10 起所有任务端点
  强制点选人机验证、不能进无人值守流水线，只能人工抽查。
- 真正的中国大陆 sing-box 全链路测试目前没有免费可靠的渠道：
  GitHub Actions 没有中国区 runner；阿里云/腾讯云免费试用要 boss
  本人实名认证（身份证）且只有 1-3 个月；所以现阶段是两段拼接
  （中国侧 TCP + 节点侧 Google/YouTube），不是端到端实测。

用法（Actions 里）：
  python3 china_check.py
本地只测前 N 个（本机沙箱走 https_proxy 隧道，同样能跑）：
  python3 china_check.py --limit 3
"""
import argparse
import base64
import http.client
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output")
sys.path.insert(0, BASE)
from fetch_nodes import parse_line, clash_proxy  # noqa: E402  (import only; main() not run)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
PING_HOST = "tcp.ping.pe"
MIN_CHINA_OK_DEFAULT = 2
PREFERRED_REGIONS = {"HK", "TW", "JP", "SG", "KR"}


def fresh_antiflood():
    """GET https://ping.pe/ (curl, works in Actions and in the sandbox) and
    extract the antiflood cookie value from the inline JS."""
    try:
        r = subprocess.run(["curl", "-s", "-m", "20", "-A", UA, "https://ping.pe/"],
                           capture_output=True, timeout=30)
        m = re.search(rb"antiflood=([a-f0-9]+)", r.stdout)
        return m.group(1).decode() if m else None
    except Exception:
        return None


class PingPe:
    """One persistent HTTPS connection to tcp.ping.pe.

    In GitHub Actions: direct. In the sandbox: through https_proxy
    (CONNECT tunnel) so the whole flow keeps one egress IP.
    """

    def __init__(self, cookie):
        proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or ""
        u = urllib.parse.urlparse(proxy) if proxy else None
        ctx = ssl.create_default_context()
        if u and u.hostname:
            self.conn = http.client.HTTPSConnection(u.hostname, u.port or 3128,
                                                    timeout=30, context=ctx)
            headers = {}
            if u.username:
                auth = base64.b64encode(
                    f"{urllib.parse.unquote(u.username)}:"
                    f"{urllib.parse.unquote(u.password or '')}".encode()).decode()
                headers["Proxy-Authorization"] = "Basic " + auth
            self.conn.set_tunnel(PING_HOST, 443, headers=headers or None)
        else:
            self.conn = http.client.HTTPSConnection(PING_HOST, 443,
                                                    timeout=30, context=ctx)
        self.cookies = {"antiflood": cookie} if cookie else {}

    def req(self, method, path, body=None, headers=None, follow=True):
        h = {"User-Agent": UA, "Accept": "text/html,application/json,*/*",
             "Referer": f"https://{PING_HOST}/"}
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if headers:
            h.update(headers)
        self.conn.request(method, path, body=body, headers=h)
        resp = self.conn.getresponse()
        data = resp.read()
        if follow and resp.status in (301, 302, 303, 307, 308):
            loc = resp.getheader("Location") or ""
            if loc.startswith(f"https://{PING_HOST}"):
                loc = loc[len(f"https://{PING_HOST}"):]
            if loc:
                return self.req("GET", loc, follow=True)
        return resp.status, data

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


def check_one(target, cookie):
    """TCP check for one host:port. Returns dict with china probe results."""
    pe = PingPe(cookie)
    try:
        st, page = pe.req("GET", f"/{target}?browsercheck=ok")
        page = page.decode("utf-8", "ignore")
        if st != 200 or "Unable to validate browser" in page:
            return {"target": target, "error": f"check page status {st}"}
        tm = re.search(r'var taskStartToken = "([^"]+)"', page)
        if not tm:
            return {"target": target, "error": "no taskStartToken"}
        token = tm.group(1)
        nodes = {}
        for attrs, _row in re.findall(r'<tr([^>]*)>(.*?)</tr>', page, re.S):
            mm = re.search(r"data-pinger-id='([^']+)'\s+data-location='([^']+)'"
                           r"\s+data-provider='([^']+)'", attrs)
            if mm:
                nodes[mm.group(1)] = (mm.group(2), mm.group(3))
        body = urllib.parse.urlencode({"query": target, "start_token": token})
        st, data = pe.req("POST", "/ajax_startTask_v1.php", body=body,
                          headers={"Content-Type": "application/x-www-form-urlencoded",
                                   "X-Requested-With": "XMLHttpRequest",
                                   "Origin": f"https://{PING_HOST}",
                                   "Referer": f"https://{PING_HOST}/{target}?browsercheck=ok"})
        try:
            payload = json.loads(data.decode("utf-8", "ignore"))
        except Exception:
            return {"target": target, "error": f"start task bad response http {st}"}
        if not payload.get("ok"):
            return {"target": target, "error": f"start rejected: {payload.get('error')}"}
        sid = payload["data"]["stream_id"]
        interval = payload["data"].get("interval_s") or 3
        results = {}
        try:
            for poll in range(20):
                time.sleep(interval)
                st, data = pe.req(
                    "GET", "/ajax_getPingResults_v2.php"
                           f"?type=tcp&totalPolls={poll}&stream_id={sid}",
                    headers={"X-Requested-With": "XMLHttpRequest",
                             "Referer": f"https://{PING_HOST}/{target}?browsercheck=ok"})
                try:
                    js = json.loads(data.decode("utf-8", "ignore"))
                except Exception:
                    continue
                for item in js.get("data", []):
                    results[item["node_id"]] = item["result"]
                if js.get("state", {}).get("outstandingNodeCount") == 0:
                    break
        finally:
            try:
                pe.req("GET", f"/ajax_stopTask.php?stream_id={sid}",
                       headers={"X-Requested-With": "XMLHttpRequest"})
            except Exception:
                pass
        china = {}
        for nid, res in results.items():
            loc, isp = nodes.get(nid, ("?", "?"))
            if loc.startswith("China"):
                china[nid] = {"location": loc, "isp": isp, "ok": res != 1,
                              "latency_ms": round(res / 1000, 2) if res != 1 else None}
        return {"target": target, "china": china,
                "china_ok": sum(1 for v in china.values() if v["ok"]),
                "china_total": len(china),
                "global_ok": sum(1 for v in results.values() if v != 1),
                "global_total": len(results)}
    finally:
        pe.close()


def check_with_retries(target, cookie, max_attempts=3, backoff=(30, 60)):
    last = None
    for attempt in range(1, max_attempts + 1):
        try:
            r = check_one(target, cookie)
        except Exception as e:
            r = {"target": target, "error": f"exception: {e}"}
        if not r.get("error"):
            return r
        last = r
        print(f"    attempt {attempt} failed: {str(r['error'])[:120]}", flush=True)
        if attempt < max_attempts:
            time.sleep(backoff[min(attempt - 1, len(backoff) - 1)])
    return last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only check first N nodes (0 = all)")
    ap.add_argument("--min-china-ok", type=int, default=MIN_CHINA_OK_DEFAULT,
                    help="China probes that must succeed to keep a node (default 2 of 13)")
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--sleep-between", type=float, default=10,
                    help="seconds between nodes (ping.pe stream limit)")
    args = ap.parse_args()

    with open(os.path.join(OUT, "nodes.json"), encoding="utf-8") as f:
        nodes = json.load(f)
    with open(os.path.join(BASE, "sub", "v2ray.txt"), encoding="utf-8") as f:
        links = base64.b64decode(f.read()).decode("utf-8").strip().splitlines()
    if len(nodes) != len(links):
        print(f"ABORT: nodes.json has {len(nodes)} entries but sub/v2ray.txt has "
              f"{len(links)} links", file=sys.stderr)
        return 2
    if args.limit:
        nodes, links = nodes[:args.limit], links[:args.limit]
    print(f"china reachability check: {len(nodes)} nodes "
          f"(min {args.min_china_ok} of 13 China probes, port-agnostic)")

    cookie = fresh_antiflood()
    if not cookie:
        print("WARN: no antiflood cookie from ping.pe homepage, proceeding anyway",
              file=sys.stderr)
    results = []
    for i, n in enumerate(nodes):
        target = f"{n['host']}:{n['port']}"
        print(f"  [{i+1}/{len(nodes)}] {target} ({n['name']})", flush=True)
        r = check_with_retries(target, cookie, max_attempts=args.max_attempts)
        r["index"] = i
        r["name"] = n["name"]
        results.append(r)
        if r.get("error"):
            print(f"    ERROR, will drop: {str(r['error'])[:120]}", flush=True)
        else:
            print(f"    china {r['china_ok']}/{r['china_total']}  "
                  f"global {r['global_ok']}/{r['global_total']}", flush=True)
        if i < len(nodes) - 1:
            time.sleep(args.sleep_between)

    with open(os.path.join(OUT, "china_check.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                   "method": "ping.pe TCP check, 13 mainland China probes",
                   "min_china_ok": args.min_china_ok,
                   "limit": "TCP connect only: a pass means the IP:port is reachable "
                            "from China, NOT that a VLESS/VMess handshake will survive "
                            "the firewall (SNI RST still possible). Final check is the "
                            "user testing on their own machine in China.",
                   "results": results}, f, ensure_ascii=False, indent=2)

    keep_idx = {r["index"] for r in results
                if not r.get("error") and r.get("china_ok", 0) >= args.min_china_ok}
    by_index = {r["index"]: r for r in results}
    kept_nodes, kept_links = [], []
    for i, n in enumerate(nodes):
        if i not in keep_idx:
            continue
        r = by_index[i]
        n = dict(n)
        n["china_ok"] = True
        n["china_ok_count"] = r["china_ok"]
        n["china_probes"] = r["china_total"]
        n["china_checked_at"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        kept_nodes.append(n)
        kept_links.append(links[i])
    # soft sort only: preferred regions first, then more China probes, then faster
    def sort_key(n):
        pref = 0 if n.get("countryCode") in PREFERRED_REGIONS else 1
        return (pref, -(n.get("china_ok_count") or 0), n.get("real_latency_ms") or 1e9)
    order = sorted(range(len(kept_nodes)), key=lambda k: sort_key(kept_nodes[k]))
    kept_nodes = [kept_nodes[k] for k in order]
    kept_links = [kept_links[k] for k in order]

    print(f"china check: {len(kept_nodes)}/{len(nodes)} kept "
          f"({len(kept_nodes)/max(1, len(nodes))*100:.1f}%)")
    print("  dropped:", ", ".join(
        f"{nodes[r['index']]['name']}({r.get('china_ok', 0)}/13)"
        for r in results if r["index"] not in keep_idx))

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
        shutil_copy = os.path.join(OUT, src)
        import shutil
        shutil.copyfile(shutil_copy, os.path.join(BASE, "sub", dst))
    summary_path = os.path.join(OUT, "summary.json")
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as f:
            summary = json.load(f)
        summary["china_tested"] = len(results)
        summary["china_ok"] = len(kept_nodes)
        summary["china_rate"] = round(len(kept_nodes) / max(1, len(results)) * 100, 1)
        summary["china_min_probes"] = args.min_china_ok
        summary["sub_nodes"] = len(kept_nodes)
        summary["china_probe"] = ("ping.pe TCP check from 13 mainland China probes; "
                                  "TCP pass != VLESS handshake pass (see china_check.json)")
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"kept {len(kept_nodes)} nodes; subscriptions rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
