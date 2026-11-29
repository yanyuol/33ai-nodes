# 免费节点聚合 - 实测报告

- 时间：2026-11-29 05:11:46 UTC（UTC 开始 2026-11-29 05:11:46）
- 脚本：fetch_nodes.py，全量探测去重后全部 5573 个节点，探测：curl HTTP(S) 经代理 5s 超时，并发 50（latency 为 curl 总耗时，含代理开销，不是节点纯 RTT）

## 来源
- free18/v2ray:v.txt: {'ok': True, 'lines': 344, 'parsed': 265, 'via': 'jsDelivr', 'bytes': 124349}
- Pawdroid/Free-servers:sub: {'ok': True, 'lines': 12, 'parsed': 10, 'via': 'jsDelivr', 'bytes': 3176}
- ermaozi/get_subscribe:subscribe/v2ray.txt: {'ok': True, 'lines': 432, 'parsed': 310, 'via': 'jsDelivr', 'bytes': 79932}
- mahdibland/V2RayAggregator:sub/sub_merge.txt: {'ok': True, 'lines': 4413, 'parsed': 4332, 'via': 'jsDelivr', 'bytes': 1102952}
- mahdibland/V2RayAggregator:sub/sub_merge_yaml.yml: {'ok': True, 'lines': 4460, 'parsed': 4376, 'via': 'jsDelivr', 'bytes': 1011414, 'format': 'yaml'}
- lanzm/MetaFetch:list.txt: {'ok': True, 'lines': 246, 'parsed': 244, 'via': 'jsDelivr', 'bytes': 45531}
- anaer/Sub:clash.yaml: {'ok': True, 'lines': 23969, 'parsed': 1795, 'via': 'jsDelivr', 'bytes': 489431, 'format': 'yaml'}
- chengaopan/AutoMergePublicNodes:list.yml: {'ok': True, 'lines': 9248, 'parsed': 95, 'via': 'jsDelivr', 'bytes': 422804, 'format': 'yaml'}
- peasoft/NoMoreWalls:list.yml: {'ok': True, 'lines': 9307, 'parsed': 100, 'via': 'jsDelivr', 'bytes': 424218, 'format': 'yaml'}
- zhangkaiitugithub/passcro:speednodes.yaml: {'ok': True, 'lines': 608, 'parsed': 5, 'via': 'jsDelivr', 'bytes': 25010, 'format': 'yaml'}
- ripaojiedian/freenode:sub: {'ok': True, 'lines': 19, 'parsed': 15, 'via': 'jsDelivr', 'bytes': 6112}
- ripaojiedian/freenode:clash: {'ok': True, 'lines': 3823, 'parsed': 15, 'via': 'jsDelivr', 'bytes': 194906, 'format': 'yaml'}

## 各源去重后贡献（按 host:port 首次出现归属）
- free18/v2ray:v.txt: 解析 265 条，去重后贡献 199 条，其中通过 17 条
- Pawdroid/Free-servers:sub: 解析 10 条，去重后贡献 6 条，其中通过 0 条
- ermaozi/get_subscribe:subscribe/v2ray.txt: 解析 310 条，去重后贡献 199 条，其中通过 31 条
- mahdibland/V2RayAggregator:sub/sub_merge.txt: 解析 4332 条，去重后贡献 3898 条，其中通过 358 条
- mahdibland/V2RayAggregator:sub/sub_merge_yaml.yml: 解析 4376 条，去重后贡献 39 条，其中通过 10 条
- lanzm/MetaFetch:list.txt: 解析 244 条，去重后贡献 89 条，其中通过 7 条
- anaer/Sub:clash.yaml: 解析 1795 条，去重后贡献 1137 条，其中通过 115 条
- chengaopan/AutoMergePublicNodes:list.yml: 解析 95 条，去重后贡献 0 条，其中通过 0 条
- peasoft/NoMoreWalls:list.yml: 解析 100 条，去重后贡献 6 条，其中通过 0 条
- zhangkaiitugithub/passcro:speednodes.yaml: 解析 5 条，去重后贡献 0 条，其中通过 0 条
- ripaojiedian/freenode:sub: 解析 15 条，去重后贡献 0 条，其中通过 0 条
- ripaojiedian/freenode:clash: 解析 15 条，去重后贡献 0 条，其中通过 0 条

