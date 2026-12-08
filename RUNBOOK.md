# 33ai.top 免费节点站 — 运维手册（RUNBOOK）

最后更新：2026-12-08。线上状态：**5 个节点，全部是 sing-box 真代理验证 + ping.pe 中国侧 TCP 检查双通过的**（中国大陆 13 个探针 ≥2 个通），国家：美国、加拿大；协议 vless / vmess；端口 443/80/2053/8443（端口不限 443，只要中国侧通就留）。订阅：https://33ai.top/sub/v2ray 与 https://33ai.top/sub/clash。最新部署：Actions run 48073188877（2026-12-08 13:43–13:58 UTC：抓取 12,098、去重 5,602、HTTP 初筛 1,167、sing-box 真验证 18/1167、中国侧检查 5/18），部署 id `00d8a210-fc55-4959-aae5-713ea49ceb58`，线上已验 5 条、全部 real_ok + china_ok。

## 1. 现在是什么状态

- boss 2026-11-29 定：只留真验证通过的节点。线上已从 HTTP 初筛名单（544 个）换成真验证名单（15 个），部署 id `3d9660a0-78a5-46d9-b1d0-59b37b69f271`，线上已验 15 条、全部 real_ok=true。
- **2026-12-08 新增中国侧关卡**：boss 在中国实测线上 19 条全部连不上——sing-box 只证明了“节点 → Google/YouTube”通，没测“中国 → 节点”。新流程在真验证之后加 `china_check.py`（ping.pe 中国大陆 13 个探针 TCP 检查，≥2 个通才保留；端口不限 443；HK/TW/JP/SG/KR 只影响排序），19 条里只有 5 条通过（美国 4 条、加拿大 1 条），其余 14 条中国侧 0/13 全灭。TCP 通 ≠ VLESS 握手一定能过墙（SNI 仍可能被 RST），最终以 boss 在自己电脑上的实测为准。详见第 5 节与 TEST_REPORT.md 末尾。
- 这一轮 Actions（run 46240050816，2026-11-29 07:53 UTC）：抓取总数 11,581、去重 5,609、HTTP 初筛通过 959（17.1%），sing-box 真验证 **15/959 通过（1.6%）**。上一轮是 13/945（1.4%），每轮数字都会略有不同，以最新一轮为准。
- 分工已变：**Actions 只验证 + 提交回仓库，不部署 Pages**；部署由 Muse 定时任务从仓库 raw 拉最新验证名单后直传。**CLOUDFLARE_API_TOKEN Secret 已不再需要**（不要再让 boss 去建它）。

## 2. 目录与文件

工作目录 `~/workspace/free-nodes/`：

| 文件 | 作用 |
|---|---|
| `fetch_nodes.py` | 抓取 12 个源 → 解析/去重/重命名 → HTTP 初筛 → 写 output/、sub/、TEST_REPORT.md、summary.json |
| `deploy_pages.py` | Pages 直传部署（不用 wrangler），见第 3 节 |
| `validate_real.py` | sing-box 真代理验证（只在 Actions 跑），见第 5 节 |
| `china_check.py` | 中国侧可达检查（ping.pe 13 个中国大陆探针 TCP，≥2 个通才保留；端口不限 443），见第 5 节 |
| `.github/workflows/validate.yml` | Actions 每 2 小时流程：抓取 → HTTP 初筛 → sing-box 真验证 → 中国侧检查 → 提交回仓库（不部署） |
| `README_ACTIONS.md` | Actions 说明（已过时一部分：CLOUDFLARE_API_TOKEN Secret 不再需要） |
| `index.html` | 前端（深色单文件，两张订阅卡片 + 二维码 + 节点表） |
| `qr-v2ray.png` / `qr-clash.png` | 本地生成的订阅二维码静态图 |
| `dist/` | Pages 实际部署目录（index.html、_headers、qr 图、output/、sub/） |
| `output/` | nodes.json、summary.json、sub-v2ray.txt、clash.yaml、real_validation.json（真验证后才有）、china_check.json（中国侧检查后才有） |
| `sub/` | v2ray、v2ray.txt、clash、clash.yaml（订阅地址本体） |
| `geo_cache.json` | GeoIP 缓存，别删 |
| `cron-runs.log` | 每小时 cron 运行记录（失败必记） |

## 3. 部署：deploy_pages.py 直传（2026-11-29 实测通过）

不用 wrangler、不用 Node。Token 走存库 `custom.cloudflare`，经
dynamic_credentials surrogate 注入；Token 值绝不出现在任何文件、日志、
命令参数里。首个直传部署 id `02fca88e`，9 个文件全已缓存、0 新传。

