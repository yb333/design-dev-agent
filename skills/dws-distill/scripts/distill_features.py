"""存量设计蒸馏·特征层：发现并校验逆向知识草案，提取特征，按种子词典 v0 归类。

全确定性、纯标准库、不解析 SQL——关联/UNION/CTE/分组/写入方式/依赖由逆向引擎算好，
本模块只读结构、做归类。知识草案不是正式契约产物：消费的键见 CONSUMED_KEYS，
缺键计入 missing 不静默当 0（卡片覆盖段披露）。

只有平台的取数类规则算加工规则；删数规则、分区交换等是写入动作，不参与归类与计数。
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
TAG_PASS = "透传"       # 只读单表（可带过滤与列加工），无关联无聚合
TAG_RANGE = "范围取数"   # 带范围参数的过滤，不伴聚合
TAG_ENRICH = "补全"     # 同粒度关联（补属性/码值）
TAG_AGG = "聚合"        # 粒度变化（规则主体分组，或只在公用表表达式/子查询里聚合）
TAG_DEDUP = "去重"      # ROW_NUMBER 取一 / DISTINCT
TAG_UNION = "合并"      # UNION 分支 >= 2
TAG_VIEW = "视图"       # I 视图封装步骤
TAG_EXCHANGE = "分区交换"
TRANSFORM_TAGS = (TAG_PASS, TAG_RANGE, TAG_ENRICH, TAG_AGG, TAG_DEDUP, TAG_UNION)
AGG_FORM_STEP = "规则主体"
AGG_FORM_CTE = "公用表表达式"
AGG_FORM_SUBQUERY = "子查询"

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

# 平台规则类型（逆向 RULE_TYPE_MAP）→ 步骤性质。取数类是加工规则；其余是写入动作或平台动作。
RULE_KIND_SELECT = "加工"
RULE_KIND_DELETE = "删数"
RULE_KIND_EXCHANGE = "分区交换"
RULE_KIND_OTHER = "其他动作"
SELECT_RULE_TYPES = (1, 8, 14)
_RULE_KIND_BY_TYPE = {1: RULE_KIND_SELECT, 8: RULE_KIND_SELECT, 14: RULE_KIND_SELECT,
                      2: RULE_KIND_DELETE, 9: RULE_KIND_EXCHANGE}
RULE_TYPE_LABEL = {
    2: "删数规则", 3: "备份规则", 4: "查询规则", 5: "逻辑视图", 6: "物理视图", 7: "度量规则",
    9: "分区交换", 10: "存储过程规则", 11: "接口规则", 13: "维护规则", 15: "判断规则",
}
RULE_TYPE_OTHER_LABEL = "其他类型规则"
RULE_TYPE_UNLABELED = "未标类型规则"
VIEW_LABEL = "视图"
FAMILY_DELETE = "删数"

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
RANGE_PARAMS = (PARAM_TIME, PARAM_CYCLE)

# 分桶谓词：取模后比较，或取余后比较
_BUCKET_RE = re.compile(r"\bMOD\s*\([^()]*\)\s*(?:=|<>|!=|\bIN\b|\bBETWEEN\b)|\)\s*%\s*\d+\s*=", re.I)
_DEDUP_RN_RE = re.compile(r"\bROW_NUMBER\s*\(\s*\)", re.I)
_DEDUP_DISTINCT_RE = re.compile(r"\bSELECT\s+DISTINCT\b", re.I)
_CASE_WHEN_RE = re.compile(r"\bCASE\s+WHEN\b", re.I)
_AGG_TEXT_RE = re.compile(r"\b(?:SUM|COUNT|AVG|MAX|MIN|STRING_AGG|LISTAGG|GROUP_CONCAT)\s*\(", re.I)
_WINDOW_TEXT_RE = re.compile(r"\bOVER\s*\(", re.I)
_GROUP_TEXT_RE = re.compile(r"\bGROUP\s+BY\b", re.I)
_COMMENT_RE = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)
# 注释里的日期：带日的 2024-01-31 / 2024/1/31 / 2024年1月31日；八位 20240131；
# 六位 202403（团队变更注释格式 [YYYYMM 类型]）
_DATE_RE = re.compile(
    r"(20\d{2})[-/.年]?\s?(0[1-9]|1[0-2])[-/.月]?\s?(0[1-9]|[12]\d|3[01])日?"
    r"|(?<!\d)(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)"
    r"|(?<!\d)(20\d{2})(0[1-9]|1[0-2])(?!\d)"
)

# 共写组里各规则来源表的关系
REL_DISJOINT = "不相交"
REL_OVERLAP = "重叠"
REL_UNKNOWN = "未知"

# 重跑保护
PROT_FIRST_TRUNCATE = "首写清空"
PROT_DELETE_RULE = "独立删数规则"
PROT_DELETE_BEFORE_WRITE = "先删后写依赖"
PROT_ALL_MERGE = "全合并写"
PROT_ALL_PARTITION = "分区各写"
PROT_SELF_REF = "自引用去重"
PROTECTIONS = (PROT_FIRST_TRUNCATE, PROT_DELETE_RULE, PROT_DELETE_BEFORE_WRITE,
               PROT_ALL_MERGE, PROT_ALL_PARTITION, PROT_SELF_REF)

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
    "group_by/having_clause/where_clause/raw_sql/data_blocks[]/join_paths",
)
# 核心键：缺失即无法归类该规则（进残差）；其余键缺失只计入缺键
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


def no_draft_hint(root: Path) -> str:
    """没找到知识草案时说清下一步：指到制品包目录和没跑逆向是两种不同的错。"""
    xlsx_here = any(p.is_file() and p.suffix.lower() == ".xlsx" for p in root.iterdir())
    xlsx_below = any(p.is_file() and p.suffix.lower() == ".xlsx"
                     for child in root.iterdir() if child.is_dir() for p in child.iterdir())
    if xlsx_here or xlsx_below:
        return "这个目录里放的是制品包，不是逆向产出——先用逆向 skill 解析出知识草案，再把它的产出根目录传进来"
    return "先用逆向 skill 把存量解析成知识草案（每个资产一个文件夹，里面有 knowledge_draft.json），再把产出根目录传进来"


# ── 小工具 ─────────────────────────────────────────────────────────────────────

def _s(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def _norm_table(name: Any) -> str:
    return _s(name).strip("`\"[]").lower()


def _short_table(name: Any) -> str:
    return _norm_table(name).rsplit(".", 1)[-1]


def _rule_kind(rule_type: Any) -> str:
    """步骤性质。类型缺失按加工规则（兼容旧草稿），不因缺类型把规则丢出统计。"""
    if rule_type is None or isinstance(rule_type, bool):
        return RULE_KIND_SELECT
    try:
        return _RULE_KIND_BY_TYPE.get(int(rule_type), RULE_KIND_OTHER)
    except (TypeError, ValueError):
        return RULE_KIND_SELECT


def _rule_type_label(rule_type: Any) -> str:
    if rule_type is None or isinstance(rule_type, bool):
        return RULE_TYPE_UNLABELED
    try:
        rt = int(rule_type)
    except (TypeError, ValueError):
        return RULE_TYPE_UNLABELED
    if rt in SELECT_RULE_TYPES:
        return "取数规则"
    return RULE_TYPE_LABEL.get(rt, RULE_TYPE_OTHER_LABEL)


def _join_family(join_type: Any, real: Any) -> str:
    """关联族：FROM 伪型=主表不算关联；子查询伪型取 real_join_type。"""
    t = _s(join_type).upper().replace(" JOIN", "").strip()
    if t in ("", "FROM"):
        return "FROM"
    if t in ("FROM_SUBQUERY", "JOIN_SUBQUERY_INNER"):
        r = _s(real).upper().replace(" JOIN", "").strip()
        return r if r in JOIN_FAMILY else JOIN_SUBQUERY
    return t if t in JOIN_FAMILY else JOIN_OTHER


def _write_family(rule_type: Any, rule_kind: str, delete_mode: Any, write_mode: Any) -> str:
    if rule_kind == RULE_KIND_DELETE:
        return FAMILY_DELETE
    if str(rule_type) == "9" or "EXCHANGE" in _s(write_mode).upper():
        return TAG_EXCHANGE
    return DELETE_FAMILY.get(_s(delete_mode), WRITE_UNMAPPED)


def _param_class(name: str) -> str:
    n = name.upper()
    # 时间类：名字含日期类词，或按下划线分出来的词段里有 DT（dt 单独成段才算，防 WIDTH 误判）
    if any(k in n for k in _TIME_KW) or "DT" in set(re.split(r"[^A-Z0-9]+", n)):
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


def _collect_subquery_sql(obj: Any) -> list:
    """递归收集 join_paths / join_usage 里的子查询原文（聚合形态判定用）。"""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "subquery_sql":
                if _s(v):
                    out.append(v)
            else:
                out.extend(_collect_subquery_sql(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_collect_subquery_sql(v))
    return out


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


def _compress_families(fams: list) -> str:
    """按执行序排的写入方式，连续同名折叠：清空重写→追加×2。"""
    out: list[list] = []
    for f in fams:
        if out and out[-1][0] == f:
            out[-1][1] += 1
        else:
            out.append([f, 1])
    return "→".join(f"{f}×{n}" if n > 1 else f for f, n in out)


# ── 逐步骤特征 ─────────────────────────────────────────────────────────────────

def _step_features(t: dict, f: dict) -> tuple[dict, Miss]:
    """返回 (特征, 本步骤缺键)。缺键按步骤计，不连累同资产的其他步骤。"""
    miss = Miss()
    rule_type = t.get("rule_type")
    kind = _rule_kind(rule_type)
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
    subq_text = " ".join(_collect_subquery_sql({k: f.get(k) for k in ("join_paths", "join_usage")}))
    subq_has_agg = bool(_AGG_TEXT_RE.search(subq_text)) or bool(_GROUP_TEXT_RE.search(subq_text))

    block_acc = {"n_blocks": 0, "block_types": Counter(), "max_depth": 0}
    _walk_blocks(blocks, 0, block_acc)
    n_joins = sum(v for k, v in fams.items() if k != "FROM")
    where_classes = _param_classes(where)

    st = {
        "step_id": _s(t.get("step_id")),
        "rule_code": _s(t.get("rule_code")),
        "rule_kind": kind,
        "rule_type_label": _rule_type_label(rule_type),
        "exec_sequence": miss.num(t, "exec_sequence", "topology.steps[].exec_sequence") or 0,
        "target_table_full": _s(t.get("target_table_full")),
        "write_family": _write_family(rule_type, kind, t.get("delete_mode"), f.get("write_mode")),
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
        "subq_has_agg": subq_has_agg,
        "dedupe": bool(_DEDUP_RN_RE.search(raw_sql)) or bool(_DEDUP_DISTINCT_RE.search(raw_sql)),
        # 参数与过滤
        "param_classes": dict(_param_classes(raw_sql)),
        "where_empty": not bool(where),
        "range_param_in_where": any(where_classes[p] for p in RANGE_PARAMS),
        "bucket_predicates": len(_BUCKET_RE.findall(raw_sql)),
        "_read_tables": [_norm_table(x) for x in read_tables],
        "_comment_months": _comment_months(raw_sql),
    }
    return st, miss


# ── 归类 ───────────────────────────────────────────────────────────────────────

def _is_grain(st: dict) -> bool:
    return st["has_group_by"] or st["cte_has_agg"] or st["subq_has_agg"]


def _tag_steps(steps: list[dict], sel: list) -> None:
    """只给加工规则打变换标签；其余步骤标签为空。"""
    for i in sel:
        st = steps[i]
        tags = set()
        if st["n_union_branches"] >= 2:
            tags.add(TAG_UNION)
        if st["has_group_by"]:
            tags.add(TAG_AGG)
            st["agg_form"] = AGG_FORM_STEP
        elif st["cte_has_agg"]:
            tags.add(TAG_AGG)
            st["agg_form"] = AGG_FORM_CTE
        elif st["subq_has_agg"]:
            tags.add(TAG_AGG)
            st["agg_form"] = AGG_FORM_SUBQUERY
        if st["dedupe"] and TAG_AGG not in tags:
            tags.add(TAG_DEDUP)
        if st["n_joins"] >= 1 and TAG_UNION not in tags:
            tags.add(TAG_ENRICH)
        if st["range_param_in_where"] and TAG_AGG not in tags and TAG_UNION not in tags and st["n_joins"] <= 1:
            tags.add(TAG_RANGE)
        if not tags:
            tags.add(TAG_PASS)
        st["transform_tags"] = [t for t in TRANSFORM_TAGS if t in tags]
        st["purity"] = len(st["transform_tags"])


def _tag_roles(steps: list[dict], sel: list) -> None:
    for i in sel:
        st = steps[i]
        cons = st["consumers"]
        roles = []
        if (len(cons) == 1
                and (steps[cons[0]]["n_union_branches"] >= 2 or len(steps[cons[0]]["reads_sibling"]) >= 2)):
            roles.append(ROLE_ALIGN)
        if len(st["reads_sibling"]) >= 2:
            roles.append(ROLE_ASSEMBLE)
        roles.append(ROLE_INTERMEDIATE if cons else ROLE_FINAL)
        st["role_tags"] = roles


_SKELETON_CODE = {TAG_PASS: "透", TAG_RANGE: "范", TAG_ENRICH: "补", TAG_AGG: "聚",
                  TAG_DEDUP: "去", TAG_UNION: "并", TAG_VIEW: "视", TAG_EXCHANGE: "换"}


def _skeleton(real: list[dict]) -> str:
    """纵向骨架签名：按执行序排的加工规则变换标签，连续同名折叠成「名×n」。"""
    labels = []
    for st in real:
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


def _group_writers(table: str, writers: list, deletes: list) -> dict:
    """一个共写组（多条加工规则写同一目标）的形态：写入方式组合、来源关系、是否配删数规则。"""
    writers = sorted(writers, key=lambda w: (w["exec_sequence"], w["rule_code"]))
    fams = [w["write_family"] for w in writers]
    sets = [set(w["source_tables"]) for w in writers]
    if any(not s for s in sets):
        relation = REL_UNKNOWN
    elif all(not (sets[a] & sets[b]) for a in range(len(sets)) for b in range(a + 1, len(sets))):
        relation = REL_DISJOINT
    else:
        relation = REL_OVERLAP
    first_seq = writers[0]["exec_sequence"]
    return {
        "n_writers": len(writers),
        "combo": _compress_families(fams),
        "families": fams,
        "source_relation": relation,
        "self_ref": any(w["self_reference"] for w in writers),
        "has_delete_rule": any(_norm_table(d["target_table_full"]) == table and d["exec_sequence"] <= first_seq
                               for d in deletes),
    }


def _protections(groups: list, has_delete_before_write: bool) -> list:
    """多条加工规则共写的重跑保护：清空/独立删数规则/先删后写依赖/合并/分区/自引用去重。"""
    prot = {PROT_DELETE_BEFORE_WRITE} if has_delete_before_write else set()
    for g in groups:
        fams = g["families"]
        if all(f == "合并写" for f in fams):
            prot.add(PROT_ALL_MERGE)
        if all(f == "分区覆写" for f in fams):
            prot.add(PROT_ALL_PARTITION)
        if g["self_ref"]:
            prot.add(PROT_SELF_REF)
        if fams[0] in ("清空重写", "先删后写"):
            prot.add(PROT_FIRST_TRUNCATE)
        if g["has_delete_rule"]:
            prot.add(PROT_DELETE_RULE)
    return [p for p in PROTECTIONS if p in prot]


def _sort_steps(steps: list[dict]) -> list[dict]:
    return sorted(steps, key=lambda s: (s["exec_sequence"], s["rule_code"], s["step_id"]))


def _layer_of(target_table: str) -> str:
    prefix = _short_table(target_table).split("_", 1)[0]
    return prefix if prefix in LAYER_WHITELIST else (LAYER_OTHER if prefix else LAYER_UNKNOWN)


# ── 逐资产 ─────────────────────────────────────────────────────────────────────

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
        st["unclassified"] = (st["rule_kind"] == RULE_KIND_SELECT and not st["is_view_step"]
                              and any(sm.counts[p] for p in CORE_PATHS))
        local.merge(sm)
        steps.append(st)
    steps = _sort_steps(steps)
    sel = [i for i, st in enumerate(steps) if st["rule_kind"] == RULE_KIND_SELECT and not st["is_view_step"]]
    sel_set = set(sel)

    cols: Counter = Counter()
    for fld in local.list(field_map, "fields", "field_mappings.fields"):
        if isinstance(fld, dict):
            cols[_s(fld.get("rule_code"))] += 1
    parse_err = {_s(i.get("rule_code")) for i in local.list(quality, "issues", "quality.issues")
                 if isinstance(i, dict) and _s(i.get("category")) == "parse_error"}
    self_ref_steps = {_s(sr.get("step")) for sr in local.list(topo, "self_references", "topology.self_references")
                      if isinstance(sr, dict)}

    # 加工规则之间的读写关系：读到自己写的目标=自引用；读到别的规则写的表=读兄弟
    writers: dict = defaultdict(list)
    for i in sel:
        writers[_norm_table(steps[i]["target_table_full"])].append(i)
    all_reads: set = set()
    for i, st in enumerate(steps):
        own = _norm_table(st["target_table_full"])
        sibs, srcs = set(), set()
        self_ref = st["step_id"] in self_ref_steps
        for n in st.pop("_read_tables"):
            all_reads.add(n)
            if n == own:
                self_ref = True
                continue
            srcs.add(n)
            if i in sel_set:
                sibs.update(j for j in writers.get(n, []) if j != i)
        st["reads_sibling"] = sorted(sibs)
        st["source_tables"] = sorted(srcs)
        st["self_reference"] = self_ref
        st["n_output_cols"] = cols.get(st["rule_code"], 0)
        st["parse_error"] = st["rule_code"] in parse_err
    consumers: dict = defaultdict(list)
    for i in sel:
        for j in steps[i]["reads_sibling"]:
            consumers[j].append(i)
    for i, st in enumerate(steps):
        st["consumers"] = sorted(consumers.get(i, [])) if i in sel_set else []
        if i not in sel_set:
            st.update(transform_tags=[], purity=0, role_tags=[])
    _tag_steps(steps, sel)
    _tag_roles(steps, sel)

    real = [steps[i] for i in sel]
    deletes = [st for st in steps if st["rule_kind"] == RULE_KIND_DELETE]
    kinds: Counter = Counter()
    for i, st in enumerate(steps):
        if i not in sel_set:
            kinds[VIEW_LABEL if st["is_view_step"] else st["rule_type_label"]] += 1
    finals = [st for st in real if ROLE_FINAL in st["role_tags"]]
    targets = sorted({_norm_table(st["target_table_full"]) for st in finals if st["target_table_full"]})
    strategy = _s(local.dict(meta, "load_strategy", "meta.load_strategy").get("strategy"))
    months = sorted({m for st in steps for m in st.pop("_comment_months")})

    groups: dict = defaultdict(list)
    for st in real:
        if st["target_table_full"]:
            groups[_norm_table(st["target_table_full"])].append(st)
    multi_write = [_group_writers(k, v, deletes) for k, v in groups.items() if len(v) > 1]
    asset_tables = set(groups)
    has_dbw = any(_s(d.get("type")) == "delete_before_write"
                  for d in local.list(topo, "data_dependencies", "topology.data_dependencies")
                  if isinstance(d, dict))

    record = {
        "asset": asset,
        "n_rules": len(real),
        "rule_kinds": dict(kinds.most_common()),
        "n_final_targets": len(targets),
        "layer": _layer_of(targets[0]) if targets else LAYER_UNKNOWN,
        "strategy": STRATEGY_LABEL.get(strategy, STRATEGY_UNKNOWN),
        "patterns": sorted({_s(p.get("label")) for p in local.list(meta, "patterns", "meta.patterns")
                            if isinstance(p, dict) and _s(p.get("label"))}),
        "complexity": {k: v for k, v in local.dict(quality, "complexity_metrics", "quality.complexity_metrics").items()
                       if isinstance(v, (int, float)) and not isinstance(v, bool)},
        "n_multi_write_tables": len(multi_write),
        "multi_write": multi_write,
        "source_disjoint_write": any(g["source_relation"] == REL_DISJOINT for g in multi_write),
        "n_delete_rules": len(deletes),
        "n_align_steps": sum(1 for st in real if ROLE_ALIGN in st["role_tags"]),
        "has_union_step": any(st["n_union_branches"] >= 2 for st in real),
        "protections": _protections(multi_write, has_dbw),
        "bucketed": any(st["bucket_predicates"] > 0 for st in real),
        "partitioned": strategy == "partition" or any(st["write_family"] == "分区覆写" for st in real),
        "n_self_refs": sum(1 for st in real if st["self_reference"]),
        "multi_scenario": any(bool(sc.get("is_multi_scenario"))
                              for sc in local.list(topo, "scenarios", "topology.scenarios") if isinstance(sc, dict)),
        "comment_month_min": months[0] if months else None,
        "comment_month_max": months[-1] if months else None,
        "skeleton": _skeleton(real),
        "n_source_tables": len(all_reads - asset_tables),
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
