# 配置文件运维规矩

这个仓库里的客户端配置文件由用户本人拍板，Agent 负责运维。改之前先读完这一页。

## 铁规矩

**宁可断联，绝不直连，尤其是 Claude。**

- 这两份配置的深意是 AI 产品精准分组：Claude / Gemini / Muse / ChatGPT / Grok 各有专用组，用户会不定期抓包，避免 AI 流量钻空子。
- Claude 绝不能漏，CLI 和桌面端都算。AI 组只能在手动切换的节点和 REJECT 之间选，永远不放 DIRECT；节点挂了就断，不许静默直连。
- 其次才是：本地局域网不受影响，国内网站尽量走直连。
- 配置文件只是其中一层防火墙，用户还有其他层；但这一层的原则不打折。

## 只准动这五份

- `clash-verge.yaml` — Clash Verge 客户端配置
- `shadowrocket.conf` — Shadowrocket（苹果端）配置
- `vrtex_direct` — 自建直连规则集
- `vrtex_proxy` — 自建代理规则集
- `vrtex_antigravity` — Antigravity / Google AI 宽口径规则集（2026-12-13 新增，组名 🪐 Antigravity）

仓库里其他文件（节点脚本等）不在运维范围内，不要顺手改。新增文件（比如本文件和检查脚本）要先经用户同意。

## 工作方式

- 永远不直接改 `main`。开分支改、开 PR、用户看 diff 认可后由用户合并。
- 一次一个 PR，一个 PR 只做一件事，小步走。
- 不对已有规则做大规模改动：这套配置已成型、打磨了很久，只做最小必要改动。新增/调整优先用自建规则集（vrtex_direct / vrtex_proxy，Antigravity 用 vrtex_antigravity），不删表、不重构已有分组和顺序。查问题不用 PR，直接答。
- PR 说明里写清：改了哪几行、为什么、校验结果。改坏了 revert，不硬修。
- 仓库是公开的：节点链接、订阅地址、密钥永远不进这个仓库。

## 改的时候记住

- 小火箭的 `PROXY` 相当于节点选择，节点选择相当于 Clash 的手动切换，普通组和 AI 组没有混在一起，不要自作主张重构分组。
- `vrtex_proxy` / `vrtex_direct` 排在 Clash 规则最前面是故意的，不影响 AI 组，不要挪位置。
- AI 域名不进 `vrtex_proxy` / `vrtex_direct`，必须进各自的 AI 专用组，两份配置同步改。
- GoogleCN 规则集保留（2026-12-15 用户要求恢复，PR#5 曾整表删除、用户不认可）：它含 `DOMAIN-KEYWORD,google` 且走 DIRECT，所以 Google AI 伴随域名必须在它之前宽口径进 Gemini 组（googletagmanager 等已显式收录，2026-12-14 抓包实锤漏过）。教训：堵漏靠在表前面加显式规则，不整表删 CN 系规则集；删之前先问用户。
- AI 组要宽：宁可杀错不可漏放。共享域名收进多个 AI 组、组之间互抢都无所谓，反正都是手动切换同一节点；怕的是漏到直连或普通组。
- `myself` 节点已废弃，相关注释删掉即可，不要实现排除逻辑。
- `clash-verge.yaml` 是 CRLF 换行，编辑时保留，否则 diff 会变成全文件。
- 两份配置的分组和规则尽量保持一致；一处改了，检查另一处要不要同步。

## 自动检查

`.github/workflows/check-configs.yml` 在每个 PR 上跑 `scripts/check_configs.py`，拦住：

- AI 组或漏网之鱼里出现 DIRECT
- AI 组里没有 REJECT（断联兜底）
- 规则集行格式坏掉、或规则集里带策略
- Clash YAML 解析不过、规则集引用对不上
- 小火箭规则行缺策略、分组引用不存在的组

检查标红的 PR 不要合并，先修到绿。检查本身要改，先经用户同意。

## 已定的判断（2026-12-13）

- DNS防泄露组只有 REJECT，没有 DIRECT：HttpDNS 是 App 绕过系统 DNS 的后门，放行就等于让它拿到真实 IP 和查询记录；哪个 App 因此卡顿，抓包给它单独加直连特例，不开全局开关。
- WebRTC防泄露组是 REJECT / 手动切换（小火箭为节点选择），没有 DIRECT：STUN 直连会把真实 IP 告诉对方；要打语音时把这组切到手动切换、节点选 HY2，露出的也是节点 IP。
- Clash `allow-lan: false`：不给局域网其他设备共享代理端口，避免别人借道弄脏节点 IP；本机 TUN 不受影响。
- VS Code（Code.exe）不整进程进手动切换：它里面的 AI 插件走 AI 域名，域名规则已经分组；整进程进去会把插件市场、遥测、Git 流量全压到 AI 干净节点上。Cursor / Windsurf / Antigravity 是 AI IDE，保留整进程。
- 广告拦截规则排在 AI 规则之后，防止第三方规则集误杀 AI 域名。
- 美团、闲鱼的直连特例是抓包抓出来的，先不动；下次抓包直连时一并整理（包括小火箭引用 vrtex 规则集）。
