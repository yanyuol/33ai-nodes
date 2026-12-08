# 免费节点聚合 - 实测报告

- 时间：2026-11-29 07:56:19 UTC（UTC 开始 2026-11-29 07:56:19）
- 脚本：fetch_nodes.py，全量探测去重后全部 5609 个节点，探测：curl HTTP(S) 经代理 5s 超时，并发 50（latency 为 curl 总耗时，含代理开销，不是节点纯 RTT）

## 来源
- free18/v2ray:v.txt: {'ok': True, 'lines': 357, 'parsed': 276, 'via': 'jsDelivr', 'bytes': 130869}
- Pawdroid/Free-servers:sub: {'ok': True, 'lines': 15, 'parsed': 14, 'via': 'jsDelivr', 'bytes': 4712}
- ermaozi/get_subscribe:subscribe/v2ray.txt: {'ok': True, 'lines': 431, 'parsed': 314, 'via': 'jsDelivr', 'bytes': 77395}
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
- free18/v2ray:v.txt: 解析 276 条，去重后贡献 205 条，其中通过 20 条
- Pawdroid/Free-servers:sub: 解析 14 条，去重后贡献 6 条，其中通过 0 条
- ermaozi/get_subscribe:subscribe/v2ray.txt: 解析 314 条，去重后贡献 238 条，其中通过 32 条
- mahdibland/V2RayAggregator:sub/sub_merge.txt: 解析 4332 条，去重后贡献 3899 条，其中通过 369 条
- mahdibland/V2RayAggregator:sub/sub_merge_yaml.yml: 解析 4376 条，去重后贡献 39 条，其中通过 10 条
- lanzm/MetaFetch:list.txt: 解析 244 条，去重后贡献 85 条，其中通过 3 条
- anaer/Sub:clash.yaml: 解析 1795 条，去重后贡献 1137 条，其中通过 109 条
- chengaopan/AutoMergePublicNodes:list.yml: 解析 95 条，去重后贡献 0 条，其中通过 0 条
- peasoft/NoMoreWalls:list.yml: 解析 100 条，去重后贡献 0 条，其中通过 0 条
- zhangkaiitugithub/passcro:speednodes.yaml: 解析 5 条，去重后贡献 0 条，其中通过 0 条
- ripaojiedian/freenode:sub: 解析 15 条，去重后贡献 0 条，其中通过 0 条
- ripaojiedian/freenode:clash: 解析 15 条，去重后贡献 0 条，其中通过 0 条

## 数量
- 抓取总数：11581
- 去重后（host:port）：5609
- 各协议（去重前）：{'vless': 1463, 'trojan': 1876, 'vmess': 4102, 'ss': 4140}
- 验证样本：5609（全量，去重后全部节点）
- HTTP 探测通过（严格探测，下限）：543，通过率 9.7%
- 订阅文件节点数：543（仅探测通过的节点）
- 失败原因：{'curl_exit_28_http_000': 3991, 'curl_exit_52_http_000': 1074, 'curl_exit_7_http_000': 1}

## 国家分布 Top 10（通过的节点）
- 🇨🇦 加拿大-CA: 通过 170 个
- 🇺🇸 美国-US: 通过 157 个
- 🌐 未知-XX: 通过 52 个
- 🇨🇾 塞浦路斯-CY: 通过 38 个
- 🇩🇪 德国-DE: 通过 20 个
- 🇫🇷 法国-FR: 通过 15 个
- 🇸🇬 新加坡-SG: 通过 9 个
- 🇨🇿 捷克-CZ: 通过 9 个
- 🇦🇺 澳大利亚-AU: 通过 9 个
- 🇳🇱 荷兰-NL: 通过 8 个

