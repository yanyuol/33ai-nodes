# 33ai.top 真代理验证（GitHub Actions）— boss 待办说明

## 现状

- 站点已上线：https://33ai.top/ ，现在展示的是 **HTTP 初筛**通过的 538 个节点
  （12 个 GitHub 聚合源、总数 11,562、去重 5,573，全量初筛通过 538 个、9.7%）。
- HTTP 初筛只是下限：它只测节点端口回不回 HTTP 状态码。很多活着的节点
  因为不讲 HTTP 会被判失败，反过来通过的也未必真能代理外国流量。
- boss 新定的保留标准：**用节点当代理访问外国网站（Google / YouTube），
  通了才保留**。这个验证本机沙箱做不了，只能在 GitHub Actions 跑。

## 为什么本机沙箱跑不了真代理验证

本机沙箱的出口会接管任意公网 TCP：连不存在的保留段 IP
（203.0.113.99:443）都 0ms“接通”，随后 TLS 才报错。sing-box 在这里
跑，拨号阶段就是假的，测出来的通过率没有任何意义。GitHub Actions
的 runner 有真实网络，sing-box 才能真正握手、真正拉外国网站。

## 需要 boss 动手的两件事（2026-11-29 更新：都已做完）

> **2026-11-29 更新：以下两件都已做完，不用再做了。**仓库已建（yanyuol/33ai-nodes），Actions 已跑通；而且工作流已改成“只验证 + 提交回仓库，不部署 Pages”，所以 **`CLOUDFLARE_API_TOKEN` Secret 已不再需要**，不用去 Cloudflare 后台新建 Token。部署由 Muse 定时任务从仓库拉验证名单后直传。

### 1. 建仓库并把代码推上去

~~本机没有 GitHub 登录（`gh auth status` 未登录），推不了库。~~已接通（账号 yanyuol），仓库 yanyuol/33ai-nodes 已建并推了全部文件。

### 2. 在 GitHub 仓库里填 Secrets

只需要 `CLOUDFLARE_ACCOUNT_ID`（已填，`d1d5ad38d5ab88d46f5b3cb491bce896`）。`CLOUDFLARE_API_TOKEN` 不再需要。

## 推上去之后会自动发生什么

- `.github/workflows/validate.yml` 每小时整点跑一次，也可以手动点 Run workflow。
- 每轮：`fetch_nodes.py` 重新抓 12 个源并全量初筛 → 下载最新 sing-box →
  `validate_real.py`（20 并发）逐个节点拉 google.com + youtube.com，
  两个都 200 才保留 → **`china_check.py`（ping.pe 中国大陆 13 个探针
  TCP 检查，≥2 个通才保留；端口不限 443）** → 同步到 dist/ →
  提交回仓库（不部署 Pages；部署由 Muse 定时任务从仓库拉名单后直传）。
- 一轮约 15–20 分钟（真验证约 10 分钟 + 中国侧检查约 5–10 分钟，串行）。
- 如果真验证或中国侧检查一轮 0 个通过，工作流会主动失败、**不部署空站**，旧站继续
  在线；失败原因在 Actions 日志里，`output/real_validation.json` 有
  逐节点的失败原因，`output/china_check.json` 有逐节点中国探针明细。
- 通过数预计会比 538 少：HTTP 初筛通过的不一定真能代理，ss 节点在
  初筛里几乎全灭（不讲 HTTP），但在真验证里 ss 是能正常代理的，
  所以真验证也可能把一部分初筛漏掉的节点捞回来——前提是它们在
  初筛名单里。当前流程是“初筛 → 真验证”，初筛漏掉的节点进不了
  真验证，这是已知局限，后续可以把初筛放宽到全量去重节点再真验证。

## 文件清单

| 文件 | 作用 |
|---|---|
| `validate_real.py` | 真代理验证脚本：链接 → sing-box outbound → 逐个拉 Google/YouTube → 只保留通过的，重写 nodes.json / 订阅 / clash.yaml |
| `china_check.py` | 中国侧可达检查：ping.pe 13 个中国大陆探针 TCP 检查，≥2 个通才保留（端口不限 443）；追加 china_* 字段，写 output/china_check.json。TCP 通 ≠ VLESS 握手一定能过墙，最终以 boss 在中国自己电脑上的实测为准 |
| `.github/workflows/validate.yml` | 每 2 小时 Actions 流程：抓取 → 装 sing-box → 真验证 → 中国侧检查 → 提交回仓库（不部署 Pages） |
| `fetch_nodes.py` | 抓取 + HTTP 初筛（已在跑，每小时 Muse 定时任务也在用它） |
| `deploy_pages.py` | 不用 wrangler 的 Pages 直传部署（存库 Token，Muse 定时任务用） |
| `output/real_validation.json` | 真验证跑完才有：逐节点结果（google/youtube 状态码、延迟、出口 IP、失败原因） |
| `output/china_check.json` | 中国侧检查跑完才有：逐节点 13 个中国大陆探针的 TCP 通断与延迟（2026-12-08 新增） |

## 本地能验什么、不能验什么

- 能验：`python3 validate_real.py --check-config-only` —— 538/538 个
  链接都能转成合法的 sing-box outbound（含 2 个 VLESS reality 节点），
  2026-11-29 05:30 UTC 实测通过。
- 不能验：真正的代理连通性（本机没 sing-box，也没真实网络）。
  第一次真跑要在 Actions 里看结果。
