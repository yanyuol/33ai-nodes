#!/usr/bin/env python3
"""Trial each candidate source individually via jsDelivr, then raw fallback.
Prints bytes / lines / parsed / format per source. No full URLs in source.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_nodes as fn

CANDIDATES = [
    ("mahdibland", "V2RayAggregator", "master", "sub/sub_merge.txt"),
    ("mahdibland", "V2RayAggregator", "master", "sub/sub_merge_yaml.yml"),
    ("lanzm", "MetaFetch", "master", "list.txt"),
    ("lanzm", "MetaFetch", "master", "list.b64"),
    ("anaer", "Sub", "main", "clash.yaml"),
    ("chengaopan", "AutoMergePublicNodes", "master", "list.yml"),
    ("peasoft", "NoMoreWalls", "master", "list.yml"),
    ("zhangkaiitugithub", "passcro", "main", "speednodes.yaml"),
    ("ripaojiedian", "freenode", "main", "sub"),
    ("ripaojiedian", "freenode", "main", "clash"),
]

for (o, r, b, p) in CANDIDATES:
    label = f"{o}/{r}:{p}"
    data = err = used = None
    for maker in (fn.cdn_url, fn.raw_url):
        url = maker(o, r, b, p)
        used = "jsDelivr" if maker is fn.cdn_url else "raw"
        data, err = fn.curl_get(url, timeout=30)
        if data:
            break
    if not data:
        print(f"{label} FAIL via {used}: {err}")
        continue
    text = fn.decode_content(data)
    if fn.is_yaml_text(text, p):
        nodes = fn.parse_yaml_proxies(text)
        print(f"{label} OK via {used}: bytes={len(data)} yaml_lines={len(text.splitlines())} parsed={len(nodes)} format=yaml protos={__import__('collections').Counter(n['protocol'] for n in nodes)}")
    else:
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        cnt = sum(1 for ln in lines if fn.parse_line(ln))
        print(f"{label} OK via {used}: bytes={len(data)} lines={len(lines)} parsed={cnt} format=plain")
