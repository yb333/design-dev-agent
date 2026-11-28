---
name: dws-distill
description: >-
  存量设计蒸馏（维护者离线工具）：读一批逆向知识草案，统计现网的设计形态，出一份可出网的概况卡片。
  不解析 SQL、不连库、纯标准库；出网产物只有代号和数字。方法与约束见 docs/distill-design.md。
---

# 存量设计蒸馏 Skill

> 读逆向引擎的知识草案，回答"现网的设计普遍长什么样"。结论是"现网怎么做"，不是"怎样做才对"。

## 1. 前置：先跑完逆向解析

本工具不解析制品。输入是逆向 skill 的产出：每个资产一个文件夹，里面有 `knowledge_draft.json`（`run.py analyzer` / `run.py batch` 的产物；`facts` 入口出的 ts 草稿不是输入）。没跑过逆向就先让用户跑逆向，不要自己造草案。

## 2. 跑

```bash
python {dws-distill 的 scripts 目录}/distill.py census --root {逆向产出根目录} --out {输出目录}
```

- `--out` 可省，缺省是根目录同级的 `<根目录名>_distill`。
- 只给一个目录也算 census：`distill.py {逆向产出根目录}`。
- 人手工入口是 `/distill`，参数原样透传给本脚本。

看某条规则的原文和归类（含表名，仅内网，勿拍照）：

```bash
python {dws-distill 的 scripts 目录}/distill.py show --root {逆向产出根目录} --asset {资产目录名} --rule {规则号}
```

退出码：0 完成；2 参数或目录错误、零可用草稿（没跑逆向、或指到了制品包目录，都会在这一步提示）；1 卡片泄漏扫描未过。

## 3. 产物与出网纪律

| 文件 | 去向 | 内容 |
|---|---|---|
| `card.md` | **可出网**（拍照对象） | 样本 / 假设对表 / 规律分级，约两页 |
| `profile.json` | 可出网 | 假设对表、规律分级，外加分布与骨架等明细（不进卡片，供内网下钻） |
| `_internal/` | **仅内网** | 资产名、表名、逐规则与逐资产特征、残差清单、运行日志 |

- 只有平台的取数类规则算加工规则。删数规则、分区交换等动作规则在"样本"一节单列，不计入规则数，不参与归类。

- 出网物只含静态模板词汇、数字、代号。渲染后机器扫描：出现白名单以外的英文词，或模板字面量以外的中文串，即判不可出网（卡片首行标注，明细在 `_internal/run_log.txt`）。拍照前仍要人工扫一眼。
- 规律分档只说明现网做法是否一致，不判对错；分歧区（D 档）留给人判。

## 4. 消费的键（逆向侧变更需知会）

知识草案不是正式契约产物。本工具读：`meta.load_strategy.strategy`、`quality.complexity_metrics`、`quality.issues`、`field_mappings.fields[].rule_code`、`topology.steps[]`（目标表、删除模式、引用表）、`topology.data_dependencies`、`topology.self_references`、`topology.scenarios`、`data_flow.steps[]`（写入方式、关联、合并分支、公用表表达式、分组、过滤、原文、结构树）。缺键不中断，计入卡片的"缺键位置"。

## 5. 迭代词典

首跑残差占比偏高是正常的。按 `_internal/residue.md` 的清单用 `show` 看原文，往 `distill_features.py` 的种子词典加词条和判定，重跑。每条词条都必须是能跑的判定，未归类的明着留作未归类。