流程：GET upload-token 取 JWT（注意是 GET，POST 会 405）→
POST /pages/assets/check-missing → POST /pages/assets/upload（只传缺失文件，
JSON 数组，每项 {base64:true, key:hash, metadata:{contentType}, value:b64}）→
POST /pages/assets/upsert-hashes → multipart POST /deployments
（manifest + branch=main + _headers 文件字段）→ 轮询到 deploy/success，
且 file_count > 0。

资产哈希（错了会静默 404，必须精确）：
`blake3(base64(文件内容) + 扩展名，不带点).hex()[:32]`。
`_headers` 不进 manifest，作为部署请求的单独文件字段上传。

```bash
cd ~/workspace/free-nodes
python3 deploy_pages.py --dry-run   # 只算哈希，不部署
python3 deploy_pages.py              # 实部署，打印 deployment id 与 url
```

依赖：`blake3`（pip 已装；脚本里 import 失败时会自己 pip 安装一次）。

## 4. 每 2 小时定时任务（从仓库拉验证名单部署）

Muse cron `33ai-hourly-refresh`（标题已改为“从仓库拉验证名单部署 33ai.top（每2小时）”），Asia/Shanghai 每 2 小时整点，下一次 2026-11-29 18:00 CST。每轮：从仓库 raw 拉最新验证过的 output/nodes.json、summary.json、real_validation.json、sub/v2ray、sub/clash → 核对三数一致（nodes 条数 = v2ray 解码行数 = clash proxies 数，且每条 real_ok=true；0 条或对不上就不部署）→ 同步到 dist/ → deploy_pages.py 直传 → curl 验线上。结果追加到 `cron-runs.log`；失败要在运行汇报里明确写出，不静默。

**不要再跑本地 `fetch_nodes.py` 的 HTTP 初筛名单去覆盖线上**——线上只保留真验证通过的节点。`fetch_nodes.py` 现在只是 Actions 里抓取 + 初筛的那一步（它在 Actions 里跑，直连，不用代理；本机跑时走环境代理）。

deploy_pages.py 自带变化检测：本地节点集合与线上比变化 <5% 且数量差 <10 时跳过部署、不消耗 Pages 部署次数（免费档每月 500 次）。

## 5. 真代理验证（GitHub Actions，已跑通，2026-11-29）

- 仓库：yanyuol/33ai-nodes（公开），工作流 `.github/workflows/validate.yml` 每 2 小时自动跑 + 可手动触发。
- 流程：fetch_nodes.py 抓取 + HTTP 初筛 → 装 sing-box → `validate_real.py`（每个节点生成 sing-box 配置，唯一 outbound，本地 mixed 入口，curl 经该入口拉 google.com + youtube.com，两个都 200 才保留；另拉 api.ipify.org 记出口 IP；20 并发，一轮约 10 分钟）→ 通过的才重写 nodes.json（追加 real_* 字段）、订阅、clash.yaml、summary.json、real_validation.json → **git commit + push 回仓库，不部署 Pages**。
- 实测数字：run 46233649068：13/945 通过（1.4%）；run 46240050816：15/959 通过（1.6%）。每轮数字略有不同。
- 部署不在 Actions 里：Muse 定时任务从仓库 raw 拉验证名单后用 deploy_pages.py 直传。**CLOUDFLARE_API_TOKEN Secret 不再需要**，别再建了。
- 历史坑：fetch_nodes.py 曾写死本机沙箱代理 198.19.0.1:3128，Actions 里不通、第一轮抓了 0 条；已改成代理可选（FETCH_PROXY 环境变量优先，再是标准 https_proxy，没有就直连）。

### 5b. 中国侧可达检查（2026-12-08 新增，china_check.py）

