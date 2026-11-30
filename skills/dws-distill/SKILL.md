---
name: dws-distill
description: >-
  存量设计蒸馏（维护者离线工具）：让 AI 逐个读存量资产的加工代码、写"资产卡"，再汇总归纳出现网怎么拆、为什么。
  分两步：出卡（脚本调度无界面 run，并发、进度、续跑都在脚本里）→ 归纳（试点：总表、遮名卡片、AI 小结）。
  另有脚本统计版概况。方法见 docs/distill-design.md。
---

# 存量设计蒸馏 Skill

> AI 管意思（读代码、写卡、归纳），脚本管数（调度、校验、统计、出网检查）。结论是"现网怎么做"，不是"怎样做才对"。

## 1. 前置：先跑完逆向解析

本工具不解析制品。输入是逆向 skill 的产出：每个资产一个文件夹，里面有 `knowledge_draft.json`（`run.py analyzer` / `run.py batch` 的产物）。没跑过逆向就先让用户跑逆向，不要自己造草案。

## 2. 人怎么跑

双击本 skill 目录里的 `distill.bat`，按提示填目录。它调的是：

```bash
python {dws-distill 的 scripts 目录}/distill.py --ask
```

| 选项 | 做什么 | 会问什么 |
|---|---|---|
| 出资产卡 | 逐资产起阅读员写卡 | 逆向产出根目录、输出目录、并发数、资产清单、先试跑几个、启动器附加参数、启动器 |
| 出试点小结 | 卡齐后一次出齐：总表、遮名卡片、AI 小结 | 输出目录；第二遍阅读的输出目录（同批读了两遍才填，用来比对） |
| 看进度 | 打印进度文件 | 输出目录 |

- 输入目录和输出目录同级（输出目录缺省=根目录同级的 `<根目录名>_cards`）；无界面 run 的工作目录是它们的上一级。
- 启动器自动找 `nga`、`opencode`，起调形态与评测相同：`run --command distill-read --title … <输出目录> <资产>`。
- 跑完的标志是窗口打印总结。中途关掉没关系，再跑一次只补没完成的。
- 输出里出现 permission / denied 字样=无界面模式没人点授权：出卡时在"启动器附加参数"里填放行参数（如 `--auto`）。

命令行形态：

```bash
python {dws-distill 的 scripts 目录}/distill.py read --root {逆向产出根目录} --out {输出目录} --jobs 10 [--list {清单文件}] [--limit {个数}]
python {dws-distill 的 scripts 目录}/distill.py status --out {输出目录}
python {dws-distill 的 scripts 目录}/distill.py digest --out {输出目录} [--compare {第二遍的输出目录}]
python {dws-distill 的 scripts 目录}/distill.py mask --out {输出目录} [--assets {资产目录名} ...]
python {dws-distill 的 scripts 目录}/distill.py summarize --out {输出目录}
```

- `read` 退出码：0 全部完成；1 有失败（列清单）；2 参数或目录错；130 被中断。失败的资产默认不再跑，`--retry-failed` 才重新排队。
- `digest` 每张卡一行、资产用代号，两遍阅读时 `--compare` 给拆的深度与步骤数的一致数。
- `summarize` 只用于试点规模（上限 60 张卡）。

## 3. 阅读员与小结员（由命令非交互调起，不设专门 agent）

- `commands/distill-read.md`：参数 `<输出目录> <资产目录名>`。阅读员的全部指令在 `<输出目录>/_internal/tasks/<资产目录名>.txt`（每次尝试前生成，含绝对路径和上次的失败原因）。
- 读法=`references/reader-guide.md`，卡片结构=`assets/asset-card-template.json`；两者都经 `peek guide` / `peek template` 取，不依赖 skill 目录的读权限。
- `commands/distill-summarize.md`：读 `_internal/masked_cards.md`，写 `summary.md`。
- 调阅读员的提示词改 `references/reader-guide.md`；改卡片字段同时改模板和 `distill_card.check_card`。

## 4. 查询与校验（阅读员用，维护者也可用）

| 命令 | 看什么 |
|---|---|
| `peek overview --out {输出目录} --asset {资产目录名}` | 一屏总览：规则按执行序、规则之间怎么读写、跨资产事实、参数、注释日期、规模 |
| `peek rule --out … --asset … --rule {规则号} [--part ctes\|main] [--lines {起始-结束}]` | 一条规则：源表与关联、过滤分组、原文。超长的只给一段并提示怎么续看 |
| `peek fields --out … --asset … [--rule {规则号}] [--find {关键词}]` | 目标字段：类型、加工方式、中文名、制品里写的加工逻辑 |
| `peek comments --out … --asset …` | 变更注释 |
| `check --out … --asset …` | 校验一张卡；阅读员交卷前自己跑，调度器在进程退出后再跑一次 |
| `card --out … --asset …` | 把一张卡渲染成可读文本 |

给了 `--out` 就不必给 `--root`（从出卡记录里取）。单查可以不给 `--out`，只是没有跨资产事实。

## 5. 产物与出网纪律

| 文件 | 去向 | 内容 |
|---|---|---|
| `digest.md` | **可出网** | 试点总表：每卡一行，资产用代号 |
| `summary.md` | 可出网（人眼过一遍） | AI 小结，已查无英文标识符；中文业务词脚本查不出 |
| `_internal/masked_cards.md` | 可出网（人眼过一遍） | 遮名卡片：资产用代号，英文标识符换成 名1、名2… |
| `cards/<资产>.json`、`review.md`、`progress.*`、`_internal/` | **仅内网** | 含资产名、表名、任务书、日志 |

- 出网前脚本查英文标识符，查到就在文件首行标"不可出网"并以退出码 1 结束。中文业务词只能靠人：拍照前扫一眼。
- 遮名对照表在 `_internal/digest_map.json`，仅内网。

## 6. 消费的键（逆向侧变更需知会）

知识草案不是正式契约产物。本工具读：`meta.target_table/table_comment/load_strategy/patterns`、`topology.steps[]`（规则类型、执行序、目标表、删除模式与条件、规则名、引用表、场景、交换分区）、`topology.schedule_plan/data_dependencies/self_references/scenarios`、`data_flow.steps[]`（写入方式、关联、过滤、分组、公用表表达式、原文）、`field_mappings.fields[]`、`business_logic.step_descriptions[]`、`source.target_fields_raw/group_variables_raw/raw_sql`、`quality.issues`。缺键不中断。

## 7. 路线

试点：随机 30 个资产（含几个多规则的）出卡，同批读两遍比对，看卡调读法，定场景词与理由词的码表。全量按码表读。码表定后再做全量的归纳。`census` 是脚本统计版概况（不靠 AI），保留作对照：`python {dws-distill 的 scripts 目录}/distill.py census --root {逆向产出根目录}`。