## 数量
- 抓取总数：11562
- 去重后（host:port）：5573
- 各协议（去重前）：{'vmess': 4101, 'vless': 1427, 'trojan': 1891, 'ss': 4143}
- 验证样本：5573（全量，去重后全部节点）
- HTTP 探测通过（严格探测，下限）：538，通过率 9.7%
- 订阅文件节点数：538（仅探测通过的节点）
- 失败原因：{'curl_exit_52_http_000': 1027, 'curl_exit_28_http_000': 4006, 'curl_exit_3_http_000': 1, 'curl_exit_7_http_000': 1}

## 国家分布 Top 10（通过的节点）
- 🇨🇦 加拿大-CA: 通过 165 个
- 🇺🇸 美国-US: 通过 161 个
- 🌐 未知-XX: 通过 55 个
- 🇨🇾 塞浦路斯-CY: 通过 38 个
- 🇩🇪 德国-DE: 通过 24 个
- 🇫🇷 法国-FR: 通过 14 个
- 🇸🇬 新加坡-SG: 通过 11 个
- 🇦🇺 澳大利亚-AU: 通过 7 个
- 🇳🇱 荷兰-NL: 通过 6 个
- 🇨🇿 捷克-CZ: 通过 6 个

## 重命名示例（订阅文件前 10 条）
- 🇨🇦 加拿大-CA-01 | vmess | 172.67.199.34:80 | 187.2ms | 原名：🏁RELAY-172.67.199.34-2192
- 🇨🇦 加拿大-CA-02 | vmess | 172.67.86.87:2095 | 194.6ms | 原名：🏁RELAY-172.67.86.87-7758
- 🇨🇦 加拿大-CA-03 | vmess | 172.67.81.49:2095 | 223.5ms | 原名：🏁RELAY-172.67.81.49-7760
- 🇨🇾 塞浦路斯-CY-01 | vmess | 154.92.9.86:80 | 236.5ms | 原名：🏁RELAY-154.92.9.86-7916
- 🇨🇦 加拿大-CA-04 | vmess | 162.159.5.6:8080 | 241.2ms | 原名：🏁RELAY-162.159.5.6-0633
- 🇨🇦 加拿大-CA-05 | vmess | 172.67.86.190:2095 | 256.6ms | 原名：🏁RELAY-172.67.86.190-7759
- 🇺🇸 美国-US-01 | vless | 104.16.72.70:80 | 257.6ms | 原名：美国 303
- 🇨🇦 加拿大-CA-06 | vmess | 172.67.9.200:2095 | 259.5ms | 原名：🏁RELAY-172.67.9.200-7757
- 🇨🇾 塞浦路斯-CY-02 | vmess | 154.92.9.94:80 | 267.1ms | 原名：🏁RELAY-154.92.9.94-7915
- 🇨🇦 加拿大-CA-07 | vmess | 104.19.40.99:8880 | 272.3ms | 原名：🏁RELAY-104.19.40.99-2510

