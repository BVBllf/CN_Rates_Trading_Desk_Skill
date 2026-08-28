# CN_Rates_Trading_Desk

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Spec](https://img.shields.io/badge/Spec-Agent%20Skills-blue)](https://agentskills.io/specification)
[![Language](https://img.shields.io/badge/Language-%E4%B8%AD%E6%96%87-red)](README.md)

> 面向中国利率债交易员的 AI 盯盘工作台 —— 一个 Agent Skill，把交易员「盘前晨报 → 盘中盯市 → 日终复盘 → 周/月报」的日常 SOP 工程化为半自动化工作流。

这是一个**纯工作流知识包**（SOP + 信号规则 + 模板），不含数据接口代码；自动取数依赖宿主环境的数据工具，详见下文「数据依赖与降级」。

## 为什么做这个

债券交易员的盯盘是典型的**多源、高频、强经验**工作：现券关键点位、国债期货形态、资金面边际变化、机构行为、一级发行、股债商汇联动、隔夜海外传导……信息散落在多个终端，复盘靠手工，盘感难沉淀。

本项目将这套工作流拆解为「数据感知 → 信号引擎 → 产出沉淀」三层，封装为一个 Skill：

- **A 类数据**：宿主数据工具支持时自动查询，不可用时降级为手动输入（`assets/market-data-template.md`，含单位标准化规则）
- **B 类数据手动槽位**：CNEX 债券分歧指数、分机构净买卖等内部数据，模板化喂入（`assets/confidential-data-template.md`），默认不落盘
- **信号规则化 + 留痕**：信号判定规则集中注册于 `references/signal-spec.md`（版本化管理，注册信号与市场观察严格分离），信号以 `rule_version + ruleset_version + trigger_evidence` 留痕；统计同时报告无条件胜率与加权兑现率，invalid 只用于真正不可评价情形，杜绝事后重构与统计注水

## 工作闭环

```
08:15 盘前晨报 ──────► 隔夜海外传导 + 今日一级/资金 + 关键点位预判
       │
盘中   盯市信号引擎 ──► 点位突破 / 期货引领现券 / 资金转松 / 机构行为 / 一级 / 联动
       │              （每个信号当场写入信号记录表）
17:00后 日终复盘 ────► 行情总览 + 五维归因 + 已记录信号逐条验证 + 策略沉淀
       │
周五/月末 周/月报 ──► 信号胜率（仅基于记录表）+ 曲线形态 + 策略库回顾
```

## 信号引擎（核心）

**8 条注册信号**（命中即发信号并留痕，判定标准以 `references/signal-spec.md` 注册版本为准）：

| rule_version | 信号 | 规则摘要 |
|---|---|---|
| breakout_v1.0 | 现券整数关口突破 | 触及关口 ±0.5bp 为测试；30 分钟不回落且收盘越过 ≥1bp = 兑现 |
| funding_ease_v1.0 | 资金转松启动 | 尾盘 DR007 低于 7 天 OMO 且继续走弱 → 次日早盘偏强 |
| inst_flow_v1.0 | 机构行为连续性 | 同类机构连续 ≥3 日同向净买卖 → 趋势延续（B类脱敏留痕） |
| intraday_reversal_v1.0 | 机构日内反转 | 券商自营日内由净卖转净买 → 短周期拐点（B类脱敏留痕） |
| futures_lead_v1.0 | 期货引领现券 | \|Δ期货\|>0.05元/5min 且 \|Δ现券\|<0.25bp → 现券跟随 |
| primary_issue_v1.0 | 一级发行联动 | 边际倍数高于近 5 次均值 / 发行利率低于二级估值 → 看下行 |
| overnight_ust_v1.0 | 美债隔夜传导 | 美债 10Y 变动 ≥5bp（实时源，禁用 FRED 日频）→ 开盘同向跳空 |
| fx_shock_v1.0 | 汇率冲击传导 | USDCNH 单日上行 >200pips（人民币贬值）→ 收益率上行压力 |

**市场观察**（只写分析提示，不进信号表、不统计）：CNEX 分歧指数变化、期货持仓形态与分时均线、盘口对峙、股商联动、美元指数与海外平静期。

所有阈值是经验默认值，校准须递增 `rule_version` 并在注册表登记。

## 数据依赖与降级

本 Skill **不自带取数能力**。所谓"自动查询"，指宿主环境已配置相应数据工具（如 Kimi Datasource、Wind/FRED/Yahoo 类 MCP 或插件）时由 Agent 调用；**未配置时逐项降级为手动输入**，并在报告中明确标注【数据缺失】——Skill 内建"不得编造数据"的全局铁律。

| 数据 | 首选来源 | 降级 |
|---|---|---|
| 现券/期货/资金面/一级发行 | Wind 类数据源 | 手动报数 |
| 美债 10Y **隔夜行情** | 实时行情源（Wind 全球债券、Yahoo ^TNX 等） | 手动报数 |
| 美债 10Y 历史序列/交叉验证 | FRED（DGS10，有约 1–2 个工作日发布时滞，**不作隔夜来源**） | — |
| 汇率/股指/商品 | Yahoo / Wind 类指数数据 | 手动报数 |
| CNEX 分歧指数、分机构净买卖 | 无公开接口，机构内部库 | 手动模板（`assets/confidential-data-template.md`，先确认机构授权） |

## 目录结构

```
CN_Rates_Trading_Desk/              # 仓库根目录即 Skill 目录（目录名 = frontmatter name）
├── SKILL.md                        # 主入口：依赖声明、工作流路由、全局铁律、信号记录纪律
├── references/
│   ├── pre-market.md               # 盘前晨报工作流 + 隔夜传导规则
│   ├── intraday.md                 # 盘中盯市信号引擎（六类信号）
│   ├── eod-review.md               # 日终复盘工作流 + 五维归因模板
│   ├── weekly-monthly.md           # 周报 / 月报模板 + 保密与统计纪律
│   └── signal-spec.md              # 信号规则注册表：各 rule_version 的触发/窗口/兑现标准/胜率口径
├── assets/
│   ├── market-data-template.md     # A类市场数据手工补录模板（含单位标准化规则）
│   ├── confidential-data-template.md # B类内部保密数据喂入模板（含机构授权前置条件）
│   └── signal-log-template.csv     # 信号记录表格式（仅表头，胜率统计唯一依据）
├── scripts/
│   └── validate.py                 # 结构校验：frontmatter、名称一致性、本地链接
├── examples/
│   ├── sample-eod-review.md        # 示例日终复盘（虚构数据）
│   └── sample-signal-log.csv       # 示例信号记录（虚构数据）
└── .github/workflows/validate.yml  # CI：push/PR 自动运行结构校验
```

## 安装与使用

```bash
git clone https://github.com/BVBllf/CN_Rates_Trading_Desk_Skill.git CN_Rates_Trading_Desk
```

（克隆命令末尾的 `CN_Rates_Trading_Desk` 是目标目录名，必须保持与 SKILL.md 的 frontmatter name 一致；通过 GitHub 网页下载 ZIP 解压后目录会带后缀，同样需改回 `CN_Rates_Trading_Desk`。）

将克隆得到的目录放入你所用客户端的技能目录。以 Kimi Code 为例，用户级目录为：

- `$KIMI_CODE_HOME/skills/`（默认 `~/.kimi-code/skills/`）
- `~/.agents/skills/`（通用目录，可被多个兼容客户端共享）

项目级则为 `.kimi-code/skills/` 或 `.agents/skills/`；也可用 `--skills-dir` 或 `config.toml` 的 `extra_skill_dirs` 指定。**技能目录约定可能随客户端版本变化，安装前请以你所用客户端的当前官方文档为准**（Kimi Code：Agent Skills 文档）。本仓库按 Agent Skills 开放规范组织，兼容 Kimi Code 及遵循同一规范的其他客户端（未逐一实测）。

安装后通过自然语言触发，例如：「生成债市盘前晨报」「现在帮我盯一下盘」「做今天的日终复盘」「生成本周债市周报」；Kimi Code 中也可显式调用 `/skill:CN_Rates_Trading_Desk`。

**可选：定时任务**。可由支持调度的 Agent 环境按 cron 触发晨报/复盘（示例：晨报 `15 8 * * 1-5`、日终 `20 17 * * 1-5`、周报 `0 18 * * 5`）。注意：简单 cron 不含交易日历与去重状态，月末任务需执行方自行判断是否最后交易日。

## 能力边界

- 期货盘口逐档买卖盘、CNEX 分歧指数、分机构净买卖**无公开接口**，按手动槽位喂入；
- 信号统计依赖使用者持续维护信号记录表，无留痕则无法统计（这是设计约束，不是缺陷）；
- 交易时段、活跃券代码、期货主力合约以中国货币网/中金所现行口径为准，Skill 内数值为撰写时口径。

## 合规与免责声明

- 本项目仅供学习与研究，**不构成任何投资建议**。
- 信号规则为个人经验总结，历史规律不代表未来，参数请结合自身盘感校准。
- **授权数据许可**：Wind 等授权终端数据是否允许上传至 AI 平台、会话内分析、留档或再分发，均以数据许可证及机构政策为准；未经确认不得上传或留档。
- **机构内部数据合规前置**：只有在所在机构明确允许将内部数据提交给当前 AI 平台、账号和部署环境时，才可喂入 B 类数据；对话内容本身可能被平台留存，"不落盘"不是充分保障。Skill 规则要求落盘文件默认只含脱敏定性结论；内部数据导出文件建议放在仓库目录之外（`.gitignore` 只是辅助——已提交进 Git 历史的数据仍可能残留）。同理，信号记录默认输出在对话中由用户自行保存，Agent 不主动写文件。
- 数据准确性依赖上游数据源，请以官方终端为准。

## License

[MIT](LICENSE) © 2026 BVBllf
