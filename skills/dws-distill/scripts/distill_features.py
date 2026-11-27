"""存量设计蒸馏·特征层：发现并校验逆向知识草案，提取特征，按种子词典 v0 归类。

全确定性、纯标准库、不解析 SQL——关联/UNION/CTE/分组/写入方式/依赖由逆向引擎算好，
本模块只读结构、做归类。知识草案不是正式契约产物：消费的键见 CONSUMED_KEYS，
缺键计入 missing 不静默当 0（卡片覆盖段披露）。
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

DRAFT_NAME = "knowledge_draft.json"
SKIP_DIR_PREFIXES = (".", "_")
SKIP_DIRS = {"batch_logs"}

# ── 种子词典 v0 ───────────────────────────────────────────────────────────────
# 变换标签（可多标签；纯度=标签数，>=2 记"混合"）
TAG_PASS = "透传"       # 只读单表，无关联无聚合
TAG_RANGE = "范围取数"   # 带时间类参数的过滤，不伴聚合
TAG_ENRICH = "补全"     # 同粒度关联（补属性/码值）
TAG_AGG = "聚合"        # 粒度变化（步骤级 GROUP BY，或仅 CTE 内聚合）
TAG_DEDUP = "去重"      # ROW_NUMBER 取一 / DISTINCT
TAG_UNION = "合并"      # UNION 分支 >= 2
TAG_VIEW = "视图"       # I 视图封装步骤
TAG_EXCHANGE = "分区交换"
TRANSFORM_TAGS = (TAG_PASS, TAG_RANGE, TAG_ENRICH, TAG_AGG, TAG_DEDUP, TAG_UNION)
AGG_FORM_STEP = "步骤级"
AGG_FORM_CTE = "CTE内联"

# 角色标签（不计入纯度）
ROLE_ALIGN = "来源对齐"   # 唯一消费者是汇入步骤
ROLE_ASSEMBLE = "装配"   # 读 >= 2 个兄弟步骤的产出
ROLE_INTERMEDIATE = "中间步"
ROLE_FINAL = "终步"

STRATEGY_LABEL = {"full": "全量", "incremental": "增量", "partition": "分区全量"}
STRATEGY_UNKNOWN = "未知"
LAYER_WHITELIST = ("ods", "dwl", "dwd", "dwb", "dws", "dim", "ads", "app")
LAYER_OTHER = "其他层"
LAYER_UNKNOWN = "未知层"

# 平台删除模式码 → 写入族（逆向 DELETE_MODE_MAP + write_mode 的 0=APPEND）
DELETE_FAMILY = {
    "0": "追加", "1": "清空重写", "2": "追加", "3": "分区覆写", "4": "先删后写",
    "5": "分区覆写", "6": "合并写", "7": "其他", "8": "更新",
}
WRITE_UNMAPPED = "未映射"
JOIN_FAMILY = {"LEFT": "左关联", "INNER": "内关联", "RIGHT": "右关联", "FULL": "全关联", "CROSS": "笛卡尔"}
JOIN_SUBQUERY = "子查询"
JOIN_OTHER = "其他"

PARAM_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
PLATFORM_VAR_RE = re.compile(r"#\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*[^#]*#")
_TIME_KW = ("DATE", "TIME", "DAY", "START", "END", "MONTH")
PARAM_TIME = "时间"
PARAM_CYCLE = "批次"
PARAM_FLAG = "标志"
PARAM_OTHER = "其他"

# 分桶谓词：取模后比较，或取余后比较
_BUCKET_RE = re.compile(r"\bMOD\s*\([^()]*\)\s*(?:=|<>|!=|\bIN\b|\bBETWEEN\b)|\)\s*%\s*\d+\s*=", re.I)
_DEDUP_RN_RE = re.compile(r"\bROW_NUMBER\s*\(\s*\)", re.I)
_DEDUP_DISTINCT_RE = re.compile(r"\bSELECT\s+DISTINCT\b", re.I)
_CASE_WHEN_RE = re.compile(r"\bCASE\s+WHEN\b", re.I)
_AGG_TEXT_RE = re.compile(r"\b(?:SUM|COUNT|AVG|MAX|MIN|STRING_AGG|LISTAGG|GROUP_CONCAT)\s*\(", re.I)
_WINDOW_TEXT_RE = re.compile(r"\bOVER\s*\(", re.I)
_COMMENT_RE = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)
# 注释里的日期：带日的 2024-01-31 / 2024/1/31 / 2024年1月31日；八位 20240131；
# 六位 202403（团队变更注释格式 [YYYYMM 类型]）
_DATE_RE = re.compile(
    r"(20\d{2})[-/.年]?\s?(0[1-9]|1[0-2])[-/.月]?\s?(0[1-9]|[12]\d|3[01])日?"
    r"|(?<!\d)(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)"
    r"|(?<!\d)(20\d{2})(0[1-9]|1[0-2])(?!\d)"
)

# 本模块消费的知识草案键（逆向侧变更需知会；缺键只降级不中断）
CONSUMED_KEYS = (
    "meta.load_strategy.strategy", "meta.patterns[].label", "meta.version",
    "quality.complexity_metrics", "quality.issues[].category/rule_code",
    "field_mappings.fields[].rule_code",
    "topology.steps[].step_id/rule_code/rule_type/exec_sequence/target_table_full/delete_mode/"
    "delete_condition/all_tables_from_sql/is_exchange/is_view_step",
    "topology.data_dependencies[].type", "topology.self_references[].step",
    "topology.scenarios[].is_multi_scenario",
    "data_flow.steps[].step_id/rule_code/write_mode/joins[]/union_branches[]/ctes[]/cte_joins/"
    "group_by/having_clause/where_clause/raw_sql/data_blocks[]",
)
# 核心键：缺失即无法归类该步骤（进残差）；其余键缺失只计入缺键
CORE_PATHS = (
    "data_flow.steps[].joins", "data_flow.steps[].union_branches",
    "data_flow.steps[].group_by", "data_flow.steps[].ctes",
)


class Miss:
    """缺键计数器：期望的键缺失或类型不符时记一笔，调用方拿空值继续。"""

    def __init__(self) -> None:
        self.counts: Counter = Counter()

    def list(self, obj: Any, key: str, path: str) -> list:
        v = obj.get(key) if isinstance(obj, dict) else None
        if not isinstance(v, list):
            self.counts[path] += 1
            return []
        return v
    def dict(self, obj: Any, key: str, path: str) -> dict:
        v = obj.get(key) if isinstance(obj, dict) else None
        if not isinstance(v, dict):
            self.counts[path] += 1
            return {}
        return v

    def num(self, obj: Any, key: str, path: str) -> int | None:
        v = obj.get(key) if isinstance(obj, dict) else None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.counts[path] += 1
            return None
        return int(v)

    def merge(self, other: "Miss") -> None:
        self.counts.update(other.counts)


# ── 发现与校验 ─────────────────────────────────────────────────────────────────

def discover_drafts(root: Path) -> list[tuple[str, Path]]:
    """根目录下每个直接子目录里的 knowledge_draft.json（精确文件名，不用通配）。"""
    found = []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        if not child.is_dir():
            continue
        if child.name.startswith(SKIP_DIR_PREFIXES) or child.name in SKIP_DIRS:
            continue
        p = child / DRAFT_NAME
        if p.is_file():
            found.append((child.name, p))
    return found


def load_draft(path: Path) -> tuple[dict | None, str]:
    """读一份草稿，返回 (草稿, 坏原因)；坏原因非空即不可用。"""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as e:
        return None, f"读文件失败：{e.__class__.__name__}"
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, f"非法格式：第 {e.lineno} 行"
    if not isinstance(doc, dict):
        return None, "结构不符：顶层不是对象"
    if doc.get("spec_type") == "ts" or ("rules" in doc and "topology" not in doc):
        return None, "类型不符：这是 ts 草稿，不是知识草案"
    lack = [k for k in ("meta", "topology", "data_flow") if not isinstance(doc.get(k), dict)]
    if lack:
        return None, "缺段：" + "、".join(lack)
    if not isinstance(doc["topology"].get("steps"), list):
        return None, "结构不符：topology.steps 不是列表"
    if not isinstance(doc["data_flow"].get("steps"), list):
        return None, "结构不符：data_flow.steps 不是列表"
    return doc, ""


# ── 小工具 ─────────────────────────────────────────────────────────────────────

def _s(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def _norm_table(name: Any) -> str:
    return _s(name).strip("`\"[]").lower()


def _short_table(name: Any) -> str:
    return _norm_table(name).rsplit(".", 1)[-1]


def _join_family(join_type: Any, real: Any) -> str:
    """关联族：FROM 伪型=主表不算关联；子查询伪型取 real_join_type。"""
    t = _s(join_type).upper().replace(" JOIN", "").strip()
    if t in ("", "FROM"):
        return "FROM"
    if t in ("FROM_SUBQUERY", "JOIN_SUBQUERY_INNER"):
        r = _s(real).upper().replace(" JOIN", "").strip()
        return r if r in JOIN_FAMILY else JOIN_SUBQUERY
    return t if t in JOIN_FAMILY else JOIN_OTHER


def _write_family(rule_type: Any, delete_mode: Any, write_mode: Any) -> str:
    if str(rule_type) == "9" or "EXCHANGE" in _s(write_mode).upper():
        return TAG_EXCHANGE
    return DELETE_FAMILY.get(_s(delete_mode), WRITE_UNMAPPED)


def _param_class(name: str) -> str:
    n = name.upper()
    if any(k in n for k in _TIME_KW):
        return PARAM_TIME
    if "CYCLE" in n or "BATCH" in n:
        return PARAM_CYCLE
    if "FLAG" in n:
        return PARAM_FLAG
    return PARAM_OTHER


def _param_classes(text: str) -> Counter:
    return Counter(_param_class(n) for n in PARAM_RE.findall(text) + PLATFORM_VAR_RE.findall(text))


def _comment_months(sql: str) -> list[int]:
    """注释里出现的年月（YYYYMM），粗略的设计/变更时间代理。"""
    out = []
    for m in _COMMENT_RE.finditer(sql):
        for g in _DATE_RE.finditer(m.group(0)):
            y, mo = (g.group(1), g.group(2)) if g.group(1) else (
                (g.group(4), g.group(5)) if g.group(4) else (g.group(7), g.group(8)))
            out.append(int(y) * 100 + int(mo))
    return out


def _walk_blocks(blocks: list, depth: int, acc: dict) -> None:
    for b in blocks:
        if not isinstance(b, dict):
            continue
        acc["n_blocks"] += 1
        acc["block_types"][_s(b.get("type"))] += 1
        acc["max_depth"] = max(acc["max_depth"], depth + 1)
        _walk_blocks(b.get("children") if isinstance(b.get("children"), list) else [], depth + 1, acc)


def _count_join_entries(entries: list, fams: Counter) -> int:
    """数一条入口列表里的维表关联（真关联且源表以 _d 结尾），同时累计关联族。"""
    dim = 0
    for j in entries:
        if not isinstance(j, dict):
            continue
        fam = _join_family(j.get("join_type"), j.get("real_join_type"))
        fams[fam] += 1
        if fam != "FROM" and _short_table(j.get("source_table")).endswith("_d"):
            dim += 1
    return dim


# ── 逐步骤特征 ─────────────────────────────────────────────────────────────────

def _step_features(t: dict, f: dict) -> tuple[dict, Miss]:
    """返回 (特征, 本步骤缺键)。缺键按步骤计，不连累同资产的其他步骤。"""
    miss = Miss()
    raw_sql = _s(f.get("raw_sql")) or _s(t.get("query_sql"))
    where = _s(f.get("where_clause"))

    fams: Counter = Counter()
    joins = miss.list(f, "joins", "data_flow.steps[].joins")
    dim = _count_join_entries(joins, fams)
    branches = miss.list(f, "union_branches", "data_flow.steps[].union_branches")
    branch_tables = 0
    for b in branches:
        if isinstance(b, dict):
            ents = b.get("source_tables") if isinstance(b.get("source_tables"), list) else []
            branch_tables += len(ents)
            dim += _count_join_entries(ents, fams)
    ctes = miss.list(f, "ctes", "data_flow.steps[].ctes")
    cte_refs = miss.list(f, "cte_joins", "data_flow.steps[].cte_joins")
    group_by = miss.list(f, "group_by", "data_flow.steps[].group_by")
    blocks = miss.list(f, "data_blocks", "data_flow.steps[].data_blocks")
    read_tables = [x for x in miss.list(t, "all_tables_from_sql", "topology.steps[].all_tables_from_sql")
                   if isinstance(x, str)]

    cte_types: Counter = Counter()
    cte_text = []
    for c in ctes:
        if isinstance(c, dict):
            cte_text.append(_s(c.get("raw_sql")) + " " + _s(c.get("where_clause")))
            for fld in c.get("fields") if isinstance(c.get("fields"), list) else []:
                if isinstance(fld, dict):
                    cte_types[_s(fld.get("transform_type"))] += 1
    cte_text = " ".join(cte_text)
    cte_has_agg = bool(cte_types["aggregate"] or cte_types["pivot"]) or bool(_AGG_TEXT_RE.search(cte_text))
    cte_has_window = bool(cte_types["window"]) or bool(_WINDOW_TEXT_RE.search(cte_text))

    block_acc = {"n_blocks": 0, "block_types": Counter(), "max_depth": 0}
    _walk_blocks(blocks, 0, block_acc)
    n_joins = sum(v for k, v in fams.items() if k != "FROM")

    st = {
        "step_id": _s(t.get("step_id")),
        "rule_code": _s(t.get("rule_code")),
        "exec_sequence": miss.num(t, "exec_sequence", "topology.steps[].exec_sequence") or 0,
        "target_table_full": _s(t.get("target_table_full")),
        "write_family": _write_family(t.get("rule_type"), t.get("delete_mode"), f.get("write_mode")),
        "has_delete_condition": bool(_s(t.get("delete_condition"))),
        "is_exchange": bool(t.get("is_exchange")),
        "is_view_step": bool(t.get("is_view_step")),
        # 规模
        "n_joins": n_joins,
        "join_families": {k: v for k, v in fams.items() if k != "FROM"},
        "n_dim_joins": dim,
        "n_from_items": max(len(joins) + branch_tables + len(cte_refs), n_joins + max(fams["FROM"], 1)),
        "n_union_branches": len(branches),
        "n_ctes": len(ctes),
        "n_blocks": block_acc["n_blocks"],
        "n_subqueries": sum(v for k, v in block_acc["block_types"].items() if "subquery" in k),
        "block_depth": block_acc["max_depth"],
        "n_case_when": len(_CASE_WHEN_RE.findall(raw_sql)),
        "sql_lines": raw_sql.count("\n") + 1 if raw_sql else 0,
        # 粒度变化与落地形态
        "has_group_by": len(group_by) > 0,
        "cte_has_agg": cte_has_agg,
        "cte_has_window": cte_has_window,
        "dedupe": bool(_DEDUP_RN_RE.search(raw_sql)) or bool(_DEDUP_DISTINCT_RE.search(raw_sql)),
        # 参数与分桶
        "param_classes": dict(_param_classes(raw_sql)),
        "time_param_in_where": bool(_param_classes(where)[PARAM_TIME]),
        "bucket_predicates": len(_BUCKET_RE.findall(raw_sql)),
        "_read_tables": [_norm_table(x) for x in read_tables],
        "_comment_months": _comment_months(raw_sql),
    }
    return st, miss


# ── 归类 ───────────────────────────────────────────────────────────────────────

def _tag_steps(steps: list[dict]) -> None:
    for st in steps:
        tags = set()
        if st["is_view_step"]:
            tags = {TAG_VIEW}
        elif st["is_exchange"]:
            tags = {TAG_EXCHANGE}
        else:
            if st["n_union_branches"] >= 2:
                tags.add(TAG_UNION)
            if st["has_group_by"]:
                tags.add(TAG_AGG)
                st["agg_form"] = AGG_FORM_STEP
            elif st["cte_has_agg"]:
                tags.add(TAG_AGG)
                st["agg_form"] = AGG_FORM_CTE
            if st["dedupe"] and TAG_AGG not in tags:
                tags.add(TAG_DEDUP)
            if st["n_joins"] >= 1 and TAG_UNION not in tags:
                tags.add(TAG_ENRICH)
            if (st["time_param_in_where"] and TAG_AGG not in tags and TAG_UNION not in tags
                    and st["n_joins"] <= 1):
                tags.add(TAG_RANGE)
            if not tags:
                tags.add(TAG_PASS)
        st["transform_tags"] = [t for t in TRANSFORM_TAGS if t in tags]
        st["purity"] = len(st["transform_tags"])


def _tag_roles(steps: list[dict]) -> None:
    for i, st in enumerate(steps):
        cons = st["consumers"]
        roles = []
        if (len(cons) == 1 and st["transform_tags"] != [TAG_VIEW]
                and (steps[cons[0]]["n_union_branches"] >= 2 or len(steps[cons[0]]["reads_sibling"]) >= 2)):
            roles.append(ROLE_ALIGN)
        if len(st["reads_sibling"]) >= 2:
            roles.append(ROLE_ASSEMBLE)
        if st["transform_tags"] != [TAG_VIEW]:
            roles.append(ROLE_INTERMEDIATE if cons else ROLE_FINAL)
        st["role_tags"] = roles


_SKELETON_CODE = {TAG_PASS: "透", TAG_RANGE: "范", TAG_ENRICH: "补", TAG_AGG: "聚",
                  TAG_DEDUP: "去", TAG_UNION: "并", TAG_VIEW: "视", TAG_EXCHANGE: "换"}


def _skeleton(steps: list[dict]) -> str:
    """纵向骨架签名：按执行序排的变换标签，连续同名折叠成「名×n」。"""
    labels = []
    for st in steps:
        if st["unclassified"]:
            labels.append("？")
        elif st["purity"] >= 2:
            labels.append("混")
        else:
            labels.append(_SKELETON_CODE[st["transform_tags"][0]])
    out: list[list] = []
    for lb in labels:
        if out and out[-1][0] == lb:
            out[-1][1] += 1
        else:
            out.append([lb, 1])
    return "·".join(f"{lb}×{n}" if n > 1 else lb for lb, n in out)


def _protections(groups: dict, has_delete_before_write: bool) -> list:
    """多规则共写的重跑保护：清空/合并/分区/自引用去重/先删后写依赖。"""
    prot = {"先删后写依赖"} if has_delete_before_write else set()
    for writers in groups.values():
        fams = [w["write_family"] for w in writers]
        if all(f == "合并写" for f in fams):
            prot.add("全合并写")
        if all(f == "分区覆写" for f in fams):
            prot.add("分区各写")
        if any(w["self_reference"] for w in writers):
            prot.add("自引用去重")
        first = min(writers, key=lambda w: (w["exec_sequence"], w["rule_code"]))
        if first["write_family"] in ("清空重写", "先删后写"):
            prot.add("首写清空")
    return sorted(prot)


def _sort_steps(steps: list[dict]) -> list[dict]:
    return sorted(steps, key=lambda s: (s["exec_sequence"], s["rule_code"], s["step_id"]))


# ── 逐资产 ─────────────────────────────────────────────────────────────────────

def _layer_of(target_table: str) -> str:
    prefix = _short_table(target_table).split("_", 1)[0]
    return prefix if prefix in LAYER_WHITELIST else (LAYER_OTHER if prefix else LAYER_UNKNOWN)


def extract_asset(draft: dict, asset: str, miss: Miss) -> dict:
    meta = draft.get("meta") or {}
    topo = draft.get("topology") or {}
    quality = draft.get("quality") or {}
    field_map = draft.get("field_mappings") or {}
    local = Miss()

    flows = {}
    for f in draft["data_flow"]["steps"]:
        if isinstance(f, dict):
            flows[f.get("step_id") or f.get("rule_code")] = f
    steps = []
    for t in draft["topology"]["steps"]:
        if not isinstance(t, dict):
            continue
        st, sm = _step_features(t, flows.get(t.get("step_id")) or flows.get(t.get("rule_code")) or {})
        # 核心键缺失=无法归类，进残差；引用表清单等外围键缺失只计入缺键
        st["unclassified"] = any(sm.counts[p] for p in CORE_PATHS)
        local.merge(sm)
        steps.append(st)
    steps = _sort_steps(steps)

    cols: Counter = Counter()
    for fld in local.list(field_map, "fields", "field_mappings.fields"):
        if isinstance(fld, dict):
            cols[_s(fld.get("rule_code"))] += 1
    parse_err = {_s(i.get("rule_code")) for i in local.list(quality, "issues", "quality.issues")
                 if isinstance(i, dict) and _s(i.get("category")) == "parse_error"}
    self_ref_steps = {_s(sr.get("step")) for sr in local.list(topo, "self_references", "topology.self_references")
                      if isinstance(sr, dict)}

    # 兄弟步骤读写关系：读到自己写的目标=自引用；读到别的步骤写的表=读兄弟
    writers: dict = defaultdict(list)
    for i, st in enumerate(steps):
        writers[_norm_table(st["target_table_full"])].append(i)
    all_reads: set = set()
    for i, st in enumerate(steps):
        own = _norm_table(st["target_table_full"])
        sibs = set()
        self_ref = st["step_id"] in self_ref_steps
        for n in st.pop("_read_tables"):
            all_reads.add(n)
            if n == own:
                self_ref = True
                continue
            sibs.update(j for j in writers.get(n, []) if j != i)
        st["reads_sibling"] = sorted(sibs)
        st["self_reference"] = self_ref
        st["n_output_cols"] = cols.get(st["rule_code"], 0)
        st["parse_error"] = st["rule_code"] in parse_err
    consumers: dict = defaultdict(list)
    for i, st in enumerate(steps):
        for j in st["reads_sibling"]:
            consumers[j].append(i)
    for i, st in enumerate(steps):
        st["consumers"] = sorted(consumers.get(i, []))
    _tag_steps(steps)
    _tag_roles(steps)

    real = [st for st in steps if not st["is_view_step"]]
    targets = sorted({_norm_table(st["target_table_full"]) for st in real if st["target_table_full"]})
    strategy = _s(local.dict(meta, "load_strategy", "meta.load_strategy").get("strategy"))
    months = sorted({m for st in steps for m in st.pop("_comment_months")})

    groups: dict = defaultdict(list)
    for st in real:
        if st["target_table_full"]:
            groups[_norm_table(st["target_table_full"])].append(st)
    multi_groups = {k: v for k, v in groups.items() if len(v) > 1}
    has_dbw = any(_s(d.get("type")) == "delete_before_write"
                  for d in local.list(topo, "data_dependencies", "topology.data_dependencies")
                  if isinstance(d, dict))

    record = {
        "asset": asset,
        "n_rules": len(real),
        "n_view_steps": len(steps) - len(real),
        "n_final_targets": len(targets),
        "layer": _layer_of(targets[0]) if targets else LAYER_UNKNOWN,
        "strategy": STRATEGY_LABEL.get(strategy, STRATEGY_UNKNOWN),
        "patterns": sorted({_s(p.get("label")) for p in local.list(meta, "patterns", "meta.patterns")
                            if isinstance(p, dict) and _s(p.get("label"))}),
        "complexity": {k: v for k, v in local.dict(quality, "complexity_metrics", "quality.complexity_metrics").items()
                       if isinstance(v, (int, float)) and not isinstance(v, bool)},
        "n_multi_write_tables": len(multi_groups),
        "n_align_steps": sum(1 for st in real if ROLE_ALIGN in st["role_tags"]),
        "has_union_step": any(st["n_union_branches"] >= 2 for st in real),
        "protections": _protections(multi_groups, has_dbw),
        "bucketed": any(st["bucket_predicates"] > 0 for st in real),
        "partitioned": strategy == "partition" or any(st["write_family"] == "分区覆写" for st in real),
        "n_self_refs": sum(1 for st in real if st["self_reference"]),
        "multi_scenario": any(bool(sc.get("is_multi_scenario"))
                              for sc in local.list(topo, "scenarios", "topology.scenarios") if isinstance(sc, dict)),
        "comment_month_min": months[0] if months else None,
        "comment_month_max": months[-1] if months else None,
        "skeleton": _skeleton(real),
        "n_source_tables": len(all_reads - set(targets)),
        "steps": steps,
    }
    miss.merge(local)
    return record


def extract_all(items: list[tuple[str, Path]]) -> tuple[list[dict], list[dict], Miss, Counter]:
    """批量提取。返回 (资产记录, 坏草清单, 缺键计数, 草稿版本分布)。"""
    miss = Miss()
    assets: list[dict] = []
    bad: list[dict] = []
    versions: Counter = Counter()
    for asset, path in items:
        draft, reason = load_draft(path)
        if draft is None:
            bad.append({"asset": asset, "reason": reason})
            continue
        versions[_s((draft.get("meta") or {}).get("version")) or "无版本号"] += 1
        assets.append(extract_asset(draft, asset, miss))
    return assets, bad, miss, versions