## 重命名示例（订阅文件前 10 条）
- 🇨🇾 塞浦路斯-CY-01 | vmess | 154.92.9.94:80 | 179.7ms | 原名：🏁RELAY-154.92.9.94-7915
- 🇨🇾 塞浦路斯-CY-02 | vmess | 154.92.9.96:80 | 185.4ms | 原名：🏁RELAY-154.92.9.96-7914
- 🇨🇦 加拿大-CA-01 | vmess | 172.67.27.227:2095 | 193.4ms | 原名：🏁RELAY-172.67.27.227-7771
- 🇨🇾 塞浦路斯-CY-03 | vmess | 154.92.9.98:80 | 217.9ms | 原名：🏁RELAY-154.92.9.98-7913
- 🇨🇾 塞浦路斯-CY-04 | vmess | 154.92.9.191:80 | 219.7ms | 原名：🏁RELAY-154.92.9.191-7943
- 🇨🇦 加拿大-CA-02 | vmess | 23.227.38.22:8080 | 220.9ms | 原名：🏁RELAY-23.227.38.22-0621
- 🇨🇦 加拿大-CA-03 | vmess | 172.67.211.43:2095 | 226.8ms | 原名：🏁RELAY-172.67.211.43-7786
- 🇨🇦 加拿大-CA-04 | vmess | 172.67.37.107:2095 | 229.2ms | 原名：🏁RELAY-172.67.37.107-7768
- 🇨🇦 加拿大-CA-05 | vmess | 23.227.38.23:8080 | 229.4ms | 原名：🏁RELAY-23.227.38.23-0629
- 🇨🇦 加拿大-CA-06 | vmess | 172.67.212.44:80 | 231.9ms | 原名：🏁RELAY-172.67.212.44-7784

## 局限性
- 【已作废】上一轮 socket TCP 测得 60/60、100% 全通是假的：本机沙箱出口会接管任意公网 IP 的 TCP（连 TEST-NET 203.0.113.99:443 都 0.0ms 接通，TLS 随后报 WRONG_VERSION_NUMBER），curl telnet 探测也被代理 CONNECT 200 欺骗。
- 本轮改用经代理的真实 HTTP(S) 请求探测（必须拿到上游 HTTP 状态码才算通过），对照组：1.1.1.1:443 预期通过，203.0.113.99:443 预期失败。
- 探测对照组实测：{'1.1.1.1:443': {'ok': True, 'latency_ms': 279.4, 'error': ''}, '203.0.113.99:443': {'ok': False, 'latency_ms': None, 'error': 'curl_exit_52_http_000'}}
- 该 HTTP 探测很严格：不讲 HTTP(S) 的 VLESS/VMess 节点（无 HTTP 回退、SNI 门禁的 TLS）即使活着也会被判失败，所以通过数是下限，不是真实可用率。
- 未验证兜底：否。若为是，订阅文件含重命名后样本全部节点，nodes.json 里 ok=null、tcp_error=unverifiable_in_sandbox，不谎称失败。
- 真实验证（二期）必须在有真实网络的地方跑：GitHub Actions 定时任务里接 sing-box / Mihomo 内核做协议握手 + 测速，不能在本机沙箱跑。
- 【boss 2026-11-29 新定保留标准】最终保留的标准不是本报告的 curl HTTP 探测通过，而是“用节点当代理去访问外国网站，通了才保留”。HTTP 探测通过数只是初筛数，不是最终可用数：很多活着的 VLESS 节点因为不讲 HTTP 也会被判失败，反过来通过的也未必真能代理外国流量。真正的代理验证二期必须在 GitHub Actions 里接 sing-box / Mihomo 内核，让节点去拉 google.com / youtube.com，返回 200 才算通过，本机沙箱做不了（TCP 会被接管）。
- 全量探测去重后全部节点，不再只测前 60 个。重命名优先用原名里的国家（orig_name，覆盖约 78% 的节点），原名无国家时才调 GeoIP（ip-api，带缓存）；GeoIP 也失败的标为未知。域名解析到 198.18.20.x 保留段时 ip-api 明确返回 reserved range，不是查询故障。
- 地理来源统计（通过的节点）：{'geoip': 241, 'orig_name': 250, 'unknown': 52}，其中 unknown 为原名和 GeoIP 都查不到国家的节点数。
- 推特/X 一期不做，只做 GitHub 公开聚合源。
- Cloudflare Pages 部署：根目录 index.html，订阅在 sub/v2ray 与 sub/clash（另有 .txt/.yaml 副本），_headers 已给订阅文件设 text/plain + no-cache。订阅地址：https://33ai.top/sub/v2ray 与 https://33ai.top/sub/clash。
- 部署方式（2026-11-29 05:30 UTC 实测通过）：deploy_pages.py 直传，不用 wrangler/Node。流程：GET upload-token 取 JWT → POST /pages/assets/check-missing → POST /pages/assets/upload（只传缺失文件）→ POST /pages/assets/upsert-hashes → multipart POST /deployments 建生产部署并轮询到 deploy/success。资产哈希 = blake3(base64(文件内容)+扩展名).hex()[:32]，错了会静默 404。Token 走存库 custom.cloudflare（dynamic_credentials surrogate），绝不写进文件/日志/参数。首个直传部署 id 02fca88e，9 个文件全已缓存、0 新传，线上验 nodes.json 538 条。
- 每小时定时任务：Muse cron `33ai-hourly-refresh`，Asia/Shanghai 每小时整点（首跑 2026-11-29 14:00 CST）：fetch_nodes.py 全量 → 同步 output/sub 到 dist/ → deploy_pages.py 直传 → curl 验线上条数；失败记 cron-runs.log 并上报，不静默。
- 真代理验证（Actions，二期，文件已备好、未跑通）：validate_real.py（链接→sing-box outbound，逐个拉 google.com + youtube.com，两个都 200 才保留）+ .github/workflows/validate.yml（每小时）。本地 --check-config-only 实测 538/538 链接可转 sing-box 配置。待 boss 做的两件事：gh auth login 后建仓库推代码；在仓库 Secrets 填 CLOUDFLARE_API_TOKEN（Cloudflare 后台新建，仅 Pages Edit 权限；保险库 Token 导不出来）与 CLOUDFLARE_ACCOUNT_ID。详见 README_ACTIONS.md。