## 局限性
- 【已作废】上一轮 socket TCP 测得 60/60、100% 全通是假的：本机沙箱出口会接管任意公网 IP 的 TCP（连 TEST-NET 203.0.113.99:443 都 0.0ms 接通，TLS 随后报 WRONG_VERSION_NUMBER），curl telnet 探测也被代理 CONNECT 200 欺骗。
- 本轮改用经代理的真实 HTTP(S) 请求探测（必须拿到上游 HTTP 状态码才算通过），对照组：1.1.1.1:443 预期通过，203.0.113.99:443 预期失败。
- 探测对照组实测：{'1.1.1.1:443': {'ok': True, 'latency_ms': 290.2, 'error': ''}, '203.0.113.99:443': {'ok': False, 'latency_ms': None, 'error': 'curl_exit_52_http_000'}}
- 该 HTTP 探测很严格：不讲 HTTP(S) 的 VLESS/VMess 节点（无 HTTP 回退、SNI 门禁的 TLS）即使活着也会被判失败，所以通过数是下限，不是真实可用率。
- 未验证兜底：否。若为是，订阅文件含重命名后样本全部节点，nodes.json 里 ok=null、tcp_error=unverifiable_in_sandbox，不谎称失败。
- 真实验证（二期）必须在有真实网络的地方跑：GitHub Actions 定时任务里接 sing-box / Mihomo 内核做协议握手 + 测速，不能在本机沙箱跑。
- 【boss 2026-11-29 新定保留标准】最终保留的标准不是本报告的 curl HTTP 探测通过，而是“用节点当代理去访问外国网站，通了才保留”。HTTP 探测通过数只是初筛数，不是最终可用数：很多活着的 VLESS 节点因为不讲 HTTP 也会被判失败，反过来通过的也未必真能代理外国流量。真正的代理验证二期必须在 GitHub Actions 里接 sing-box / Mihomo 内核，让节点去拉 google.com / youtube.com，返回 200 才算通过，本机沙箱做不了（TCP 会被接管）。
- 通过率 9.7% 的解读：失败里 4006 个是 5 秒超时（curl_exit_28），1027 个无回包（curl_exit_52）。50 并发经共享出口代理探测 5573 个节点时，超时可能一部分是代理拥塞，不全是节点已死，不能把 9.7% 直接读成真实可用率。协议偏差也很明显：通过的 538 个里 vmess 363、vless 158、trojan 16、ss 只有 1 个，而池子里 ss 占 4143 条——ss 节点基本不讲 HTTP，严格 HTTP 探测天然筛掉它们，不代表它们都死了。
- 弃掉的候选源：MetaFetch 的 list.b64 单独试过，解析 244 条，与 list.txt 的 244 条完全重复，未作为独立源加入。12 个已加入的源全部解析成功，无 404/超时/0 条的源。另：anaer/Sub 在试源时解析 2095 条，到全量跑时只剩 1795 条，上游池子本身在轮换，数字逐次跑都会变。
- 全量探测去重后全部节点，不再只测前 60 个。重命名优先用原名里的国家（orig_name，覆盖约 78% 的节点），原名无国家时才调 GeoIP（ip-api，带缓存）；GeoIP 也失败的标为未知。域名解析到 198.18.20.x 保留段时 ip-api 明确返回 reserved range，不是查询故障。
- 地理来源统计（通过的节点）：{'geoip': 237, 'orig_name': 246, 'unknown': 55}，其中 unknown 为原名和 GeoIP 都查不到国家的节点数。
- 推特/X 一期不做，只做 GitHub 公开聚合源。
- Cloudflare Pages 部署：根目录 index.html，订阅在 sub/v2ray 与 sub/clash（另有 .txt/.yaml 副本），_headers 已给订阅文件设 text/plain + no-cache。订阅地址：https://33ai.top/sub/v2ray 与 https://33ai.top/sub/clash。

## 部署与定时任务（2026-11-29 05:30 UTC 更新）
- 部署方式：deploy_pages.py 直传，不用 wrangler/Node。流程：GET upload-token 取 JWT → POST /pages/assets/check-missing → POST /pages/assets/upload（只传缺失文件）→ POST /pages/assets/upsert-hashes → multipart POST /deployments 建生产部署并轮询到 deploy/success。资产哈希 = blake3(base64(文件内容)+扩展名).hex()[:32]。Token 走存库 custom.cloudflare（dynamic_credentials surrogate），绝不写进文件/日志/参数。首个直传部署 id 02fca88e，9 个文件全已缓存、0 新传，线上验：home 200、nodes.json 538 条（未知 55）、sub/v2ray 解码 538 行、sub/clash 200、两张二维码图 200。
- 每小时定时任务：Muse cron `33ai-hourly-refresh`，Asia/Shanghai 每小时整点（首跑 2026-11-29 14:00 CST）：fetch_nodes.py 全量 → 同步 output/sub 到 dist/ → deploy_pages.py 直传 → curl 验线上条数；失败记 cron-runs.log 并上报，不静默。
- 真代理验证（Actions，二期，文件已备好、未跑通）：validate_real.py（链接→sing-box outbound，逐个拉 google.com + youtube.com，两个都 200 才保留）+ .github/workflows/validate.yml（每小时）。本地 --check-config-only 实测 538/538 链接可转 sing-box 配置。待 boss 做的两件事：gh auth login 后建仓库推代码；在仓库 Secrets 填 CLOUDFLARE_API_TOKEN（Cloudflare 后台新建，仅 Pages Edit 权限；保险库 Token 导不出来）与 CLOUDFLARE_ACCOUNT_ID。详见 README_ACTIONS.md。