- 原因：boss 2026-12-08 在中国实测，线上 19 条全部连不上。sing-box 验证跑在美国/欧洲 runner 上，只证明“节点 → Google/YouTube”通，完全没测“中国 → 节点”这一段。
- 方法：ping.pe（https://ping.pe）的 TCP 端口检查，中国大陆 13 个探针（成都/重庆/广州/南京/上海 Tencent，江苏电信/移动/联通，丽水电信/联通/移动，青岛/上海 Aliyun）。**≥2 个中国探针通才保留**；端口不限 443（boss 2026-12-08 纠正：2053、8443、2096、25555 等只要中国侧能通就留）；地区偏好 HK/TW/JP/SG/KR 只影响排序、不淘汰。
- 2026-12-08 对线上 19 条实测：**5 条通过**（8.6.112.0:443 美国 12/13；104.31.16.28:80 加拿大 13/13；104.20.0.89:2053 美国 13/13；141.193.213.21:8443 美国 13/13；news.zoom.us:8443 美国 13/13），**14 条 0/13 全灭**（含香港 156.245.232.239:35043、韩国 152.69.226.63:25555 与 161.118.136.62:23620、印度 6 条、巴西 1 条、美国 4 条）。通过的 5 条里有 3 条不是 443 端口（80、2053、8443），证明“只留 443”会错杀可用节点。
- ping.pe 调用要点（已踩过的坑，写进 china_check.py 了）：start_token 是 JWT、绑定取页那次请求的出口 IP（约 15 分钟有效），所以**整流程必须走同一条持久 TCP 连接**（http.client CONNECT 隧道；Actions 里直连，本机走 https_proxy），每请求一次 curl 必报 "Invalid start token"；POST 要带 Origin + X-Requested-With 头，urllib 直接 POST 会 403；跑完必须调 `ajax_stopTask.php` 释放服务端流，否则很快报 "Unable to create TCP stream for this client"（重试 3 次、退避 30/60 秒可恢复）；严格串行，节点间 sleep 10 秒。
- 备选接口结论：check-host.net 没有中国大陆节点（/locations 端点全部 404，check-tcp 在本机超时）；itdog.cn 自 2026-10 起所有任务端点强制点选人机验证，不能进无人值守流水线，只能人工抽查；一个上海电信住宅探针的免费 API（china-reach-audit）对 8.6.112.0:443 三次都报 blocked，但每次都带 cold_start_failure，结论不可信，未采用。
- 诚实局限：**TCP 通只证明 IP:端口能连，不等于 VLESS/VMess 握手一定能过墙**（SNI 特征仍可能被 RST，域名解析也可能被污染）；探针是机房节点不是住宅宽带，住宅封锁可能更严；真正的中国大陆 sing-box 全链路测试没有免费可靠渠道（GitHub Actions 无中国区 runner；阿里云/腾讯云免费试用要 boss 本人实名认证且只有 1-3 个月）。现阶段是两段拼接（中国侧 TCP + 节点侧 Google/YouTube），不是端到端实测，最终以 boss 在自己电脑上的实测为准。
- 输出：通过的节点追加 `china_ok` / `china_ok_count` / `china_probes` 字段；`output/china_check.json` 有逐节点 13 个探针明细；summary.json 追加 china_* 统计；中国侧 0 通过时工作流的 sanity check 会失败、不提交空名单，旧名单继续在线。

## 6. 已知坑（别再踩）

- 本机沙箱 TCP 直连是假的：连 203.0.113.99 都 0ms“接通”。一切“节点通不通”
  的结论只能来自经代理拿到真实 HTTP 状态码的探测，或 Actions 里的 sing-box。
- HTTP 初筛通过率不是真实可用率：ss 节点基本不讲 HTTP，会被大量筛掉；
  超时里有共享出口代理拥塞的成分。
- 直传部署的 upload-token 是 GET；资产哈希算法错了不报错、只会静默 404。
- dist/ 漏 output/ 会复现节点列表加载失败（SyntaxError: Unexpected token '<'）。
- 封面/订阅文件 scp 到 VPS 的旧坑与本站无关（本站不走 VPS）。
- 推特/X 一期不做：官方 API 无免费读档，第三方库要自有账号、有封号风险。

## 7. 手动全流程（出问题时按顺序跑）

```bash
cd ~/workspace/free-nodes
# 从仓库拉最新验证名单（不要跑本地 fetch_nodes.py 去覆盖线上）
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/output/nodes.json -o output/nodes.json
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/output/summary.json -o output/summary.json
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/output/real_validation.json -o output/real_validation.json
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/output/china_check.json -o output/china_check.json
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/sub/v2ray -o sub/v2ray && cp sub/v2ray sub/v2ray.txt
curl -s -m 30 https://raw.githubusercontent.com/yanyuol/33ai-nodes/main/sub/clash -o sub/clash && cp sub/clash sub/clash.yaml
cp output/nodes.json output/summary.json output/real_validation.json output/china_check.json dist/output/
cp sub/v2ray sub/v2ray.txt sub/clash sub/clash.yaml dist/sub/
python3 deploy_pages.py --force   # 换名单这种大变化时用 --force；平时不用
curl -s https://33ai.top/output/nodes.json | python3 -c "import sys,json; print(len(json.load(sys.stdin)))"
```
