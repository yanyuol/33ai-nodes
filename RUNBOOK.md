# 33ai.top 免费节点站 — 运维手册（RUNBOOK）

最后更新：2026-11-29 05:35 UTC。线上状态：538 个节点（HTTP 初筛通过），
未知 55 个。订阅：https://33ai.top/sub/v2ray 与 https://33ai.top/sub/clash。

## 1. 现在是什么状态

- 12 个 GitHub 聚合源，总数 11,562，去重 5,573，全量 HTTP 初筛通过 538 个（9.7%）。
- 通过率低不是全死了：严格 HTTP 探测筛掉了不讲 HTTP 的节点（ss 4,143 条里
  只通过 1 个），4,006 个是 5 秒超时（含共享出口代理拥塞）。通过数是下限。
- boss 新定保留标准：用节点当代理访问外国网站（Google/YouTube）通了才保留。
  真验证只能在 GitHub Actions 跑（见第 5 节），现在线上仍是 HTTP 初筛名单。

## 2. 目录与文件

工作目录 `~/workspace/free-nodes/`：

| 文件 | 作用 |
|---|---|
| `fetch_nodes.py` | 抓取 12 个源 → 解析/去重/重命名 → HTTP 初筛 → 写 output/、sub/、TEST_REPORT.md、summary.json |
| `deploy_pages.py` | Pages 直传部署（不用 wrangler），见第 3 节 |
| `validate_real.py` | sing-box 真代理验证（只在 Actions 跑），见第 5 节 |
| `.github/workflows/validate.yml` | Actions 每小时流程 |
| `README_ACTIONS.md` | 给 boss 的待办说明（推库 + 填 Secrets） |
| `index.html` | 前端（深色单文件，两张订阅卡片 + 二维码 + 节点表） |
| `qr-v2ray.png` / `qr-clash.png` | 本地生成的订阅二维码静态图 |
| `dist/` | Pages 实际部署目录（index.html、_headers、qr 图、output/、sub/） |
| `output/` | nodes.json、summary.json、sub-v2ray.txt、clash.yaml、real_validation.json（真验证后才有） |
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

## 4. 每小时定时任务

Muse cron `33ai-hourly-refresh`，Asia/Shanghai 每小时整点，首跑
2026-11-29 14:00 CST。每轮：fetch_nodes.py 全量 → 同步 output/sub 到
dist/ → deploy_pages.py 直传 → curl 验线上（home 200、nodes.json 条数
与本地一致、两个订阅 200）。结果追加到 `cron-runs.log`；失败（抓取失败、
部署失败、线上条数对不上、通过数 <100 或比上一轮跌超 50%）要在运行
汇报里明确写出，不静默。正常时只简报数字。

这轮 cron 只做 HTTP 初筛 + 部署，不做真代理验证。

## 5. 真代理验证（GitHub Actions，二期，文件已备好、未跑通）

- `validate_real.py`：读 output/nodes.json + sub/v2ray.txt（顺序一一对应），
  每个节点生成 sing-box 配置（唯一 outbound，本地 mixed 入口），启动
  sing-box，curl 经该入口拉 google.com + youtube.com，两个都 200 才保留；
  另拉 api.ipify.org 记出口 IP。20 并发，一轮约 5–10 分钟。
  通过的才重写 nodes.json（追加 real_* 字段）、订阅、clash.yaml、
  summary.json（追加 real_* 统计）；0 通过时不部署空站（workflow 有检查）。
- 本地可验的：`python3 validate_real.py --check-config-only` ——
  2026-11-29 实测 538/538 链接可转 sing-box 配置（含 2 个 VLESS reality 节点）。
- 本地不能验的：真正连通性（没 sing-box、没真实网络）。第一次真跑看 Actions 日志。
- 待 boss 做的两件事（见 README_ACTIONS.md）：① `gh auth login` 后建仓库
  推代码（本机未登录 GitHub）；② 仓库 Secrets 填 `CLOUDFLARE_API_TOKEN`
  （Cloudflare 后台新建，仅 Account / Cloudflare Pages / Edit；保险库
  Token 导不出来）与 `CLOUDFLARE_ACCOUNT_ID`（d1d5ad38d5ab88d46f5b3cb491bce896）。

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
python3 fetch_nodes.py
cp output/nodes.json output/summary.json dist/output/
cp sub/v2ray sub/v2ray.txt sub/clash sub/clash.yaml dist/sub/
python3 deploy_pages.py
curl -s https://33ai.top/output/nodes.json | python3 -c "import sys,json; print(len(json.load(sys.stdin)))"
```