## 2026-11-29 08:07 UTC 更新：线上已换成真代理验证名单（boss 已定只留 13→15 个）

- Actions run 46240050816（2026-11-29 07:53 UTC）：抓取总数 11,581、去重 5,609、HTTP 初筛通过 959（17.1%），sing-box 真代理验证（每个节点拉 google.com + youtube.com，两个都 200 才保留）**15/959 通过（1.6%）**。上一轮 run 46233649068 是 13/945（1.4%），每轮数字略有不同，以最新一轮为准。
- 15 个通过节点：国家美国、香港、韩国、荷兰、印尼、印度；协议 vless / vmess；每条 nodes.json 里都有 real_ok=true、real_google_ms、real_youtube_ms、real_exit_ip。
- 线上已切换：2026-11-29 08:07 UTC 用 deploy_pages.py --force 直传部署，部署 id `3d9660a0-78a5-46d9-b1d0-59b37b69f271`，线上已验 nodes.json 15 条（= v2ray 解码 15 行 = clash proxies 15 个）、首页 200、两条订阅 200。
- 分工已变：**Actions 只验证 + 提交回仓库，不部署 Pages**；部署由 Muse 定时任务 `33ai-hourly-refresh` 每 2 小时从仓库 raw 拉最新验证名单后直传。**CLOUDFLARE_API_TOKEN Secret 已不再需要**。
- 历史坑：fetch_nodes.py 曾写死本机沙箱代理 198.19.0.1:3128，Actions 第一轮（46230303802）所有源 30 秒超时、抓了 0 条；已改成代理可选（FETCH_PROXY 环境变量优先，再是标准 https_proxy，没有就直连）。
- Pages 部署省次数：deploy_pages.py 带变化检测（节点集合变化 <5% 且数量差 <10 时跳过部署），定时任务和 Actions 都是每 2 小时，一月最多 360 次部署 < 500 次免费额度。R2 不开（要后台启用 + 绑卡，boss 说算了）。

