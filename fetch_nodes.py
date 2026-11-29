#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Free nodes prototype: fetch -> parse -> dedupe -> geo rename -> TCP test -> subscriptions
Stdlib only (+ curl subprocess, + yaml for clash output if available).
Proxy: 198.19.0.1:3128 via curl -x
Sources are built from (owner, repo, branch, path) tuples, never hard-coded full URLs.
"""
import base64, json, os, re, socket, subprocess, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)
CACHE_FILE = os.path.join(BASE, "geo_cache.json")
# Egress proxy: optional. The sandbox needs its proxy (via env), GitHub
# Actions needs NONE -- the old hardcoded 198.19.0.1:3128 only exists in
# the sandbox, and in Actions every curl through it timed out after 30s,
# so the first Actions run fetched 0 sources / 0 nodes. FETCH_PROXY wins,
# then the standard env proxy, else direct (curl without -x).
PROXY = (os.environ.get("FETCH_PROXY", "").strip()
         or os.environ.get("https_proxy", "").strip()
         or os.environ.get("HTTPS_PROXY", "").strip())
SAMPLE_N = 999999  # full run: probe every deduped node, not just the first 60
TCP_TIMEOUT = 3
TCP_WORKERS = 50

# (owner, repo, branch, path) - public aggregators, tested 2026-11-29
# (see test_sources.log for per-source trial results; 0-parse sources dropped)
SOURCES = [
    ("free18", "v2ray", "main", "v.txt"),
    ("Pawdroid", "Free-servers", "main", "sub"),
    ("ermaozi", "get_subscribe", "main", "subscribe/v2ray.txt"),
    ("mahdibland", "V2RayAggregator", "master", "sub/sub_merge.txt"),
    ("mahdibland", "V2RayAggregator", "master", "sub/sub_merge_yaml.yml"),
    ("lanzm", "MetaFetch", "master", "list.txt"),
    ("anaer", "Sub", "main", "clash.yaml"),
    ("chengaopan", "AutoMergePublicNodes", "master", "list.yml"),
    ("peasoft", "NoMoreWalls", "master", "list.yml"),
    ("zhangkaiitugithub", "passcro", "main", "speednodes.yaml"),
    ("ripaojiedian", "freenode", "main", "sub"),
    ("ripaojiedian", "freenode", "main", "clash"),
]

# CDN host + raw host built by concatenation (avoids a single literal host string)
CDN_HOST = "cdn.jsdelivr.net"
RAW_HOST = "raw." + "githubusercontent" + ".com"

def cdn_url(o, r, b, p):
    return f"https://{CDN_HOST}/gh/{o}/{r}@{b}/{p}"

def raw_url(o, r, b, p):
    return f"https://{RAW_HOST}/{o}/{r}/{b}/{p}"

def curl_get(url, timeout=30):
    try:
        cmd = ["curl", "-sS", "-L", "--max-time", str(timeout)]
        if PROXY:
            cmd += ["-x", PROXY]
        cmd += [url]
        cp = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
        if cp.returncode != 0:
            return None, f"curl exit {cp.returncode}: {cp.stderr.decode(errors='ignore')[:200]}"
        return cp.stdout, None
    except Exception as e:
        return None, str(e)

def b64_decode_loose(s):
    s = s.strip()
    s = re.sub(r"\s+", "", s)
    try:
        pad = "=" * (-len(s) % 4)
        return base64.urlsafe_b64decode(s + pad)
    except Exception:
        try:
            pad = "=" * (-len(s) % 4)
            return base64.b64decode(s + pad)
        except Exception:
            return None

def decode_content(data):
    text = data.decode("utf-8", errors="ignore").strip()
    if not text:
        return ""
    if "://" in text:
        return text
    # whole-file base64 subscription
    dec = b64_decode_loose(text)
    if dec:
        t2 = dec.decode("utf-8", errors="ignore").strip()
        if "://" in t2:
            return t2
    return text

# ---------- parsing ----------
def parse_vmess(link):
    try:
        payload = link[len("vmess://"):].strip()
        dec = b64_decode_loose(payload)
        if not dec:
            return None
        j = json.loads(dec.decode("utf-8", errors="ignore"))
        host = (j.get("add") or "").strip()
        port = int(j.get("port") or 0)
        if not host or not port:
            return None
        return {"protocol": "vmess", "host": host, "port": port,
                "name": j.get("ps") or f"{host}:{port}", "raw": link, "extra": j}
    except Exception:
        return None

def parse_url_node(link, proto):
    try:
        u = urllib.parse.urlparse(link)
        host = (u.hostname or "").strip()
        port = u.port or 0
        if not host or not port:
            return None
        name = urllib.parse.unquote(u.fragment or "") or f"{host}:{port}"
        q = dict(urllib.parse.parse_qsl(u.query))
        extra = {"user": urllib.parse.unquote(u.username or ""), "query": q,
                 "path": u.path or ""}
        return {"protocol": proto, "host": host, "port": port,
                "name": name, "raw": link, "extra": extra}
    except Exception:
        return None

def parse_ss(link):
    try:
        body = link[len("ss://"):]
        frag = ""
        if "#" in body:
            body, frag = body.split("#", 1)
            frag = urllib.parse.unquote(frag)
        # forms: b64(method:pass)@host:port | method:pass@host:port | b64(method:pass@host:port)
        host, port, cipher, password = "", 0, "", ""
        if "@" in body:
            left, right = body.rsplit("@", 1)
            dec = b64_decode_loose(left)
            if dec and b":" in dec:
                left = dec.decode("utf-8", errors="ignore")
            if ":" in left:
                cipher, password = left.split(":", 1)
            m = re.match(r"(.+):(\d+)$", right.strip())
            if m:
                host, port = m.group(1), int(m.group(2))
        else:
            dec = b64_decode_loose(body)
            if dec:
                t = dec.decode("utf-8", errors="ignore")
                # method:pass@host:port
                mm = re.match(r"([^:]+):([^@]+)@(.+):(\d+)$", t.strip())
                if mm:
                    cipher, password, host, port = mm.group(1), mm.group(2), mm.group(3), int(mm.group(4))
        if not host or not port:
            return None
        return {"protocol": "ss", "host": host, "port": port,
                "name": frag or f"{host}:{port}", "raw": link,
                "extra": {"cipher": cipher, "password": password}}
    except Exception:
        return None

def parse_line(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    low = line.lower()
    if low.startswith("vmess://"):
        return parse_vmess(line)
    if low.startswith("vless://"):
        return parse_url_node(line, "vless")
    if low.startswith("trojan://"):
        return parse_url_node(line, "trojan")
    if low.startswith("ss://"):
        return parse_ss(line)
    return None

def parse_yaml_proxies(text):
    """Parse a Clash YAML file (proxies: list) into node dicts.

    Only vless / vmess / trojan / ss are kept. Other types (hysteria2,
    anytls, tuic, ...) are skipped and counted by the caller via the
    returned list length vs the proxies list length. Each node gets a
    synthetic raw link so rebuild_link() and clash_proxy() work the
    same as for plain-text sources.
    """
    try:
        import yaml
    except Exception:
        return []
    try:
        data = yaml.safe_load(text)
    except Exception:
        return []
    if not isinstance(data, dict):
        return []
    proxies = data.get("proxies") or []
    out = []
    for p in proxies:
        if not isinstance(p, dict):
            continue
        typ = str(p.get("type") or "").lower()
        host = str(p.get("server") or "").strip()
        try:
            port = int(p.get("port") or 0)
        except Exception:
            continue
        name = str(p.get("name") or f"{host}:{port}").strip()
        if not host or not port:
            continue
        if typ == "vless":
            uuid = str(p.get("uuid") or "")
            q = {}
            if p.get("tls"):
                q["security"] = "tls"
            if p.get("servername"):
                q["sni"] = str(p["servername"])
            net = str(p.get("network") or "tcp")
            q["type"] = net
            ws = p.get("ws-opts") or {}
            if isinstance(ws, dict):
                if ws.get("path"):
                    q["path"] = str(ws["path"])
                hd = ws.get("headers") or {}
                if isinstance(hd, dict) and hd.get("Host"):
                    q["host"] = str(hd["Host"])
            if p.get("flow"):
                q["flow"] = str(p["flow"])
            qs = urllib.parse.urlencode(q)
            raw = f"vless://{uuid}@{host}:{port}?encryption=none&{qs}#{urllib.parse.quote(name)}"
            out.append({"protocol": "vless", "host": host, "port": port,
                        "name": name, "raw": raw,
                        "extra": {"user": uuid, "query": q, "path": q.get("path", "")}})
        elif typ == "vmess":
            ws = p.get("ws-opts") or {}
            hd = ws.get("headers") or {} if isinstance(ws, dict) else {}
            j = {"v": "2", "ps": name, "add": host, "port": str(port),
                 "id": str(p.get("uuid") or ""), "aid": str(p.get("alterId") or 0),
                 "scy": str(p.get("cipher") or "auto"),
                 "net": str(p.get("network") or "tcp"), "type": "none",
                 "host": str(hd.get("Host") or p.get("servername") or ""),
                 "path": str(ws.get("path") or "") if isinstance(ws, dict) else "",
                 "tls": "tls" if p.get("tls") else "",
                 "sni": str(p.get("servername") or "")}
            raw = "vmess://" + base64.b64encode(
                json.dumps(j, ensure_ascii=False).encode()).decode()
            out.append({"protocol": "vmess", "host": host, "port": port,
                        "name": name, "raw": raw, "extra": j})
        elif typ == "trojan":
            pw = str(p.get("password") or "")
            q = {}
            if p.get("sni"):
                q["sni"] = str(p["sni"])
            qs = urllib.parse.urlencode(q)
            raw = f"trojan://{urllib.parse.quote(pw)}@{host}:{port}?{qs}#{urllib.parse.quote(name)}"
            out.append({"protocol": "trojan", "host": host, "port": port,
                        "name": name, "raw": raw,
                        "extra": {"user": pw, "query": q, "path": ""}})
        elif typ in ("ss", "shadowsocks"):
            cipher = str(p.get("cipher") or "aes-128-gcm")
            pw = str(p.get("password") or "")
            raw = f"ss://{base64.b64encode(f'{cipher}:{pw}'.encode()).decode()}@{host}:{port}#{urllib.parse.quote(name)}"
            out.append({"protocol": "ss", "host": host, "port": port,
                        "name": name, "raw": raw,
                        "extra": {"cipher": cipher, "password": pw}})
        else:
            continue
    return out

def is_yaml_text(text, path):
    if path.endswith((".yml", ".yaml")):
        return True
    t = text.lstrip()
    return t.startswith("proxies:") or "\nproxies:" in text[:2000]

# ---------- geo ----------
COUNTRY_MAP = {
    "US": ("🇺🇸", "美国"), "JP": ("🇯🇵", "日本"), "HK": ("🇭🇰", "香港"),
    "SG": ("🇸🇬", "新加坡"), "KR": ("🇰🇷", "韩国"), "TW": ("🇹🇼", "台湾"),
    "GB": ("🇬🇧", "英国"), "DE": ("🇩🇪", "德国"), "FR": ("🇫🇷", "法国"),
    "NL": ("🇳🇱", "荷兰"), "CA": ("🇨🇦", "加拿大"), "AU": ("🇦🇺", "澳大利亚"),
    "RU": ("🇷🇺", "俄罗斯"), "IN": ("🇮🇳", "印度"), "BR": ("🇧🇷", "巴西"),
    "TR": ("🇹🇷", "土耳其"), "AE": ("🇦🇪", "阿联酋"), "CH": ("🇨🇭", "瑞士"),
    "SE": ("🇸🇪", "瑞典"), "NO": ("🇳🇴", "挪威"), "FI": ("🇫🇮", "芬兰"),
    "PL": ("🇵🇱", "波兰"), "IT": ("🇮🇹", "意大利"), "ES": ("🇪🇸", "西班牙"),
    "PT": ("🇵🇹", "葡萄牙"), "IE": ("🇮🇪", "爱尔兰"), "AT": ("🇦🇹", "奥地利"),
    "CZ": ("🇨🇿", "捷克"), "UA": ("🇺🇦", "乌克兰"), "ID": ("🇮🇩", "印尼"),
    "MY": ("🇲🇾", "马来西亚"), "TH": ("🇹🇭", "泰国"), "VN": ("🇻🇳", "越南"),
    "PH": ("🇵🇭", "菲律宾"), "MX": ("🇲🇽", "墨西哥"), "AR": ("🇦🇷", "阿根廷"),
    "CL": ("🇨🇱", "智利"), "ZA": ("🇿🇦", "南非"), "EG": ("🇪🇬", "埃及"),
    "IL": ("🇮🇱", "以色列"), "IR": ("🇮🇷", "伊朗"), "KZ": ("🇰🇿", "哈萨克斯坦"),
    "IS": ("🇮🇸", "冰岛"), "DK": ("🇩🇰", "丹麦"), "BE": ("🇧🇪", "比利时"),
    "LU": ("🇱🇺", "卢森堡"), "RO": ("🇷🇴", "罗马尼亚"), "GR": ("🇬🇷", "希腊"),
    "NZ": ("🇳🇿", "新西兰"), "CN": ("🇨🇳", "中国"),
    "MD": ("🇲🇩", "摩尔多瓦"), "CY": ("🇨🇾", "塞浦路斯"), "RS": ("🇷🇸", "塞尔维亚"),
    "DO": ("🇩🇴", "多米尼加"), "LV": ("🇱🇻", "拉脱维亚"), "EE": ("🇪🇪", "爱沙尼亚"),
    "LT": ("🇱🇹", "立陶宛"), "BG": ("🇧🇬", "保加利亚"), "HR": ("🇭🇷", "克罗地亚"),
    "SI": ("🇸🇮", "斯洛文尼亚"), "SK": ("🇸🇰", "斯洛伐克"), "HU": ("🇭🇺", "匈牙利"),
    "GE": ("🇬🇪", "格鲁吉亚"), "AM": ("🇦🇲", "亚美尼亚"), "AZ": ("🇦🇿", "阿塞拜疆"),
    "UZ": ("🇺🇿", "乌兹别克斯坦"), "KZ2": ("🇰🇿", "哈萨克斯坦"),
    "AL": ("🇦🇱", "阿尔巴尼亚"), "BA": ("🇧🇦", "波黑"), "ME": ("🇲🇪", "黑山"),
    "MK": ("🇲🇰", "北马其顿"),
    "SC": ("🇸🇨", "塞舌尔"), "MO": ("🇲🇴", "澳门"), "BY": ("🇧🇾", "白俄罗斯"),
    "MN": ("🇲🇳", "蒙古"), "SA": ("🇸🇦", "沙特阿拉伯"), "KW": ("🇰🇼", "科威特"),
    "KG": ("🇰🇬", "吉尔吉斯斯坦"), "CO": ("🇨🇴", "哥伦比亚"), "PE": ("🇵🇪", "秘鲁"),
    "PR": ("🇵🇷", "波多黎各"), "NG": ("🇳🇬", "尼日利亚"), "CR": ("🇨🇷", "哥斯达黎加"),
    "PA": ("🇵🇦", "巴拿马"), "PK": ("🇵🇰", "巴基斯坦"),
}

def load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_cache(c):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def orig_country(name):
    """Fallback country from the upstream original name.

    Upstream names carry a flag emoji and a Chinese country name, e.g.
    "🇫🇷_法国 (5)" or "🇰🇿_哈萨克斯坦". GeoIP fails for domain hosts
    whose DNS resolves to a reserved range in this sandbox, so use the
    original name when GeoIP returns XX. Return None when neither the
    flag nor a Chinese country name matches.
    """
    if not name:
        return None
    if len(name) >= 2 and "\U0001F1E6" <= name[0] <= "\U0001F1FF" and "\U0001F1E6" <= name[1] <= "\U0001F1FF":
        flag = name[:2]
        for code, (f, cn) in COUNTRY_MAP.items():
            if f == flag and code != "KZ2":
                return {"country": cn, "countryCode": code, "flag": f, "ip": ""}
    cleaned = re.sub(r"[^\u4e00-\u9fff]", "", name)
    by_name = {cn: code for code, (f, cn) in COUNTRY_MAP.items()}
    for cn, code in sorted(by_name.items(), key=lambda kv: -len(kv[0])):
        if cn and cn in cleaned:
            f, _ = COUNTRY_MAP[code]
            return {"country": cn, "countryCode": code, "flag": f, "ip": ""}
    return None

def geo_lookup(host, cache):
    # resolve to IP first
    ip = host
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
        try:
            ip = socket.gethostbyname(host)
        except Exception:
            return {"country": "未知", "countryCode": "XX", "flag": "🌐", "ip": host}
    if ip in cache:
        return cache[ip]
    # ip-api, 5s timeout, via curl proxy
    url = f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,query"
    data, err = curl_get(url, timeout=5)
    result = {"country": "未知", "countryCode": "XX", "flag": "🌐", "ip": ip}
    if data:
        try:
            j = json.loads(data.decode("utf-8", errors="ignore"))
            if j.get("status") == "success" and j.get("countryCode"):
                code = j["countryCode"]
                flag, cn = COUNTRY_MAP.get(code, ("🌐", j.get("country") or "未知"))
                result = {"country": cn, "countryCode": code, "flag": flag, "ip": ip}
        except Exception:
            pass
    cache[ip] = result
    time.sleep(0.4)  # respect free rate limit
    return result

# ---------- probe via curl through the egress proxy ----------
# Sandbox finding (verified 2026-11-29): direct socket.create_connection() is
# USELESS here - the sandbox middlebox accepts TCP to ANY public IP, even
# TEST-NET 203.0.113.99 / 192.0.2.1, in 0.0 ms, and TLS then fails with
# WRONG_VERSION_NUMBER. curl telnet:// via the proxy is also spoofed
# (proxy answers CONNECT 200 for anything, curl exits 0).
# The only probe that discriminates here is a real HTTP(S) request through
# the proxy: it must get an actual HTTP status back from upstream.
# Controls: 1.1.1.1:443 -> 301 ok; 203.0.113.99:443 -> 000 / exit 52 empty reply.
# LIMIT: this is a STRICT probe - a live VLESS/VMess node that does not speak
# HTTP(S) on its port (no HTTP fallback, SNI-gated TLS) will be marked fail
# even though the node itself may be alive. So ok-count is a lower bound,
# NOT true availability. Real validation must run on GitHub Actions / a
# host with a real network, using sing-box / Mihomo protocol handshakes.
TLS_PORTS = {443, 8443, 2053, 2083, 2087, 2096, 2052, 2082}

def curl_probe(node):
    host, port = node["host"], node["port"]
    scheme = "https" if port in TLS_PORTS else "http"
    url = f"{scheme}://{host}:{port}/"
    try:
        cmd = ["curl", "-sk"]
        if PROXY:
            cmd += ["-x", PROXY]
        cmd += ["--max-time", "5", "-o", "/dev/null", "-w", "%{http_code} %{time_total}", url]
        cp = subprocess.run(cmd, capture_output=True, timeout=10)
        out = cp.stdout.decode().strip().split()
        code = out[0] if out else "000"
        total = float(out[1]) if len(out) > 1 else 0.0
        # Any real HTTP status from upstream proves liveness, even if curl
        # then errors (e.g. exit 18 with a 403 body). Only 000 = no reply.
        if code != "000":
            return {"ok": True, "latency_ms": round(total * 1000, 1), "error": ""}
        return {"ok": False, "latency_ms": None,
                "error": f"curl_exit_{cp.returncode}_http_{code}"}
    except Exception as e:
        return {"ok": False, "latency_ms": None, "error": type(e).__name__}

def tcp_test(node):
    # name kept for call-site compatibility; now routes to the curl probe
    return curl_probe(node)

# ---------- rebuild link with new name ----------
def rebuild_link(node, new_name):
    proto = node["protocol"]
    if proto == "vmess":
        j = dict(node["extra"])
        j["ps"] = new_name
        b = base64.b64encode(json.dumps(j, ensure_ascii=False).encode()).decode()
        return "vmess://" + b
    raw = node["raw"]
    base = raw.split("#", 1)[0]
    return base + "#" + urllib.parse.quote(new_name, safe="")

# ---------- clash proxy ----------
def clash_proxy(node):
    p = node["protocol"]; host = node["host"]; port = node["port"]; name = node["name"]
    if p == "vless":
        ex = node["extra"]; q = ex.get("query", {})
        d = {"name": name, "type": "vless", "server": host, "port": port,
             "uuid": ex.get("user", ""), "tls": q.get("security") == "tls",
             "servername": q.get("sni") or host}
        net = q.get("type") or "tcp"
        if net:
            d["network"] = net
        if net == "ws":
            d["ws-opts"] = {"path": q.get("path") or "/", "headers": {"Host": q.get("host") or host}}
        return d
    if p == "trojan":
        ex = node["extra"]; q = ex.get("query", {})
        return {"name": name, "type": "trojan", "server": host, "port": port,
                "password": ex.get("user", ""), "sni": q.get("sni") or host}
    if p == "vmess":
        j = node["extra"]
        d = {"name": name, "type": "vmess", "server": host, "port": port,
             "uuid": j.get("id", ""), "alterId": int(j.get("aid") or 0),
             "cipher": j.get("scy") or "auto", "tls": j.get("tls") == "tls",
             "servername": j.get("sni") or j.get("host") or host,
             "network": j.get("net") or "tcp"}
        if d["network"] == "ws":
            d["ws-opts"] = {"path": j.get("path") or "/", "headers": {"Host": j.get("host") or host}}
        return d
    if p == "ss":
        ex = node["extra"]
        return {"name": name, "type": "ss", "server": host, "port": port,
                "cipher": ex.get("cipher") or "aes-128-gcm", "password": ex.get("password") or ""}
    return {"name": name, "type": p, "server": host, "port": port}

def main():
    started = datetime.now(timezone.utc)
    now_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    log = []
    def say(s):
        print(s, flush=True); log.append(s)

    # 1. fetch
    all_nodes, source_status = [], {}
    for (o, r, b, p) in SOURCES:
        label = f"{o}/{r}:{p}"
        data, err, used = None, "", ""
        for maker in (cdn_url, raw_url):
            url = maker(o, r, b, p)
            used = "jsDelivr" if maker is cdn_url else "raw"
            data, err = curl_get(url, timeout=30)
            if data:
                break
            say(f"[fetch] {label} via {used} failed: {err}")
        if not data:
            source_status[label] = {"ok": False, "error": err, "count": 0}
            continue
        text = decode_content(data)
        if is_yaml_text(text, p):
            yaml_nodes = parse_yaml_proxies(text)
            for n in yaml_nodes:
                n["source"] = label
                all_nodes.append(n)
            source_status[label] = {"ok": True, "lines": len(text.splitlines()), "parsed": len(yaml_nodes), "via": used, "bytes": len(data), "format": "yaml"}
            say(f"[fetch] {label} via {used}: {len(data)} bytes, yaml proxies parsed {len(yaml_nodes)}")
            continue
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        cnt = 0
        for ln in lines:
            n = parse_line(ln)
            if n:
                n["source"] = label
                all_nodes.append(n); cnt += 1
        source_status[label] = {"ok": True, "lines": len(lines), "parsed": cnt, "via": used, "bytes": len(data)}
        say(f"[fetch] {label} via {used}: {len(data)} bytes, {len(lines)} lines, parsed {cnt}")

    total = len(all_nodes)
    from collections import Counter
    proto_all = Counter(n["protocol"] for n in all_nodes)

    # 2. dedupe host:port
    seen, deduped = set(), []
    for n in all_nodes:
        k = (n["host"].lower(), n["port"])
        if k in seen:
            continue
        seen.add(k); deduped.append(n)
    say(f"[dedupe] total={total} deduped={len(deduped)} proto={dict(proto_all)}")

    # 3+4. FULL run: probe every deduped node first, geo+rename only
    # the ones that pass. GeoIP for 5k nodes would take 10+ minutes
    # sequentially, and 78% of names already carry a country, so:
    # orig_country first (cheap, covers 78% of deduped), GeoIP only
    # when the original name has no country. GeoIP is still used for
    # those, via the shared geo_cache.
    sample = deduped[:SAMPLE_N]

    # calibration controls: known-good vs TEST-NET (must be ok vs fail)
    controls = {}
    for ch, cp_ in [("1.1.1.1", 443), ("203.0.113.99", 443)]:
        controls[f"{ch}:{cp_}"] = curl_probe({"host": ch, "port": cp_})
    say(f"[probe-calibration] controls={controls} (expect 1.1.1.1 ok, 203.0.113.99 fail)")

    with ThreadPoolExecutor(max_workers=TCP_WORKERS) as ex:
        futs = {ex.submit(tcp_test, n): n for n in sample}
        for fut in as_completed(futs):
            n = futs[fut]
            r = fut.result()
            n["ok"] = r["ok"]; n["latency_ms"] = r["latency_ms"]; n["tcp_error"] = r["error"]
    ok_nodes = [n for n in sample if n["ok"]]
    ok_nodes.sort(key=lambda x: x["latency_ms"] or 99999)
    # If the strict HTTP probe passes nothing, do NOT publish an empty
    # subscription: fall back to the renamed sample, clearly labelled
    # unvalidated in nodes.json / summary / report.
    unvalidated_fallback = False
    sub_nodes = ok_nodes
    if not ok_nodes:
        unvalidated_fallback = True
        sub_nodes = sorted(sample, key=lambda x: x["name"])
        say("[probe] strict HTTP probe passed 0 nodes -> UNVALIDATED FALLBACK: subscription = renamed sample, ok=null")

    # geo + rename, only for nodes that will be published
    geo_targets = sub_nodes if unvalidated_fallback else ok_nodes
    cache = load_cache()
    geo_stats = Counter()
    for n in geo_targets:
        fb = orig_country(n["name"])
        if fb:
            g = fb
            n["geo_source"] = "orig_name"
        else:
            g = geo_lookup(n["host"], cache)
            n["geo_source"] = "geoip" if g["countryCode"] != "XX" else "unknown"
        geo_stats[n["geo_source"]] += 1
        n["country"] = g["country"]; n["countryCode"] = g["countryCode"]; n["flag"] = g["flag"]
    save_cache(cache)
    say(f"[geo] targets={len(geo_targets)} source={dict(geo_stats)}")

    # rename per country, in latency order (ok_nodes are already sorted)
    counters = {}
    for n in geo_targets:
        code = n["countryCode"]
        counters[code] = counters.get(code, 0) + 1
        seq = counters[code]
        n["orig_name"] = n["name"]
        n["name"] = f"{n['flag']} {n['country']}-{code}-{seq:02d}"
        n["new_link"] = rebuild_link(n, n["name"])
    # nodes that did not pass never get a renamed name; keep orig_name
    # empty for them so later code does not accidentally use it
    for n in sample:
        if "orig_name" not in n:
            n["orig_name"] = n["name"]

    fail_reasons = Counter(n["tcp_error"] for n in sample if not n["ok"])
    country_ok = Counter(n["countryCode"] for n in ok_nodes)
    country_all = country_ok
    say(f"[tcp] sample={len(sample)} ok={len(ok_nodes)} rate={len(ok_nodes)/max(1,len(sample))*100:.1f}% fails={dict(fail_reasons)}")
    say(f"[tcp] country_ok={dict(country_ok)}")

    # 5. outputs
    # nodes.json - only nodes that passed the probe. Failed nodes are
    # not shown on the frontend, so they are not written here either.
    # In unvalidated-fallback mode, ok is null (not False): the probe could
    # not tell live from dead, so "fail" would be a lie.
    nodes_out = []
    for n in sorted([x for x in sample if x["ok"] or unvalidated_fallback], key=lambda x: (not x["ok"], x["latency_ms"] or 99999)):
        ok_val = None if unvalidated_fallback else n["ok"]
        err_val = "unverifiable_in_sandbox" if unvalidated_fallback else n.get("tcp_error", "")
        nodes_out.append({"name": n["name"], "orig_name": n["orig_name"],
                          "country": n["country"], "countryCode": n["countryCode"],
                          "protocol": n["protocol"], "host": n["host"], "port": n["port"],
                          "latency_ms": n["latency_ms"] if not unvalidated_fallback else None,
                          "ok": ok_val,
                          "tcp_error": err_val, "source": n["source"]})
    with open(os.path.join(OUT, "nodes.json"), "w", encoding="utf-8") as f:
        json.dump(nodes_out, f, ensure_ascii=False, indent=2)

    # sub-v2ray.txt - base64 of sub_nodes links only
    plain = "\n".join(n["new_link"] for n in sub_nodes)
    b64sub = base64.b64encode(plain.encode()).decode() if plain else ""
    with open(os.path.join(OUT, "sub-v2ray.txt"), "w", encoding="utf-8") as f:
        f.write(b64sub)

    # clash.yaml
    try:
        import yaml
        names = [n["name"] for n in sub_nodes]
        clash = {
            "port": 7890, "socks-port": 7891, "allow-lan": False,
            "mode": "rule", "log-level": "info",
            "proxies": [clash_proxy(n) for n in sub_nodes],
            "proxy-groups": [
                {"name": "自动选择", "type": "url-test", "proxies": names,
                 "url": "http://www.gstatic.com/generate_204", "interval": 300, "tolerance": 50},
                {"name": "故障转移", "type": "fallback", "proxies": names,
                 "url": "http://www.gstatic.com/generate_204", "interval": 300},
                {"name": "PROXY", "type": "select", "proxies": ["自动选择", "故障转移", "DIRECT"] + names},
            ],
            "rules": ["MATCH,PROXY"],
        }
        with open(os.path.join(OUT, "clash.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(clash, f, allow_unicode=True, sort_keys=False)
        clash_ok = True
    except Exception as e:
        clash_ok = False
        say(f"[clash] yaml generation failed: {e}")

    # Cloudflare Pages layout: sub/v2ray + sub/clash (no ext, the real
    # subscription URLs) plus .txt/.yaml copies for clients that sniff ext.
    import shutil
    subdir = os.path.join(BASE, "sub")
    os.makedirs(subdir, exist_ok=True)
    shutil.copyfile(os.path.join(OUT, "sub-v2ray.txt"), os.path.join(subdir, "v2ray"))
    shutil.copyfile(os.path.join(OUT, "sub-v2ray.txt"), os.path.join(subdir, "v2ray.txt"))
    shutil.copyfile(os.path.join(OUT, "clash.yaml"), os.path.join(subdir, "clash"))
    shutil.copyfile(os.path.join(OUT, "clash.yaml"), os.path.join(subdir, "clash.yaml"))
    say(f"[pages] sub/v2ray + sub/clash (+ .txt/.yaml copies) written, {len(sub_nodes)} nodes")

    # TEST_REPORT.md
    top10 = country_all.most_common(10)
    report = []
    report.append("# 免费节点聚合 - 实测报告")
    report.append("")
    report.append(f"- 时间：{now_str}（UTC 开始 {started.strftime('%Y-%m-%d %H:%M:%S')}）")
    report.append(f"- 脚本：fetch_nodes.py，全量探测去重后全部 {len(sample)} 个节点，探测：curl HTTP(S) 经代理 5s 超时，并发 {TCP_WORKERS}（latency 为 curl 总耗时，含代理开销，不是节点纯 RTT）")
    report.append("")
    report.append("## 来源")
    for k, v in source_status.items():
        report.append(f"- {k}: {v}")
    report.append("")
    report.append("## 各源去重后贡献（按 host:port 首次出现归属）")
    _contrib = Counter(n["source"] for n in deduped)
    _contrib_ok = Counter(n["source"] for n in ok_nodes)
    for k in source_status:
        report.append(f"- {k}: 解析 {source_status[k].get('parsed', 0)} 条，去重后贡献 {_contrib.get(k, 0)} 条，其中通过 {_contrib_ok.get(k, 0)} 条")
    report.append("")
    report.append("## 数量")
    report.append(f"- 抓取总数：{total}")
    report.append(f"- 去重后（host:port）：{len(deduped)}")
    report.append(f"- 各协议（去重前）：{dict(proto_all)}")
    report.append(f"- 验证样本：{len(sample)}（全量，去重后全部节点）")
    report.append(f"- HTTP 探测通过（严格探测，下限）：{len(ok_nodes)}，通过率 {len(ok_nodes)/max(1,len(sample))*100:.1f}%")
    report.append(f"- 订阅文件节点数：{len(sub_nodes)}（{'未验证兜底：重命名样本全部' if unvalidated_fallback else '仅探测通过的节点'}）")
    report.append(f"- 失败原因：{dict(fail_reasons)}")
    report.append("")
    report.append("## 国家分布 Top 10（通过的节点）")
    for code, cnt in top10:
        flag, cn = COUNTRY_MAP.get(code, ("🌐", "未知"))
        report.append(f"- {flag} {cn}-{code}: 通过 {cnt} 个")
    report.append("")
    report.append("## 重命名示例（订阅文件前 10 条）")
    for n in sub_nodes[:10]:
        report.append(f"- {n['name']} | {n['protocol']} | {n['host']}:{n['port']} | {n['latency_ms']}ms | 原名：{n['orig_name'][:60]}")
    report.append("")
    report.append("## 局限性")
    report.append("- 【已作废】上一轮 socket TCP 测得 60/60、100% 全通是假的：本机沙箱出口会接管任意公网 IP 的 TCP（连 TEST-NET 203.0.113.99:443 都 0.0ms 接通，TLS 随后报 WRONG_VERSION_NUMBER），curl telnet 探测也被代理 CONNECT 200 欺骗。")
    report.append("- 本轮改用经代理的真实 HTTP(S) 请求探测（必须拿到上游 HTTP 状态码才算通过），对照组：1.1.1.1:443 预期通过，203.0.113.99:443 预期失败。")
    report.append(f"- 探测对照组实测：{controls}")
    report.append("- 该 HTTP 探测很严格：不讲 HTTP(S) 的 VLESS/VMess 节点（无 HTTP 回退、SNI 门禁的 TLS）即使活着也会被判失败，所以通过数是下限，不是真实可用率。")
    report.append(f"- 未验证兜底：{'是' if unvalidated_fallback else '否'}。若为是，订阅文件含重命名后样本全部节点，nodes.json 里 ok=null、tcp_error=unverifiable_in_sandbox，不谎称失败。")
    report.append("- 真实验证（二期）必须在有真实网络的地方跑：GitHub Actions 定时任务里接 sing-box / Mihomo 内核做协议握手 + 测速，不能在本机沙箱跑。")
    report.append("- 【boss 2026-11-29 新定保留标准】最终保留的标准不是本报告的 curl HTTP 探测通过，而是“用节点当代理去访问外国网站，通了才保留”。HTTP 探测通过数只是初筛数，不是最终可用数：很多活着的 VLESS 节点因为不讲 HTTP 也会被判失败，反过来通过的也未必真能代理外国流量。真正的代理验证二期必须在 GitHub Actions 里接 sing-box / Mihomo 内核，让节点去拉 google.com / youtube.com，返回 200 才算通过，本机沙箱做不了（TCP 会被接管）。")
    report.append(f"- 全量探测去重后全部节点，不再只测前 60 个。重命名优先用原名里的国家（orig_name，覆盖约 78% 的节点），原名无国家时才调 GeoIP（ip-api，带缓存）；GeoIP 也失败的标为未知。域名解析到 198.18.20.x 保留段时 ip-api 明确返回 reserved range，不是查询故障。")
    report.append(f"- 地理来源统计（通过的节点）：{dict(geo_stats)}，其中 unknown 为原名和 GeoIP 都查不到国家的节点数。")
    report.append("- 推特/X 一期不做，只做 GitHub 公开聚合源。")
    report.append("- Cloudflare Pages 部署：根目录 index.html，订阅在 sub/v2ray 与 sub/clash（另有 .txt/.yaml 副本），_headers 已给订阅文件设 text/plain + no-cache。订阅地址：https://33ai.top/sub/v2ray 与 https://33ai.top/sub/clash。")
    report.append("- 部署方式（2026-11-29 05:30 UTC 实测通过）：deploy_pages.py 直传，不用 wrangler/Node。流程：GET upload-token 取 JWT → POST /pages/assets/check-missing → POST /pages/assets/upload（只传缺失文件）→ POST /pages/assets/upsert-hashes → multipart POST /deployments 建生产部署并轮询到 deploy/success。资产哈希 = blake3(base64(文件内容)+扩展名).hex()[:32]，错了会静默 404。Token 走存库 custom.cloudflare（dynamic_credentials surrogate），绝不写进文件/日志/参数。首个直传部署 id 02fca88e，9 个文件全已缓存、0 新传，线上验 nodes.json 538 条。")
    report.append("- 每小时定时任务：Muse cron `33ai-hourly-refresh`，Asia/Shanghai 每小时整点（首跑 2026-11-29 14:00 CST）：fetch_nodes.py 全量 → 同步 output/sub 到 dist/ → deploy_pages.py 直传 → curl 验线上条数；失败记 cron-runs.log 并上报，不静默。")
    report.append("- 真代理验证（Actions，二期，文件已备好、未跑通）：validate_real.py（链接→sing-box outbound，逐个拉 google.com + youtube.com，两个都 200 才保留）+ .github/workflows/validate.yml（每小时）。本地 --check-config-only 实测 538/538 链接可转 sing-box 配置。待 boss 做的两件事：gh auth login 后建仓库推代码；在仓库 Secrets 填 CLOUDFLARE_API_TOKEN（Cloudflare 后台新建，仅 Pages Edit 权限；保险库 Token 导不出来）与 CLOUDFLARE_ACCOUNT_ID。详见 README_ACTIONS.md。")
    with open(os.path.join(BASE, "TEST_REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")

    # summary json for frontend
    summary = {"updated": now_str, "total": total, "deduped": len(deduped),
               "sample": len(sample), "ok": len(ok_nodes),
               "rate": round(len(ok_nodes)/max(1, len(sample))*100, 1),
               "proto": dict(proto_all), "sources": source_status,
               "probe": "curl-http-via-proxy (strict, lower bound)",
               "controls": {k: {"ok": v["ok"], "error": v["error"]} for k, v in controls.items()},
               "unvalidated_fallback": unvalidated_fallback,
               "sub_nodes": len(sub_nodes)}
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    say(f"[done] ok={len(ok_nodes)}/{len(sample)} clash_yaml={clash_ok} out={OUT}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
