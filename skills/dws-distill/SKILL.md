---
name: dws-distill
description: >-
  存量设计蒸馏（维护者离线工具）：读一批逆向知识草案，统计现网的设计形态，出一份可出网的概况卡片。
  不解析 SQL、不连库、纯标准库；出网产物只有代号和数字。方法与约束见 docs/distill-design.md。
---

# 存量设计蒸馏 Skill

> 读逆向引擎的知识草案，回答"现网的设计普遍长什么样"。结论是"现网怎么做"，不是"怎样做才对"。

## 1. 输入

`--root` 指向逆向产出根目录，每个资产的**直接子目录**里有 `knowledge_draft.json`（`run.py analyzer` / `run.py batch` 的产物；`facts` 入口出的 ts 草稿不是输入）。跳过 `.`、`_` 开头的目录和 `batch_logs`。

## 2. 跑

```bash
python {dws-distill 的 scripts 目录}/distill.py census --root {逆向产出根目录} --out {输出目录}
```

看某条规则的原文和归类（含表名，仅内网，勿拍照）：

```bash
python {dws-distill 的 scripts 目录}/distill.py show --root {逆向产出根目录} --asset {资产目录名} --rule {规则号}
```

退出码：0 完成；2 参数或目录错误、零可用草稿；1 卡片泄漏扫描未过。

## 3. 产物与出网纪律

| 文件 | 去向 | 内容 |
|---|---|---|
| `card.md` | **可出网**（拍照对象） | 样本与覆盖 / 层与时间性 / 规则数 / 骨架变体 / 步骤标签 / 横向切法与写入 / 关键分位 / 假设对表 / 规律分级 / 残差 |
| `profile.json` | 可出网 | 同内容的机器可读版 |
| `_internal/` | **仅内网** | 资产名、表名、逐规则与逐资产特征、残差清单、运行日志 |

- 出网物只含静态模板词汇、数字、代号。渲染后机器扫描：出现白名单以外的英文词，或模板字面量以外的中文串，即判不可出网（卡片首行标注，明细在 `_internal/run_log.txt`）。拍照前仍要人工扫一眼。
- 规律分档只说明现网做法是否一致，不判对错；分歧区（D 档）留给人判。

## 4. 消费的键（逆向侧变更需知会）

知识草案不是正式契约产物。本工具读：`meta.load_strategy.strategy`、`quality.complexity_metrics`、`quality.issues`、`field_mappings.fields[].rule_code`、`topology.steps[]`（目标表、删除模式、引用表）、`topology.data_dependencies`、`topology.self_references`、`topology.scenarios`、`data_flow.steps[]`（写入方式、关联、合并分支、公用表表达式、分组、过滤、原文、结构树）。缺键不中断，计入卡片的"缺键位置"。

## 5. 迭代词典

首跑残差占比偏高是正常的。按 `_internal/residue.md` 的清单用 `show` 看原文，往 `distill_features.py` 的种子词典加词条和判定，重跑。每条词条都必须是能跑的判定，未归类的明着留作未归类。
