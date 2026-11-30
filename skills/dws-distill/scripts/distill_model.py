"""存量设计蒸馏·资产模型：把一份逆向知识草案整理成阅读员要看的事实。

规模、写入方式、读写关系复用特征层（distill_features）算好的结果；这里只补阅读要用的
原文性信息：规则中文名、场景、调度并行、引擎概述、参数、字段中文名、变更注释。
全确定性，不解析 SQL。
"""
from __future__ import annotations

import re
from typing import Any

import distill_features as F

# 拆的深度（资产卡 split.depth 的闭集）
DEPTH_TABLE = "table"     # 落了中间表：多条加工规则
DEPTH_CTE = "cte"         # 一条加工规则，内部用公用表表达式分出工序
DEPTH_NONE = "none"       # 一条加工规则写完，内部没有工序边界
DEPTH_LABEL = {DEPTH_TABLE: "落中间表", DEPTH_CTE: "公用表表达式分段", DEPTH_NONE: "没拆"}

VIEW_KIND = "视图"
_COMMENT_RE = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)
_EXPR_MAX = 100


def _s(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def _list(v: Any) -> list:
    return v if isinstance(v, list) else []


def _dicts(v: Any) -> list:
    return [x for x in _list(v) if isinstance(x, dict)]


def _rule_kind(st: dict) -> str:
    if st.get("is_view_step"):
        return VIEW_KIND
    return st.get("rule_kind") or F.RULE_KIND_OTHER


def build(draft: dict, asset: str) -> dict:
    """草稿 → 资产模型。草稿须先过 distill_features.load_draft 校验。"""
    rec = F.extract_asset(draft, asset, F.Miss())
    meta = draft.get("meta") or {}
    topo = draft.get("topology") or {}
    business = draft.get("business_logic") or {}
    source = draft.get("source") or {}
    load = meta.get("load_strategy") if isinstance(meta.get("load_strategy"), dict) else {}

    flows: dict = {}
    for f in _dicts(draft.get("data_flow", {}).get("steps")):
        flows[_s(f.get("step_id")) or _s(f.get("rule_code"))] = f
    topo_by_step = {_s(t.get("step_id")): t for t in _dicts(topo.get("steps"))}
    descs = {_s(d.get("rule_code")): _s(d.get("logic")) for d in _dicts(business.get("step_descriptions"))}
    src_sql = {_s(r.get("rule_code")): _s(r.get("sql")) for r in _dicts(source.get("raw_sql"))}

    rules = []
    for st in rec["steps"]:
        t = topo_by_step.get(st["step_id"], {})
        f = flows.get(st["step_id"]) or flows.get(st["rule_code"]) or {}
        sql = _s(f.get("raw_sql")) or src_sql.get(st["rule_code"], "")
        ctes = []
        for c in _dicts(f.get("ctes")):
            csql = _s(c.get("raw_sql"))
            ctes.append({
                "name": _s(c.get("name")),
                "sources": [x for x in (_s(s.get("name")) for s in _dicts(c.get("source_tables"))) if x],
                "n_fields": len(_list(c.get("fields"))),
                "sql": csql,
                "agg": bool(F._AGG_TEXT_RE.search(csql)),
            })
        joins = [{k: _s(j.get(k)) for k in ("source_table", "alias", "join_type", "join_condition", "real_join_type")}
                 for j in _dicts(f.get("joins"))]
        rules.append({
            "code": st["rule_code"],
            "step_id": st["step_id"],
            "seq": st["exec_sequence"],
            "kind": _rule_kind(st),
            "type_label": st["rule_type_label"],
            "name": _s(t.get("rule_name")),
            "target": st["target_table_full"],
            "write": st["write_family"],
            "write_label": _s(t.get("delete_mode_label")),
            "delete_condition": _s(t.get("delete_condition")),
            "sources": [x for x in (_s(x) for x in _list(t.get("source_tables_from_sql"))) if x],
            "reads": [x for x in (_s(x) for x in _list(t.get("all_tables_from_sql"))) if x],
            "n_joins": st["n_joins"],
            "joins": joins,
            "ctes": ctes,
            "n_union": st["n_union_branches"],
            "has_group_by": st["has_group_by"],
            "group_by": [_s(g.get("field")) if isinstance(g, dict) else _s(g) for g in _list(f.get("group_by"))],
            "having": _s(f.get("having_clause")),
            "where": _s(f.get("where_clause")),
            "params": sorted(set(F.PARAM_RE.findall(sql))),
            "param_classes": st["param_classes"],
            "buckets": st["bucket_predicates"],
            "self_ref": st["self_reference"],
            "reads_sibling": [rec["steps"][j]["rule_code"] for j in st["reads_sibling"]],
            "consumers": [rec["steps"][j]["rule_code"] for j in st["consumers"]],
            "exchange_temp": _s(t.get("exchange_temp_table")),
            "scenario": _s(t.get("scenario_name")),
            "is_common": bool(t.get("is_common_step")),
            "engine_desc": descs.get(st["rule_code"], ""),
            "parse_error": st["parse_error"],
            "sql": sql,
            "sql_lines": sql.count("\n") + 1 if sql else 0,
        })

    select_codes = [r["code"] for r in rules if r["kind"] == F.RULE_KIND_SELECT]
    code_of_step = {r["step_id"]: r["code"] for r in rules}
    target_by_code = {r["code"]: r["target"] for r in rules}

    deps = [{"from": code_of_step.get(_s(d.get("from")), ""), "to": code_of_step.get(_s(d.get("to")), ""),
             "type": _s(d.get("type")), "table": _s(d.get("intermediate_table"))}
            for d in _dicts(topo.get("data_dependencies"))]
    schedule = [{"sequence": s.get("sequence"),
                 "rules": [code_of_step.get(_s(x), "") for x in _list(s.get("parallel_steps"))]}
                for s in _dicts(topo.get("schedule_plan"))]

    # 字段：字段映射为主，制品里的中文说明补齐
    remarks = {(_s(r.get("rule_code")).lower(), _s(r.get("target_field")).lower()): _s(r.get("remark"))
               for r in _dicts(source.get("target_fields_raw"))}
    meta_comments = meta.get("target_field_comments") if isinstance(meta.get("target_field_comments"), dict) else {}
    fields, seen = [], set()
    for fld in _dicts((draft.get("field_mappings") or {}).get("fields")):
        rule, name = _s(fld.get("rule_code")), _s(fld.get("target_field"))
        if not name or (rule, name.lower()) in seen:
            continue
        seen.add((rule, name.lower()))
        comment = _s(fld.get("field_comment")) or remarks.get((rule, name.lower()), "") \
            or _s(meta_comments.get(name)) or _s(meta_comments.get(name.lower()))
        fields.append({"rule": rule, "field": name, "type": _s(fld.get("field_type")),
                       "transform": _s(fld.get("transform_type")),
                       "expr": " ".join(_s(fld.get("excel_source_field")).split())[:_EXPR_MAX],
                       "comment": comment})

    comments = []
    for r in rules:
        for m in _COMMENT_RE.finditer(r["sql"]):
            text = " ".join(m.group(0).split())
            if text and text not in ("/* */", "--"):
                comments.append({"rule": r["code"], "line": r["sql"].count("\n", 0, m.start()) + 1, "text": text})

    months = [m for m in (rec["comment_month_min"], rec["comment_month_max"]) if m]
    return {
        "asset": asset,
        "target_table": _s(meta.get("target_table")) or ", ".join(sorted({r["target"] for r in rules if r["target"]})),
        "table_comment": _s(meta.get("table_comment")),
        "strategy": _s(load.get("label")) or rec["strategy"],
        "strategy_detail": _s(load.get("detail")),
        "dual_chain": isinstance(load.get("dual_chain"), dict),
        "scenarios": [{"name": _s(sc.get("name")), "partition": _s(sc.get("partition")),
                       "rules": [code_of_step.get(c, _s(c)) for c in _list(sc.get("rule_codes"))]}
                      for sc in _dicts(topo.get("scenarios"))],
        "multi_scenario": rec["multi_scenario"],
        "schedule": schedule,
        "deps": deps,
        "rules": rules,
        "select_codes": select_codes,
        "all_codes": [r["code"] for r in rules],
        "fields": fields,
        "comments": comments,
        "comment_month_min": rec["comment_month_min"],
        "comment_month_max": rec["comment_month_max"],
        "comment_months": months,
        "reads": sorted({x for r in rules for x in r["reads"]}),
        "writes": sorted({F._norm_table(r["target"]) for r in rules if r["target"]}),
        "final_targets": sorted({F._norm_table(r["target_table_full"]) for r in rec["steps"]
                                 if F.ROLE_FINAL in r["role_tags"] and r["target_table_full"]}),
        "by_code": {r["code"]: r for r in rules},
        "target_by_code": target_by_code,
    }
