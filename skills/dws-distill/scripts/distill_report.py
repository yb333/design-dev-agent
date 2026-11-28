"""存量设计蒸馏·统计与出网层。

按问题组织：假设对表（每个问题给数）、规律分级（一致率分档+分半检验）。
卡片只渲染样本、假设对表、规律分级三节；分布与骨架等明细留在 profile.json。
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
REF_FROM_ITEMS = 8                   # 每条加工规则表引用数的参考线
HIGH_FROM_ITEMS = (13, 20)           # 参考线之外再报两档，看长尾有多长
TOP_SKELETONS = 12                   # 骨架变体在 profile 里的条数
TOP_SKELETONS_BY_STRATEGY = 5        # 各时间性下的条数
TOP_MIX = 6                          # 混合组合的条数
TOP_COMBOS = 4                       # 共写组写入方式组合的条数
TOP_CROSS = 12                       # 层×时间性的条数

GRADE_INSUFFICIENT = "样本不足"
STABLE, UNSTABLE, NA = "稳定", "不稳", "—"
GRADE_D = "D"
UNIT_ASSET, UNIT_RULE = "资产", "加工规则"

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
KIND_PCT, KIND_NUM = "占比", "数值"


# ── 基础统计 ───────────────────────────────────────────────────────────────────

def _pct(num: int, den: int) -> int | None:
    return round(100.0 * num / den) if den else None


def _pt(p: Any) -> str:
    """百分比整数加百分号；无样本或已是占位符给「—」。"""
    return f"{p}%" if isinstance(p, int) else NA


def pct_text(p: Any) -> str:
    """百分比整数加百分号；无样本给「—」。"""
    return _pt(p)


_Q_KEYS = ("样本数", "最小", "25分位", "中位数", "75分位", "90分位", "99分位", "最大")


def _dist(values: Any) -> dict:
    xs = sorted(v for v in values if v is not None)
    if not xs:
        return {"样本数": 0}

    def q(p: int) -> int:
        return xs[round(p / 100 * (len(xs) - 1))]

    return {"样本数": len(xs), "最小": xs[0], "25分位": q(25), "中位数": q(50), "75分位": q(75),
            "90分位": q(90), "99分位": q(99), "最大": xs[-1]}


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
    return F._is_grain(st)


def _is_multi_source(a: dict) -> bool:
    return a["has_union_step"] or a["n_align_steps"] > 0 or a["source_disjoint_write"]


def _real_steps(assets: list[dict]) -> list[dict]:
    """全部加工规则（非加工步骤的标签为空）。"""
    return [st for a in assets for st in a["steps"] if st["transform_tags"]]


def _rule_buckets(assets: list[dict]) -> Counter:
    buckets: Counter = Counter()
    for a in assets:
        n = a["n_rules"]
        buckets["1 条" if n == 1 else "2 条" if n == 2 else "3 条" if n == 3
                else "4 到 5 条" if n <= 5 else "6 条及以上"] += 1
    return buckets


def _bad_bucket(reason: str) -> str:
    """坏草稿原因归桶：取冒号前的类别词。"""
    return reason.split("：", 1)[0] or "未知原因"


def _version_label(v: str) -> str:
    return v if re.fullmatch(r"[0-9][0-9.]*", v) else "非数字版本"


# ── 假设对表 ───────────────────────────────────────────────────────────────────

def _only_rule(a: dict) -> dict:
    return next(st for st in a["steps"] if st["transform_tags"])


def hypotheses(assets: list[dict], real: list[dict]) -> list[dict]:
    def pct(name: str, num: int, den: int) -> dict:
        return {"指标": name, "类型": KIND_PCT, "值": _pct(num, den)}

    def num(name: str, v: Any) -> dict:
        return {"指标": name, "类型": KIND_NUM, "值": v}

    grain = [st for st in real if _is_grain(st)]
    ranged = [st for st in real if st["range_param_in_where"]]
    inc = [a for a in assets if a["strategy"] == "增量"]
    inc_one = [a for a in inc if a["n_rules"] == 1]
    inc_two = [a for a in inc if a["n_rules"] == 2]
    inc_one_rules = [_only_rule(a) for a in inc_one]
    mw = [a for a in assets if a["n_multi_write_tables"] > 0]
    multi = [a for a in assets if _is_multi_source(a)]
    finals = [st for a in assets if a["n_rules"] >= 2 for st in a["steps"] if F.ROLE_FINAL in st["role_tags"]]
    inter = [st for st in real if st["consumers"]]
    single = [st for st in real if st["transform_tags"] == [F.TAG_PASS]]
    fi = _dist(st["n_from_items"] for st in real)
    combos = Counter(g["combo"] for a in mw for g in a["multi_write"])
    relation = Counter(g["source_relation"] for a in mw for g in a["multi_write"])
    n_groups = sum(combos.values())
    prot = Counter(p for a in mw for p in a["protections"])

    return [
        {"编号": 1, "命题": "粒度变化处断开", "样本数": len(grain), "指标": [
            pct("有粒度变化的加工规则里，聚合在规则主体的占比",
                sum(1 for st in grain if st["has_group_by"]), len(grain)),
            pct("只在公用表表达式里的占比",
                sum(1 for st in grain if not st["has_group_by"] and st["cte_has_agg"]), len(grain)),
            pct("只在子查询里的占比",
                sum(1 for st in grain if not st["has_group_by"] and not st["cte_has_agg"]), len(grain))]},
        {"编号": 2, "命题": "取范围与加工分离", "样本数": len(ranged), "指标": [
            pct("带范围参数的加工规则里，只取范围的占比",
                sum(1 for st in ranged if not _is_grain(st) and st["n_joins"] <= 1), len(ranged)),
            pct("带多表关联但不聚合的占比",
                sum(1 for st in ranged if not _is_grain(st) and st["n_joins"] >= 2), len(ranged)),
            pct("带聚合的占比", sum(1 for st in ranged if _is_grain(st)), len(ranged))]},
        {"编号": 3, "命题": "增量怎么写", "样本数": len(inc), "指标": [
            pct("增量资产里，只有一条加工规则的占比", len(inc_one), len(inc)),
            pct("有两条加工规则的占比", len(inc_two), len(inc)),
            pct("有三条及以上加工规则的占比", len(inc) - len(inc_one) - len(inc_two), len(inc)),
            pct("配有独立删数规则的占比", sum(1 for a in inc if a["n_delete_rules"]), len(inc))]},
        {"编号": 4, "命题": "只有一条规则的增量资产怎么写", "样本数": len(inc_one), "指标": [
            pct("写入方式是合并写的占比",
                sum(1 for st in inc_one_rules if st["write_family"] == "合并写"), len(inc_one)),
            pct("写入方式是追加的占比",
                sum(1 for st in inc_one_rules if st["write_family"] == "追加"), len(inc_one)),
            pct("写入方式是先删后写的占比",
                sum(1 for st in inc_one_rules if st["write_family"] == "先删后写"), len(inc_one)),
            pct("写入方式未映射的占比",
                sum(1 for st in inc_one_rules if st["write_family"] == F.WRITE_UNMAPPED), len(inc_one))]},
        {"编号": 5, "命题": "多条规则共写同一目标", "样本数": len(mw), "指标": [
            pct("这样的资产占全部资产的占比", len(mw), len(assets)),
            pct("共写组里，各规则来源互不相交的占比", relation[F.REL_DISJOINT], n_groups),
            pct("共写组里，各规则来源有重叠的占比", relation[F.REL_OVERLAP], n_groups),
            pct("共写组里，来源未能判定的占比", relation[F.REL_UNKNOWN], n_groups)]
            + [pct(f"写入方式组合：{c}", n, n_groups) for c, n in combos.most_common(TOP_COMBOS)]},
        {"编号": 6, "命题": "多来源的形态", "样本数": len(multi), "指标": [
            pct("多来源资产占全部资产的占比", len(multi), len(assets)),
            pct("各来源独立规则共写同一目标", sum(1 for a in multi if a["source_disjoint_write"]), len(multi)),
            pct("分来源落表再合并", sum(1 for a in multi if a["n_align_steps"]), len(multi)),
            pct("单规则内合并", sum(1 for a in multi if a["has_union_step"]), len(multi)),
            pct("只有单规则内合并",
                sum(1 for a in multi if a["has_union_step"] and not a["n_align_steps"]
                    and not a["source_disjoint_write"]), len(multi))]},
        {"编号": 7, "命题": "终步只做装配", "样本数": len(finals), "指标": [
            pct("多条规则资产的终步里，不含聚合的占比",
                sum(1 for st in finals if F.TAG_AGG not in st["transform_tags"]), len(finals)),
            pct("多条规则资产的终步里，单标签的占比", sum(1 for st in finals if st["purity"] == 1), len(finals))]},
        {"编号": 8, "命题": "规则内关联数", "样本数": fi["样本数"], "指标": [
            num("每条加工规则的表引用数中位数", fi.get("中位数")),
            num("九成分位", fi.get("90分位")),
            num("九九成分位", fi.get("99分位")),
            pct(f"超过参考线{REF_FROM_ITEMS}的占比",
                sum(1 for st in real if st["n_from_items"] > REF_FROM_ITEMS), len(real))]
            + [pct(f"超过{line}的占比", sum(1 for st in real if st["n_from_items"] > line), len(real))
               for line in HIGH_FROM_ITEMS]},
        {"编号": 9, "命题": "单表规则", "样本数": len(real), "指标": [
            pct("只读一张表、无关联无聚合的加工规则占比", len(single), len(real)),
            pct("这些规则里，带范围参数的占比",
                sum(1 for st in single if st["range_param_in_where"]), len(single)),
            pct("这些规则里，只带其他过滤条件的占比",
                sum(1 for st in single if not st["range_param_in_where"] and not st["where_empty"]), len(single)),
            pct("这些规则里，没有任何过滤条件的占比",
                sum(1 for st in single if st["where_empty"]), len(single))]},
        {"编号": 10, "命题": "中间步的消费者", "样本数": len(inter), "指标": [
            pct("中间步里只有一个消费者的占比", sum(1 for st in inter if len(st["consumers"]) == 1), len(inter))]},
        {"编号": 11, "命题": "共写的重跑保护", "样本数": len(mw), "指标": [
            pct("未见保护的占比", sum(1 for a in mw if not a["protections"]), len(mw))]
            + [pct(f"有这种保护的占比：{p}", prot[p], len(mw)) for p in F.PROTECTIONS]},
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
    return GRADE_D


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
    def asset_items(rows: list[dict]) -> list:
        return [(a["asset"], a) for a in rows]

    rules = [(f"{a['asset']}#{st['rule_code']}", st) for a in assets for st in a["steps"] if st["transform_tags"]]
    finals = [(f"{a['asset']}#{st['rule_code']}", st) for a in assets if a["n_rules"] >= 2
              for st in a["steps"] if F.ROLE_FINAL in st["role_tags"]]
    inc = [a for a in assets if a["strategy"] == "增量"]
    full = [a for a in assets if a["strategy"] == "全量"]
    part = [a for a in assets if a["strategy"] == "分区全量"]
    grain_assets = [a for a in assets if any(_is_grain(st) for st in a["steps"])]
    multi = [a for a in assets if _is_multi_source(a)]
    mw = [a for a in assets if a["n_multi_write_tables"] > 0]
    specs = [
        ("增量资产用一条加工规则直接写目标", UNIT_ASSET, asset_items(inc), lambda a: a["n_rules"] == 1),
        ("分区全量资产用一条加工规则", UNIT_ASSET, asset_items(part), lambda a: a["n_rules"] == 1),
        ("全量资产用一条加工规则", UNIT_ASSET, asset_items(full), lambda a: a["n_rules"] == 1),
        ("含粒度变化的资产把聚合放在独立步骤", UNIT_ASSET, asset_items(grain_assets),
         lambda a: any(st["has_group_by"] for st in a["steps"])),
        ("多来源资产采用各来源独立步骤", UNIT_ASSET, asset_items(multi),
         lambda a: a["n_align_steps"] > 0 or a["source_disjoint_write"]),
        ("多条规则资产的终步不含聚合", UNIT_RULE, finals,
         lambda st: F.TAG_AGG not in st["transform_tags"]),
        ("多条规则共写的资产有重跑保护", UNIT_ASSET, asset_items(mw), lambda a: bool(a["protections"])),
        ("每条加工规则的表引用数不超过参考线", UNIT_RULE, rules,
         lambda st: st["n_from_items"] <= REF_FROM_ITEMS),
        ("中间步只有一个消费者", UNIT_RULE, [(k, st) for k, st in rules if st["consumers"]],
         lambda st: len(st["consumers"]) == 1),
        ("带范围参数的加工规则不伴聚合", UNIT_RULE,
         [(k, st) for k, st in rules if st["range_param_in_where"]], lambda st: not _is_grain(st)),
    ]
    return [{"编号": i, "命题": name, "样本单位": unit, **_eval(items, pred)}
            for i, (name, unit, items, pred) in enumerate(specs, 1)]


# ── 汇总 ───────────────────────────────────────────────────────────────────────

def build_profile(assets: list[dict], bad: list[dict], miss: F.Miss, versions: Counter) -> dict:
    real = _real_steps(assets)
    n_a, n_r = len(assets), len(real)
    missing = Counter()
    for k, v in miss.counts.items():
        missing[MISSING_LABEL.get(k, MISSING_OTHER)] += v
    kinds: Counter = Counter()
    for a in assets:
        kinds.update(a["rule_kinds"])

    layer_c = Counter(a["layer"] for a in assets)
    strat_c = Counter(a["strategy"] for a in assets)
    cross = Counter((a["layer"], a["strategy"]) for a in assets)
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
    dim_steps = [st for st in real if st["n_dim_joins"] > 0]
    dim_final = sum(1 for st in dim_steps if F.ROLE_FINAL in st["role_tags"])

    return _no_none({
        "样本与覆盖": {
            "资产数": n_a, "坏草稿数": len(bad), "加工规则数": n_r,
            "动作规则数": dict(kinds.most_common()),
            "时间性": _share(strat_c),
            "每资产加工规则数": {"分桶": _share(_rule_buckets(assets)),
                            "中位数": _dist(a["n_rules"] for a in assets).get("中位数")},
            "解析失败的加工规则数": sum(1 for st in real if st["parse_error"]),
            "无法归类的加工规则占比": _pct(sum(1 for st in real if st["unclassified"]), n_r),
            "带注释日期的资产占比": _pct(sum(1 for a in assets if a["comment_month_min"]), n_a),
            "缺键": dict(missing.most_common()),
            "坏草稿原因": dict(Counter(_bad_bucket(b["reason"]) for b in bad).most_common()),
            "草稿版本": dict(Counter(_version_label(v) for v in versions.elements()).most_common()),
        },
        "层与时间性": {
            "层": _share(layer_c),
            "层乘时间性": [{"层": l, "时间性": s, "资产数": n, "占比": _pct(n, n_a)}
                      for (l, s), n in cross.most_common(TOP_CROSS)],
        },
        "骨架变体": {
            "变体数": len(sk),
            "前若干名": [{"骨架": k, "资产数": n, "占比": _pct(n, n_a)} for k, n in sk.most_common(TOP_SKELETONS)],
            "按时间性": by_strategy,
        },
        "步骤标签": {
            "变换标签": _share(Counter(t for st in real for t in st["transform_tags"])),
            "纯度": _share(purity),
            "角色": _share(Counter(r for st in real for r in st["role_tags"])),
            "混合组合": [{"组合": k, "规则数": n, "占比": _pct(n, n_r)} for k, n in mix.most_common(TOP_MIX)],
            "含维表关联的规则占比": _pct(len(dim_steps), n_r),
            "含维表关联的规则里落在终步的占比": _pct(dim_final, len(dim_steps)),
        },
        "横向切法": {k: _pct(v, n_a) for k, v in hz.most_common()},
        "写入形态": {"加工规则的写入方式": _share(Counter(st["write_family"] for st in real))},
        "关键分位": {
            "每条加工规则关联数": _dist(st["n_joins"] for st in real),
            "每条加工规则表引用数": _dist(st["n_from_items"] for st in real),
            "每条加工规则公用表表达式数": _dist(st["n_ctes"] for st in real),
            "每条加工规则输出列数": _dist(st["n_output_cols"] for st in real if st["n_output_cols"]),
            "每资产来源表数": _dist(a["n_source_tables"] for a in assets),
            "每资产最多关联数": _dist(max((st["n_joins"] for st in a["steps"]), default=0) for a in assets),
        },
        "假设对表": hypotheses(assets, real),
        "规律分级": regularities(assets),
        "残差": {
            "时间性未知的资产占比": _pct(sum(1 for a in assets if a["strategy"] == F.STRATEGY_UNKNOWN), n_a),
            "写入方式未映射的加工规则占比": _pct(sum(1 for st in real if st["write_family"] == F.WRITE_UNMAPPED), n_r),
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


def render_card(p: dict) -> str:
    s = p["样本与覆盖"]
    L = ["# 存量设计概况卡片", "",
         "百分比四舍五入到整数；「—」表示无样本。只有平台的取数类规则算加工规则，删数、分区交换等动作不计入。", ""]
    L += ["## 一、样本", ""]
    L += _tbl(["项", "值"], [
        ["资产数", s["资产数"]], ["坏草稿数", s["坏草稿数"]], ["加工规则数", s["加工规则数"]],
        ["每资产的加工规则数中位数", s["每资产加工规则数"]["中位数"]],
        ["无法归类的加工规则", _pt(s["无法归类的加工规则占比"])],
        ["解析失败的加工规则数", s["解析失败的加工规则数"]]])
    if s["动作规则数"]:
        L += _tbl(["动作规则", "条数"], [list(kv) for kv in s["动作规则数"].items()])
    L += _tbl(["时间性", "资产占比"], _share_rows(s["时间性"]))
    L += _tbl(["每资产的加工规则数", "资产占比"], _share_rows(s["每资产加工规则数"]["分桶"]))
    if s["缺键"]:
        L += _tbl(["缺键位置", "次数"], [list(kv) for kv in s["缺键"].items()])
    if s["坏草稿原因"]:
        L += _tbl(["坏草稿原因", "份数"], [list(kv) for kv in s["坏草稿原因"].items()])

    L += ["## 二、假设对表", ""]
    rows = []
    for h in p["假设对表"]:
        for i, m in enumerate(h["指标"]):
            val = _pt(m["值"]) if m["类型"] == KIND_PCT else _cell(m["值"])
            rows.append([h["编号"] if i == 0 else "", h["命题"] if i == 0 else "", m["指标"], val, h["样本数"]])
    L += _tbl(["编号", "命题", "指标", "值", "样本数"], rows)

    L += ["## 三、规律分级", "",
          f"一致率：九成五以上为 A 档，八成以上为 B 档，五成五以上为 C 档，其余为 D 档；"
          f"样本少于 {MIN_SAMPLE} 不分档。分半=按名字哈希分两半各算一遍，两半同档记稳定。", ""]
    L += _tbl(["编号", "命题", "样本单位", "样本数", "一致率", "档", "分半"],
              [[r["编号"], r["命题"], r["样本单位"], r["样本数"], _pt(r["一致率"]), r["档"], r["分半"]]
               for r in p["规律分级"]])
    divergent = [r["命题"] for r in p["规律分级"] if r["档"] == GRADE_D]
    L += ["分歧区（D 档，现网没有共同做法）：" + ("、".join(divergent) if divergent else "无"), ""]

    L += ["## 代号说明", "",
          "- 加工规则：平台的取数类规则，一条规则一条写入语句。",
          f"- 范围参数：过滤条件里的时间类或批次类参数。参考线：每条加工规则的表引用数以 {REF_FROM_ITEMS} 为线。",
          "- 粒度变化：规则主体有分组，或只在公用表表达式、子查询里聚合。",
          "- 共写：多条加工规则写同一目标。来源不相交：共写的各规则读的表互不重叠。",
          "- 多来源：规则内有合并分支、分来源落表再合并、或来源不相交的共写，三者任一。", ""]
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
