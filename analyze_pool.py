#!/usr/bin/env python3
"""Dry-run: fetch all SOURCES, dedupe, count host types / orig coverage.
No geo lookups, no probes. Prints pool stats to size the full run.
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_nodes as fn
from collections import Counter

all_nodes, per = [], {}
for (o, r, b, p) in fn.SOURCES:
    label = f"{o}/{r}:{p}"
    data = err = used = None
    for maker in (fn.cdn_url, fn.raw_url):
        url = maker(o, r, b, p)
        used = "jsDelivr" if maker is fn.cdn_url else "raw"
        data, err = fn.curl_get(url, timeout=30)
        if data:
            break
    if not data:
        per[label] = 0
        print(f"{label} FAIL {err}")
        continue
    text = fn.decode_content(data)
    if fn.is_yaml_text(text, p):
        nodes = fn.parse_yaml_proxies(text)
    else:
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        nodes = [n for ln in lines if (n := fn.parse_line(ln))]
    for n in nodes:
        n["source"] = label
    all_nodes.extend(nodes)
    per[label] = len(nodes)
    print(f"{label}: parsed={len(nodes)}")

print("total parsed:", len(all_nodes))
seen, deduped = set(), []
for n in all_nodes:
    k = (n["host"].lower(), n["port"])
    if k in seen:
        continue
    seen.add(k); deduped.append(n)
print("deduped:", len(deduped))
print("proto:", Counter(n["protocol"] for n in deduped))
print("per-source parsed:", per)
# per-source deduped contribution (first-seen wins, in SOURCES order)
contrib = Counter(n["source"] for n in deduped)
print("per-source deduped contribution:", dict(contrib))
ip_hosts = sum(1 for n in deduped if re.match(r"^\d+\.\d+\.\d+\.\d+$", n["host"]))
print("IP hosts:", ip_hosts, "domain hosts:", len(deduped) - ip_hosts)
print("unique hosts:", len(set(n["host"].lower() for n in deduped)))
# orig_country coverage for domain hosts
dom = [n for n in deduped if not re.match(r"^\d+\.\d+\.\d+\.\d+$", n["host"])]
hit = sum(1 for n in dom if fn.orig_country(n["name"]))
print("domain hosts with orig_country hit:", hit, "/", len(dom))
ip_uniq = len(set(n["host"] for n in deduped if re.match(r"^\d+\.\d+\.\d+\.\d+$", n["host"])))
print("unique IP hosts (geo lookups needed if all probed ok):", ip_uniq)
