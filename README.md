<div align="center">

<img src="assets/cover.png" alt="求职投递自动驾驶" width="720">

# 求职投递自动驾驶 · Job Apply Autopilot

#### 公司用系统筛你的简历，你也该有系统筛公司。

一款开源的求职自动化 Skill：AI 查 HR 消息、按你的口径筛岗投递、记台账去重、每天复盘，你只管面试。

[![GitHub stars](https://img.shields.io/github/stars/aijiajiaguo-png/job-apply-autopilot?style=flat&color=bd34fe)](https://github.com/aijiajiaguo-png/job-apply-autopilot)
[![License](https://img.shields.io/github/license/aijiajiaguo-png/job-apply-autopilot?style=flat&color=476aff)](LICENSE)

**第一次用、不懂技术？直接看 [`使用说明.md`](使用说明.md)** —— 五步上手、配置怎么填、常见问题都在里面。

</div>

## 👀 它长什么样

> 下图为演示画面（模拟界面），用来说明流程，不是软件真实录屏。

| 查 HR 消息 | 筛岗投递 | 台账复盘 |
| --- | --- | --- |
| ![查HR消息](assets/screenshots/demo-messages.png) | ![筛岗投递](assets/screenshots/demo-apply.png) | ![台账复盘](assets/screenshots/demo-ledger.png) |

## 🌟 核心特性

### 📩 消息值守
- 定时查五大平台 HR 消息，只在 HR 有真实提问时口语化短回。
- HR 主动打招呼、系统通知、纯表情不回，不刷存在感。
- 只争取线上面试；薪资底线、入职时间、offer 取舍只转达，不替你拍板。

### 🌍 五大平台
- 覆盖 BOSS直聘 / 智联招聘 / 前程无忧 / 猎聘 / 58同城。
- 只操作你本机已登录的浏览器页面，不调平台私有接口。

### 🎯 按口径筛岗
- 5 大方向 × 6 组关键词轮换，城市白名单 + 省会优先。
- 薪资下限过滤，排除销售 / 保安 / 纯教练 / 中介等不对口岗位。
- 投递成功后按 JD 动作词挑 1 张经历卡改词补发（≤60 字，同一公司只发一条）。

### 🛑 带刹车的自动驾驶
- 不碰验证码、滑块：遇到即停该平台并告诉你，绝不对抗风控。
- 每日上限 50（BOSS 24 / 智联 13 / 51job 10 / 58 3），建议新手先调到 20。
- 误投熔断、异常汇报，出了问题先停下来问你。

### 📒 台账与去重
- 统一台账 CSV + 去重清单 CSV，公司级去重：投递后同时记台账和去重清单，投前先查去重，同一家不重复投。
- 21:00 输出当日复盘：命中质量、关键词 / 城市 / 平台分析、次日策略。

### 🔍 全网搜岗
- 只读模式：用公开搜索 / 官网 / 公众号 / 社媒找岗位，输出报告与候选池。
- 不投递、不联系 HR，先看清楚再决定。

### 🔐 本地隐私
- 你的画像、经历、简历全部放在本地 `config.yaml`，不进仓库。
- 仓库内不含任何真实简历、手机号、邮箱、台账原件。

### 🆓 开源免费
- MIT 协议，完全开源。配合豆包 / Claude Code / Codex 等支持 SKILL.md 的 Agent 使用。

## 🚀 三步上手

```bash
# 1. 克隆到你的 skills 目录（或任意能被 Agent 读取的位置）
git clone https://github.com/aijiajiaguo-png/job-apply-autopilot.git

# 2. 复制并填写个人画像
cp assets/配置模板.yaml config.yaml
```

3. 让 Agent 读 `SKILL.md`，用定时任务每天 09 / 11 / 13 / 15 / 17 / 19 / 21 点触发。直接对 Agent 说：

> 读 job-apply-autopilot/SKILL.md，按 references/执行规则.md 跑一轮「查消息 + 投递」。

定时任务提示词：

> 读 job-apply-autopilot 的 SKILL.md，按 references/执行规则.md 执行一轮；21 点轮只做查消息 + 汇报 + 复盘，不投递。

## 📁 目录

```
SKILL.md                    入口（Agent 先读这个）
README.md
使用说明.md                 小白五步上手
LICENSE
assets/配置模板.yaml        个人画像与口径样例（全占位符）
assets/城市白名单.yaml      约 50 城白名单预设（可按方向删改）
references/                 执行规则、平台操作说明
scripts/记账工具.py         台账 / 去重 / 候选池命令行小工具（Python 标准库）
scripts/反馈工具.py         问题反馈：本地记录 + 生成预填 GitHub Issue 链接
.github/ISSUE_TEMPLATE/     GitHub Issue 反馈表单
```

## 🧰 记账工具示例

```bash
python scripts/记账工具.py check today
python scripts/记账工具.py check company "某某公司"
python scripts/记账工具.py ledger add --platform 智联招聘 --job 赛事执行 --company 某某体育 --city 南京 --salary 7-9千 --score 85 --status 已投递
python scripts/记账工具.py dedup add --platform 智联招聘 --company 某某体育 --city 南京 --job 赛事执行 --source 智联招聘
python scripts/记账工具.py pool add --platform 智联招聘 --job 赛事执行 --company 某某体育 --city 南京 --salary 7-9千 --score 85 --link https://example.com/job/1
```

默认数据目录为 `./data/`（已 gitignore），可用环境变量 `JOB_APPLY_HOME` 覆盖；重复公司 / 重复候选会自动跳过。

## 🐛 出问题怎么反馈

页面异常、按钮点不动、投递结果对不上、脚本报错，都可以直接反馈：

```bash
python scripts/反馈工具.py new --platform "BOSS直聘" --stage "附件简历" \
    --symptom "发送按钮点不动" --detail "选中简历后发送无反应，弹窗关不掉" --open
python scripts/反馈工具.py list        # 查看本地反馈记录
```

- 把 `config.yaml → feedback.repo_url` 填成你的仓库地址，生成的 Issue 链接才会指向你的仓库（留空则只存本地）。
- 不想跑脚本：直接到仓库 Issues → New issue → 选「问题反馈 / Bug report」表单填写。
- 也可以直接对 Agent 说「我要反馈」。
- 提交前请确认不含手机号、邮箱、真实姓名、简历正文等隐私信息。

## ⚠️ 已知限制

- 台账和去重是两条命令：`ledger add` 后还要 `dedup add`，漏了第二条下次可能重复投同一家（示例见上）。
- 猎聘网页端不支持自动投递（只查消息）；前程无忧站内消息网页端 403（跳过并说明）。
- BOSS直聘「发送附件简历」弹窗在部分版本自动化点不动，此时会转告你手动补发，并已先向 HR 说明。
- 各平台页面结构随时可能改版，`平台操作说明.md` 是经验不是契约；失效时按「重读 DOM → 小步验证」处理。
- 自动化投递存在误投 / 触发风控的可能，请控制频率（默认每日 ≤50，每平台每轮 2–3 家）并留意汇报里的异常项。

## 🔒 隐私与合规

- 仓库内不含任何真实简历、手机号、邮箱、台账原件；`config.yaml` 与 `data/` 已加入 `.gitignore`。
- 请仅用于本人求职；遵守各招聘平台用户协议，不对抗风控、不批量注册 / 群发。

## ⚖️ License

MIT — 见 [LICENSE](LICENSE)。欢迎 Issue / PR 补充新平台的选择器与踩坑经验。

## 🌟 Star History

[![Star History Chart](https://api.star-history.com/image?repos=aijiajiaguo-png/job-apply-autopilot&type=date&legend=top-left)](https://www.star-history.com/#aijiajiaguo-png/job-apply-autopilot&type=date)

---

<div align="center">

**⚡ 求职投递自动驾驶** —— AI 查消息、筛岗、记台账，你只管面试。🚀

</div>
