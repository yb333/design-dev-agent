"""存量设计蒸馏·统计与出网层。

分布、假设对表、规律分级、分半检验、卡片渲染、标识符泄漏扫描。
卡片与 profile.json 只由静态模板词汇、数字、代号构成——按构造不含名称，渲染后再机器复核。
"""
from __future__ import annotations

import ast
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import distill_features as F

MIN_SAMPLE = 20                      # 规律分级的最小样本数（分半后每半减半）
GRADE_A, GRADE_B, GRADE_C = 0.95, 0.80, 0.55
TOP_SKELETONS = 12                   # 骨架变体在全样本里的展示条数
TOP_SKELETONS_BY_STRATEGY = 5        # 各时间性下的展示条数
TOP_MIX = 6                          # 混合组合的展示条数
TOP_CROSS = 12                       # 层×时间性的展示条数
REF_FROM_ITEMS = 8                   # 每步骤表引用数的参考线（只统计超过占比，不当结论）

GRADE_INSUFFICIENT = "样本不足"
STABLE, UNSTABLE, NA = "稳定", "不稳", "—"

# 缺键路径 → 人读名（卡片与 profile 里只出现这里列出的中文）
MISSING_LABEL = {
    "meta.load_strategy": "写入策略段",
    "meta.patterns": "模式标签段",
    "quality.issues": "质量问题段",
    "quality.complexity_metrics": "复杂度指标段",
    "field_mappings.fields": "字段映射明细",
    "topology.steps[].exec_sequence": "步骤执行序",
    "topology.steps[].all_tables_from_sql": "步骤引用表清单",
    "topology.data_dependencies": "步骤依赖段",
    "topology.self_references": "自引用段",
    "topology.scenarios": "场景段",
    "data_flow.steps[].joins": "步骤关联清单",
    "data_flow.steps[].union_branches": "合并分支清单",
    "data_flow.steps[].ctes": "公用表表达式清单",
    "data_flow.steps[].cte_joins": "公用表表达式引用",
    "data_flow.steps[].group_by": "分组清单",
    "data_flow.steps[].data_blocks": "结构树",
}
MISSING_OTHER = "其他缺键"

TAG_MIXED, TAG_PURE = "混合", "单标签"
HZ_NONE = "无"
PROT_NONE = "未见保护"


# ── 基础统计 ───────────────────────────────────────────────────────────────────

def _pct(num: int, den: int) -> int | None:
    return round(100.0 * num / den) if den else None


def _pt(p: Any) -> str:
    """百分比整数加百分号；无样本或已是占位符给「—」。"""
    return f"{p}%" if isinstance(p, int) else NA


def pct_text(p: Any) -> str:
    """百分比整数加百分号；无样本给「—」。"""
    return _pt(p)


_Q_KEYS = ("样本数", "最小", "25分位", "中位数", "75分位", "90分位", "最大")


def _dist(values: Any) -> dict:
    xs = sorted(v for v in values if v is not None)
    if not xs:
        return {"样本数": 0}

    def q(p: int) -> int:
        return xs[round(p / 100 * (len(xs) - 1))]

    return {"样本数": len(xs), "最小": xs[0], "25分位": q(25), "中位数": q(50),
            "75分位": q(75), "90分位": q(90), "最大": xs[-1]}


def _share(counter: Counter) -> dict:
    total = sum(counter.values())
    return {k: _pct(v, total) for k, v in counter.most_common()}


def _share_rows(d: dict) -> list:
    return [[k, _pt(v)] for k, v in d.items()]