## 2026-12-08 更新：中国侧可达检查上线（boss 在中国实测 19 条全不通之后）

- 问题：Actions 的 sing-box 验证只证明“节点 → Google/YouTube”通（runner 在美国/欧洲），没测“中国 → 节点”这一段。boss 2026-12-08 在中国实测，线上 19 条全部连不上。
- 新增 `china_check.py`：ping.pe 中国大陆 13 个探针 TCP 检查，≥2 个通才保留；端口不限 443（boss 纠正：2053/8443 等只要中国侧通就留）；HK/TW/JP/SG/KR 只影响排序。接进 `.github/workflows/validate.yml`（真验证之后、提交回仓库之前），产出 `output/china_check.json`（逐节点探针明细）与 nodes.json 的 china_* 字段。
- 对线上 19 条实测（2026-12-08，ping.pe，逐条明细在 /tmp/china_results.json）：**5 条通过**——8.6.112.0:443（美国 vless，12/13）、104.31.16.28:80（加拿大 vmess，13/13）、104.20.0.89:2053（美国 vless，13/13）、141.193.213.21:8443（美国 vmess，13/13）、news.zoom.us:8443（美国 vmess，13/13）；**14 条 0/13 全灭**——avgobeat.org:443、169.197.141.159:443、3h-unitedstates1.09vpn.com:80、192.9.250.241:443（美国）、191.217.215.228:2096（巴西）、152.69.226.63:25555 与 161.118.136.62:23620（韩国）、156.245.232.239:35043（香港）、13.140.56.100:14430、152.67.8.205:80、wallweb-fae2/f078.shipzo.tech:443、xray-ikmqcro3-rapid-river-6.cloady.io:443、xray-dmr3b3hy-calm-maple-7.cloady.io:443（印度）。通过的 5 条里 3 条不是 443 端口，证明“只留 443”会错杀可用节点。
- 首轮带中国侧关卡的 Actions（run 48073188877，2026-12-08 13:43–13:58 UTC）：抓取 12,098、去重 5,602、HTTP 初筛 1,167（20.8%）、sing-box 真验证 18/1167（1.5%）、中国侧检查 5/18（27.8%），最终上线 5 条（全美国：104.17.158.168:443 vless、141.193.213.20:8443 vmess、141.193.213.21:8443 vmess、170.114.52.2:443 vless、news.zoom.us:8443 vmess，全部中国 13/13），部署 id `00d8a210-fc55-4959-aae5-713ea49ceb58`，线上已验 nodes 5 = v2ray 5 行 = clash 5 个、首页 200、两条订阅 200。注意每轮重新抓取，最终名单每轮都不同，以最新一轮为准。
- ping.pe 调用坑（已写进 china_check.py）：start_token 绑定取页请求的出口 IP，整流程必须走同一条持久连接；POST 需 Origin + X-Requested-With 头；跑完调 ajax_stopTask.php 释放流，否则报 "Unable to create TCP stream"（重试可恢复）；严格串行、节点间 sleep 10 秒。
- 备选接口：check-host.net 无中国大陆节点（/locations 全部 404，check-tcp 超时）；itdog.cn 自 2026-10 起所有任务端点强制点选人机验证，只能人工抽查；上海电信住宅探针免费 API（china-reach-audit）对 8.6.112.0:443 三次都报 blocked，但每次都带 cold_start_failure，不可信，未采用。
- 诚实局限：TCP 通 ≠ VLESS 握手一定能过墙（SNI 仍可能被 RST）；探针是机房节点不是住宅宽带；中国大陆 sing-box 全链路测试无免费可靠渠道（Actions 无中国区 runner；阿里云/腾讯云试用要 boss 本人实名认证且仅 1-3 个月）。现阶段是两段拼接，最终以 boss 在自己电脑上的实测为准。