def _no_none(obj: Any) -> Any:
    """出网物里不留空值：空值一律写成占位符，避免序列化出英文。"""
    if obj is None:
        return NA
    if isinstance(obj, dict):
        return {k: _no_none(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_no_none(v) for v in obj]
    return obj


def _is_grain(st: dict) -> bool:
    return st["has_group_by"] or st["cte_has_agg"]


def _is_multi_source(a: dict) -> bool:
    return a["has_union_step"] or a["n_align_steps"] > 0 or a["n_multi_write_tables"] > 0


def _bad_bucket(reason: str) -> str:
    """坏草稿原因归桶：取冒号前的类别词。"""
    return reason.split("：", 1)[0] or "未知原因"


def _version_label(v: str) -> str:
    return v if re.fullmatch(r"[0-9][0-9.]*", v) else "非数字版本"


# ── 假设对表 ───────────────────────────────────────────────────────────────────

KIND_PCT, KIND_NUM = "占比", "数值"


def hypotheses(assets: list[dict], real: list[dict]) -> list[dict]:
    def pct(name: str, num: int, den: int) -> dict:
        return {"指标": name, "类型": KIND_PCT, "值": _pct(num, den)}

    grain = [st for st in real if _is_grain(st)]
    ranged = [st for st in real if F.PARAM_TIME in st["param_classes"]]
    multi = [a for a in assets if _is_multi_source(a)]
    finals = [st for a in assets if a["n_rules"] >= 2 for st in a["steps"] if F.ROLE_FINAL in st["role_tags"]]
    inter = [st for st in real if st["consumers"]]
    mw = [a for a in assets if a["n_multi_write_tables"] > 0]
    fi = _dist(st["n_from_items"] for st in real)
    return [
        {"编号": 1, "命题": "粒度变化处断开", "样本数": len(grain), "指标": [
            pct("有粒度变化的步骤里，聚合落在步骤级的占比",
                sum(1 for st in grain if st["has_group_by"]), len(grain)),
            pct("只以公用表表达式内联的占比", sum(1 for st in grain if not st["has_group_by"]), len(grain))]},
        {"编号": 2, "命题": "取范围与加工分离", "样本数": len(ranged), "指标": [
            pct("带时间类参数的步骤里，不伴聚合且关联不超过一个的占比",
                sum(1 for st in ranged if not _is_grain(st) and st["n_joins"] <= 1), len(ranged))]},
        {"编号": 3, "命题": "多来源的形态", "样本数": len(multi), "指标": [
            pct("各来源独立规则共写同一目标", sum(1 for a in multi if a["n_multi_write_tables"]), len(multi)),
            pct("分来源落表再合并", sum(1 for a in multi if a["n_align_steps"]), len(multi)),
            pct("单规则内合并", sum(1 for a in multi if a["has_union_step"]), len(multi)),
            pct("只有单规则内合并",
                sum(1 for a in multi if a["has_union_step"] and not a["n_align_steps"]
                    and not a["n_multi_write_tables"]), len(multi))]},
        {"编号": 4, "命题": "终步只做装配", "样本数": len(finals), "指标": [
            pct("多步资产的终步里，不含聚合的占比",
                sum(1 for st in finals if F.TAG_AGG not in st["transform_tags"]), len(finals)),
            pct("单标签的占比", sum(1 for st in finals if st["purity"] == 1), len(finals))]},
        {"编号": 5, "命题": "规则内关联数", "样本数": fi["样本数"], "指标": [
            {"指标": "每步骤表引用数中位数", "类型": KIND_NUM, "值": fi.get("中位数")},
            {"指标": "九成分位", "类型": KIND_NUM, "值": fi.get("90分位")},
            pct("超过参考线的步骤占比",
                sum(1 for st in real if st["n_from_items"] > REF_FROM_ITEMS), len(real))]},
        {"编号": 6, "命题": "透传规则不该有", "样本数": len(real), "指标": [
            pct("只带透传标签的步骤占比",
                sum(1 for st in real if st["transform_tags"] == [F.TAG_PASS]), len(real))]},
        {"编号": 7, "命题": "单消费者中间步是例外", "样本数": len(inter), "指标": [
            pct("中间步里只有一个消费者的占比", sum(1 for st in inter if len(st["consumers"]) == 1), len(inter))]},
        {"编号": 8, "命题": "写入与幂等", "样本数": len(mw), "指标": [
            pct("多规则共写的资产里，未见保护的占比", sum(1 for a in mw if not a["protections"]), len(mw))]},
    ]


# ── 规律分级与分半检验 ─────────────────────────────────────────────────────────

def _grade(support: float, n: int, min_n: int = MIN_SAMPLE) -> str:
    if n < min_n:
        return GRADE_INSUFFICIENT
    if support >= GRADE_A:
        return "A"
    if support >= GRADE_B:
        return "B"
    if support >= GRADE_C:
        return "C"
    return "D"


def _eval(items: list[tuple[str, Any]], pred: Callable[[Any], bool]) -> dict:
    """一致率分档 + 分半检验（按关键字的哈希确定性分两半，两半同档才记稳定）。"""
    n = len(items)
    k = sum(1 for _, x in items if pred(x))
    support = k / n if n else 0.0
    grade = _grade(support, n)
    half = NA
    if n >= MIN_SAMPLE:
        ordered = sorted(items, key=lambda it: hashlib.sha1(it[0].encode("utf-8")).hexdigest())
        halves = [ordered[: n // 2], ordered[n // 2:]]
        gs = [_grade(sum(1 for _, x in h if pred(x)) / len(h), len(h), max(MIN_SAMPLE // 2, 1)) for h in halves]
        half = STABLE if gs[0] == gs[1] == grade else UNSTABLE
    return {"样本数": n, "一致率": _pct(k, n), "档": grade, "分半": half}


def regularities(assets: list[dict]) -> list[dict]:
    def ast_items(rows: list[dict]) -> list:
        return [(a["asset"], a) for a in rows]

    final_steps = [(a["asset"], st) for a in assets if a["n_rules"] >= 2
                   for st in a["steps"] if F.ROLE_FINAL in st["role_tags"]]
    real = [(a["asset"], st) for a in assets for st in a["steps"] if not st["is_view_step"]]
    multi = [a for a in assets if _is_multi_source(a)]
    mw = [a for a in assets if a["n_multi_write_tables"] > 0]
    specs = [
        ("增量资产至少两个规则", "资产", ast_items([a for a in assets if a["strategy"] == F.STRATEGY_LABEL["incremental"]]),
         lambda a: a["n_rules"] >= 2),
        ("含粒度变化的资产把聚合放在独立步骤", "资产",
         ast_items([a for a in assets if any(_is_grain(st) for st in a["steps"])]),
         lambda a: any(st["has_group_by"] for st in a["steps"])),
        ("多来源资产采用各来源独立步骤", "资产", ast_items(multi),
         lambda a: a["n_align_steps"] > 0 or a["n_multi_write_tables"] > 0),
        ("多步资产的终步不含聚合", "步骤", final_steps, lambda st: F.TAG_AGG not in st["transform_tags"]),
        ("多规则共写的资产有重跑保护", "资产", ast_items(mw), lambda a: bool(a["protections"])),
        ("每步骤表引用数不超过参考线", "步骤", real, lambda st: st["n_from_items"] <= REF_FROM_ITEMS),
        ("中间步只有一个消费者", "步骤", [(k, st) for k, st in real if st["consumers"]],
         lambda st: len(st["consumers"]) == 1),
        ("带时间类参数的步骤不伴聚合", "步骤", [(k, st) for k, st in real if F.PARAM_TIME in st["param_classes"]],
         lambda st: not _is_grain(st)),
    ]
    return [{"编号": i, "命题": name, "样本单位": unit, **_eval(items, pred)}
            for i, (name, unit, items, pred) in enumerate(specs, 1)]


# ── 汇总 ───────────────────────────────────────────────────────────────────────

def build_profile(assets: list[dict], bad: list[dict], miss: F.Miss, versions: Counter) -> dict:
    steps = [st for a in assets for st in a["steps"]]
    real = [st for st in steps if not st["is_view_step"]]
    n_a, n_s = len(assets), len(real)
    missing = Counter({MISSING_LABEL.get(k, MISSING_OTHER): 0 for k in miss.counts})
    for k, v in miss.counts.items():
        missing[MISSING_LABEL.get(k, MISSING_OTHER)] += v

    layer_c = Counter(a["layer"] for a in assets)
    strat_c = Counter(a["strategy"] for a in assets)
    cross = Counter((a["layer"], a["strategy"]) for a in assets)
    rule_buckets = Counter()
    for a in assets:
        n = a["n_rules"]
        rule_buckets["1" if n == 1 else "2" if n == 2 else "3" if n == 3 else "4到5" if n <= 5 else "6及以上"] += 1
    sk = Counter(a["skeleton"] for a in assets)
    by_strategy = {
        s: [{"骨架": k, "资产数": n, "占比": _pct(n, strat_c[s])} for k, n in
            Counter(a["skeleton"] for a in assets if a["strategy"] == s).most_common(TOP_SKELETONS_BY_STRATEGY)]
        for s in sorted(strat_c)}
    purity = Counter(TAG_MIXED if st["purity"] >= 2 else TAG_PURE for st in real if not st["unclassified"])
    mix = Counter("+".join(st["transform_tags"]) for st in real if st["purity"] >= 2)
    hz = Counter()
    for a in assets:
        hit = False
        if a["n_multi_write_tables"]:
            hz["多规则共写"] += 1
            hit = True
        if a["partitioned"]:
            hz["分区各写"] += 1
            hit = True
        if a["bucketed"]:
            hz["分桶传参"] += 1
            hit = True
        if not hit:
            hz[HZ_NONE] += 1
    mw = [a for a in assets if a["n_multi_write_tables"] > 0]
    prot = Counter(p for a in mw for p in a["protections"])
    prot[PROT_NONE] = sum(1 for a in mw if not a["protections"])
    dim_steps = [st for st in real if st["n_dim_joins"] > 0]
    dim_final = sum(1 for st in dim_steps if F.ROLE_FINAL in st["role_tags"])

    return _no_none({
        "样本与覆盖": {
            "资产数": n_a, "坏草稿数": len(bad), "规则数": n_s, "视图步骤数": len(steps) - n_s,
            "解析失败的步骤数": sum(1 for st in real if st["parse_error"]),
            "无法归类的步骤占比": _pct(sum(1 for st in real if st["unclassified"]), n_s),
            "带注释日期的资产占比": _pct(sum(1 for a in assets if a["comment_month_min"]), n_a),
            "缺键": dict(missing.most_common()),
            "坏草稿原因": dict(Counter(_bad_bucket(b["reason"]) for b in bad).most_common()),
            "草稿版本": dict(Counter(_version_label(v) for v in versions.elements()).most_common()),
        },
        "层与时间性": {
            "层": _share(layer_c), "时间性": _share(strat_c),
            "层乘时间性": [{"层": l, "时间性": s, "资产数": n, "占比": _pct(n, n_a)}
                      for (l, s), n in cross.most_common(TOP_CROSS)],
        },
        "规则数分布": {
            "每资产规则数": _dist(a["n_rules"] for a in assets), "分桶": _share(rule_buckets),
        },
        "骨架变体": {
            "变体数": len(sk),
            "前若干名": [{"骨架": k, "资产数": n, "占比": _pct(n, n_a)} for k, n in sk.most_common(TOP_SKELETONS)],
            "按时间性": by_strategy,
        },
        "步骤标签": {
            "变换标签": _share(Counter(t for st in real for t in st["transform_tags"])),
            "纯度": _share(purity),
            "角色": _share(Counter(r for st in steps for r in st["role_tags"])),
            "混合组合": [{"组合": k, "步骤数": n, "占比": _pct(n, n_s)} for k, n in mix.most_common(TOP_MIX)],
            "含维表关联的步骤占比": _pct(len(dim_steps), n_s),
            "含维表关联的步骤里落在终步的占比": _pct(dim_final, len(dim_steps)),
        },
        "横向切法": {k: _pct(v, n_a) for k, v in hz.most_common()},
        "写入形态": {
            "步骤写入方式": _share(Counter(st["write_family"] for st in real)),
            "多规则共写的资产数": len(mw),
            "共写的重跑保护": {k: _pct(v, len(mw)) for k, v in prot.most_common()},
        },
        "关键分位": {
            "每步骤关联数": _dist(st["n_joins"] for st in real),
            "每步骤表引用数": _dist(st["n_from_items"] for st in real),
            "每步骤公用表表达式数": _dist(st["n_ctes"] for st in real),
            "每步骤输出列数": _dist(st["n_output_cols"] for st in real if st["n_output_cols"]),
            "每资产来源表数": _dist(a["n_source_tables"] for a in assets),
            "每资产最多关联数": _dist(max((st["n_joins"] for st in a["steps"]), default=0) for a in assets),
        },
        "假设对表": hypotheses(assets, real),
        "规律分级": regularities(assets),
        "残差": {
            "时间性未知的资产占比": _pct(sum(1 for a in assets if a["strategy"] == F.STRATEGY_UNKNOWN), n_a),
            "写入方式未映射的步骤占比": _pct(sum(1 for st in real if st["write_family"] == F.WRITE_UNMAPPED), n_s),
            "无注释日期的资产占比": _pct(sum(1 for a in assets if not a["comment_month_min"]), n_a),
        },
    })


# ── 卡片渲染 ───────────────────────────────────────────────────────────────────

def _cell(v: Any) -> str:
    if v is None:
        return NA
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, float):
        return str(int(round(v)))
    return str(v)


def _tbl(headers: list, rows: list) -> list[str]:
    lines = ["| " + " | ".join(str(h) for h in headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(_cell(c) for c in r) + " |" for r in rows]
    return lines + [""]


def _q_rows(name: str, q: dict) -> list:
    if not q["样本数"]:
        return [[name, 0, NA, NA, NA, NA, NA, NA]]
    return [[name] + [q[k] for k in _Q_KEYS]]


_Q_HEAD = ["指标", "样本数", "最小", "25分位", "中位数", "75分位", "90分位", "最大"]


def render_card(p: dict) -> str:
    s = p["样本与覆盖"]
    L = ["# 存量设计概况卡片", "",
         "百分比四舍五入到整数；「—」表示无样本。各表标签的含义见文末代号说明。", ""]
    L += ["## 一、样本与覆盖", ""]
    L += _tbl(["项", "值"], [
        ["资产数", s["资产数"]], ["坏草稿数", s["坏草稿数"]], ["规则数", s["规则数"]],
        ["视图步骤数", s["视图步骤数"]], ["解析失败的步骤数", s["解析失败的步骤数"]],
        ["无法归类的步骤", _pt(s["无法归类的步骤占比"])], ["带注释日期的资产", _pt(s["带注释日期的资产占比"])]])
    if s["缺键"]:
        L += _tbl(["缺键位置", "次数"], [list(kv) for kv in s["缺键"].items()])
    if s["坏草稿原因"]:
        L += _tbl(["坏草稿原因", "份数"], [list(kv) for kv in s["坏草稿原因"].items()])

    t = p["层与时间性"]
    L += ["## 二、层与时间性", ""]
    L += _tbl(["层", "资产占比"], _share_rows(t["层"]))
    L += _tbl(["时间性", "资产占比"], _share_rows(t["时间性"]))
    L += _tbl(["层", "时间性", "资产数", "占比"], [[r["层"], r["时间性"], r["资产数"], _pt(r["占比"])] for r in t["层乘时间性"]])

    r = p["规则数分布"]
    L += ["## 三、每资产的规则数", ""]
    L += _tbl(_Q_HEAD, _q_rows("每资产规则数", r["每资产规则数"]))
    L += _tbl(["规则数", "资产占比"], _share_rows(r["分桶"]))

    k = p["骨架变体"]
    L += ["## 四、纵向骨架变体", "", f"去重后的变体数：{k['变体数']}", ""]
    L += _tbl(["骨架", "资产数", "占比"], [[r_["骨架"], r_["资产数"], _pt(r_["占比"])] for r_ in k["前若干名"]])
    L += _tbl(["时间性", "骨架", "资产数", "占比"],
              [[sname, r_["骨架"], r_["资产数"], _pt(r_["占比"])] for sname, rows in k["按时间性"].items() for r_ in rows])

    g = p["步骤标签"]
    L += ["## 五、步骤的变换标签与纯度", ""]
    L += _tbl(["变换标签", "步骤占比"], _share_rows(g["变换标签"]))
    L += _tbl(["纯度", "步骤占比"], _share_rows(g["纯度"]))
    L += _tbl(["混合组合", "步骤数", "占比"], [[r_["组合"], r_["步骤数"], _pt(r_["占比"])] for r_ in g["混合组合"]])
    L += _tbl(["角色", "步骤占比"], _share_rows(g["角色"]))
    L += _tbl(["维表关联", "占比"], [["含维表关联的步骤", _pt(g["含维表关联的步骤占比"])],
                                 ["其中落在终步的", _pt(g["含维表关联的步骤里落在终步的占比"])]])

    L += ["## 六、横向切法与写入", ""]
    L += _tbl(["横向切法", "资产占比"], _share_rows(p["横向切法"]))
    w = p["写入形态"]
    L += _tbl(["步骤写入方式", "步骤占比"], _share_rows(w["步骤写入方式"]))
    L += [f"多规则共写的资产数：{w['多规则共写的资产数']}", ""]
    L += _tbl(["共写的重跑保护", "资产占比"], _share_rows(w["共写的重跑保护"]))

    L += ["## 七、关键分位数", ""]
    L += _tbl(_Q_HEAD, [row for name, q in p["关键分位"].items() for row in _q_rows(name, q)])

    L += ["## 八、假设对表", ""]
    rows = []
    for h in p["假设对表"]:
        for i, m in enumerate(h["指标"]):
            val = _pt(m["值"]) if m["类型"] == KIND_PCT else _cell(m["值"])
            rows.append([h["编号"] if i == 0 else "", h["命题"] if i == 0 else "", m["指标"], val, h["样本数"]])
    L += _tbl(["编号", "命题", "指标", "值", "样本数"], rows)

    L += ["## 九、规律分级", "",
          f"一致率：九成五以上为 A 档，八成以上为 B 档，五成五以上为 C 档，其余为 D 档；"
          f"样本少于 {MIN_SAMPLE} 不分档。分半=按资产名哈希分两半各算一遍，两半同档记稳定。", ""]
    L += _tbl(["编号", "命题", "样本单位", "样本数", "一致率", "档", "分半"],
              [[r_["编号"], r_["命题"], r_["样本单位"], r_["样本数"], _pt(r_["一致率"]), r_["档"], r_["分半"]]
               for r_ in p["规律分级"]])
    divergent = [r_["命题"] for r_ in p["规律分级"] if r_["档"] == "D"]
    L += ["分歧区（D 档，现网没有共同做法）：" + ("、".join(divergent) if divergent else "无"), ""]

    z = p["残差"]
    L += ["## 十、残差", ""]
    L += _tbl(["项", "占比"], [["时间性未知的资产", _pt(z["时间性未知的资产占比"])],
                            ["写入方式未映射的步骤", _pt(z["写入方式未映射的步骤占比"])],
                            ["无注释日期的资产", _pt(z["无注释日期的资产占比"])]])

    L += ["## 代号说明", "",
          "- 变换标签：透传=只读单表无关联无聚合；范围取数=带时间类参数的过滤；补全=同粒度关联；"
          "聚合=步骤级分组或仅公用表表达式内聚合；去重=取一或去重；合并=分支数两个及以上的集合操作。",
          "- 纯度：一个步骤有几个变换标签；两个及以上记混合。",
          "- 角色：来源对齐=唯一消费者是汇入步骤；装配=读两个及以上兄弟步骤的产出；中间步=有消费者；终步=无消费者。",
          "- 骨架：按执行序排的变换标签，连续同名折叠；透=透传，范=范围取数，补=补全，聚=聚合，去=去重，并=合并，混=混合，问号=无法归类。",
          "- 时间性取自逆向识别的写入策略：全量、增量、分区全量。", ""]
    return "\n".join(L)


# ── 泄漏扫描（出网纪律的机器兜底）──────────────────────────────────────────────

_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
_ASCII_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]+")
_STATIC_CJK: set | None = None


def static_cjk() -> set:
    """本工具两个模块里非文档字符串的字面量中的全部中文串=卡片允许出现的中文。"""
    global _STATIC_CJK
    if _STATIC_CJK is None:
        runs = set()
        for mod in (F, sys.modules[__name__]):
            tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
            docs = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                        and node.body and isinstance(node.body[0], ast.Expr) \
                        and isinstance(node.body[0].value, ast.Constant):
                    docs.add(id(node.body[0].value))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                    runs.update(_CJK_RE.findall(node.value))
        _STATIC_CJK = runs
    return _STATIC_CJK


def leak_scan(text: str) -> list[str]:
    """卡片/profile 里出现白名单以外的英文词、或模板字面量以外的中文串，即判泄漏。"""
    problems = []
    allowed = set(F.LAYER_WHITELIST)
    problems += [f"英文词 {w}" for w in sorted(set(_ASCII_WORD_RE.findall(text))) if w.lower() not in allowed]
    problems += [f"中文串 {r}" for r in sorted(set(_CJK_RE.findall(text)) - static_cjk())]
    return problems
