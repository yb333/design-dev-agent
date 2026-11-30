"""存量设计蒸馏·资产卡：模板、校验、渲染、遮名。

卡是阅读员（AI）读完一个资产后写的结构化结论，六个字段：
    summary    一句话：这个资产是做什么的
    scenarios  加工场景词及依据
    steps      步骤表：每步做了什么、为什么单独成一步、证据位置
    split      拆的深度（闭集）及说明
    techniques 特殊技法
    unclear    说不清的地方
试点期场景与理由都是自由文字，不预设码表。能数的只有拆的深度和步骤数，它们由脚本校验。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import distill_model as M

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = SKILL_DIR / "assets" / "asset-card-template.json"
SCHEMA_VERSION = "0.1"
REQUIRED_KEYS = ("schema_version", "asset", "summary", "scenarios", "steps", "split", "techniques", "unclear")
DEPTHS = (M.DEPTH_TABLE, M.DEPTH_CTE, M.DEPTH_NONE)
MIN_LEN = {"summary": 8, "action": 6, "why": 8, "note": 6, "evidence": 4}

_PLACEHOLDER_RE = re.compile(r"^\s*<.*>\s*$", re.S)
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_$#]*(?:\.[A-Za-z_][A-Za-z0-9_$#]*)*")
_CODE_RE = re.compile(r"^(?:R\d+|step_\d+)$", re.I)
# 遮名时保留的通用英文词：SQL 关键字与常见函数、单字母别名、规则号
KEEP_WORDS = frozenset("""
SELECT FROM WHERE AND OR NOT NULL AS ON JOIN LEFT RIGHT INNER FULL OUTER CROSS GROUP BY HAVING ORDER
UNION ALL DISTINCT CASE WHEN THEN ELSE END WITH OVER PARTITION ROW_NUMBER RANK DENSE_RANK LAG LEAD
COUNT SUM AVG MIN MAX COALESCE NVL NVL2 DECODE SUBSTR SUBSTRB CAST TRUNC TO_CHAR TO_DATE TO_NUMBER
SYSDATE NOW MERGE INTO UPDATE DELETE INSERT TRUNCATE TABLE VIEW CREATE ALTER DROP EXCHANGE REPLACE
EXISTS IN IS LIKE BETWEEN ROWS RANGE UNBOUNDED PRECEDING FOLLOWING ASC DESC LIMIT OFFSET DUAL VALUES
USING FIRST LAST NATURAL APPLY LATERAL ANY SOME EVERY PIVOT UNPIVOT ARRAY EXPLODE
VARCHAR VARCHAR2 NVARCHAR NVARCHAR2 CHAR NUMBER NUMERIC DECIMAL INTEGER INT BIGINT FLOAT DOUBLE
DATE TIMESTAMP DATETIME BOOLEAN TRUE FALSE NONE
LISTAGG STRING_AGG CONCAT UPPER LOWER TRIM LENGTH REPLACE ROUND CEIL FLOOR ABS IF IFNULL NULLIF
EXTRACT ADD_MONTHS MONTHS_BETWEEN LAST_DAY DATE_FORMAT DATEDIFF DATE_ADD REGEXP_SUBSTR INSTR
GREATEST LEAST MEDIAN RAND RANDOM SEQUENCE NEXTVAL
SQL JSON UTF CTE TMP
""".split())


def _text(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def _str_list(v: Any, name: str, errs: list[str]) -> list[str]:
    if not isinstance(v, list):
        errs.append(f"{name} 必须是数组")
        return []
    out = []
    for i, x in enumerate(v):
        t = _text(x)
        if not t:
            errs.append(f"{name}[{i}] 必须是非空字符串")
        else:
            out.append(t)
    return out


def load_card(path: Path) -> tuple[dict | None, str]:
    """读一张卡。返回 (卡, 坏原因)；坏原因非空即不可用。"""
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return None, "卡片不是 UTF-8 编码（用写文件工具重新写，不要用会转码的命令）"
    except OSError as e:
        return None, f"读卡片失败：{e.__class__.__name__}"
    try:
        doc = json.loads(raw)
    except ValueError as e:
        return None, f"卡片不是合法 JSON：第 {getattr(e, 'lineno', '?')} 行 {getattr(e, 'msg', e)}"
    if not isinstance(doc, dict):
        return None, "卡片顶层必须是 JSON 对象"
    return doc, ""


def check_card(card: Any, model: dict) -> list[str]:
    """卡 × 资产模型的结构校验。返回问题清单，空=通过。每条问题带字段位置。"""
    if not isinstance(card, dict):
        return ["卡片顶层必须是 JSON 对象"]
    errs: list[str] = []
    for k in REQUIRED_KEYS:
        if k not in card:
            errs.append(f"缺字段 {k}")
    all_codes = [c for c in model["all_codes"] if c]

    def codes_in(text: str) -> list[str]:
        low = text.lower()
        return [c for c in all_codes if c.lower() in low]

    def field_text(container: dict, key: str, where: str, min_len: int) -> str:
        t = _text(container.get(key))
        if not isinstance(container.get(key), str):
            errs.append(f"{where}.{key} 必须是字符串")
        elif not t:
            errs.append(f"{where}.{key} 不能为空")
        elif _PLACEHOLDER_RE.match(t):
            errs.append(f"{where}.{key} 还是模板占位符，没有替换成内容")
        elif len(t) < min_len:
            errs.append(f"{where}.{key} 太短（至少 {min_len} 个字）")
        return t

    asset = _text(card.get("asset"))
    if asset != model["asset"]:
        errs.append(f"asset 必须是资产目录名 {model['asset']}（现在写的是“{asset or '空'}”）")
    if card.get("schema_version") != SCHEMA_VERSION:
        errs.append(f'schema_version 必须是 "{SCHEMA_VERSION}"')

    field_text(card, "summary", "卡片", MIN_LEN["summary"])

    if not isinstance(card.get("scenarios"), list):
        errs.append("scenarios 必须是数组")
    elif not card["scenarios"]:
        errs.append("scenarios 不能为空：至少写一个场景词")
    for i, sc in enumerate(card.get("scenarios") if isinstance(card.get("scenarios"), list) else []):
        where = f"scenarios[{i}]"
        if not isinstance(sc, dict):
            errs.append(f"{where} 必须是对象")
            continue
        field_text(sc, "label", where, 1)
        ev = field_text(sc, "evidence", where, MIN_LEN["evidence"])
        if ev and all_codes and not codes_in(ev):
            errs.append(f"{where}.evidence 要写明规则号（如 {all_codes[0]}）")

    covered: set[str] = set()
    steps = card.get("steps")
    if not isinstance(steps, list):
        errs.append("steps 必须是数组")
    for i, st in enumerate(steps if isinstance(steps, list) else []):
        where = f"steps[{i}]"
        if not isinstance(st, dict):
            errs.append(f"{where} 必须是对象")
            continue
        codes = _str_list(st.get("rules"), f"{where}.rules", errs)
        if not codes and model["select_codes"]:
            errs.append(f"{where}.rules 至少写一个规则号")
        for c in codes:
            if c not in model["all_codes"]:
                errs.append(f"{where}.rules 里的 {c} 不是这个资产的规则")
        covered.update(codes)
        field_text(st, "action", where, MIN_LEN["action"])
        field_text(st, "why", where, MIN_LEN["why"])
        evs = _str_list(st.get("evidence"), f"{where}.evidence", errs)
        if not evs:
            errs.append(f"{where}.evidence 不能为空：理由必须带证据位置")
        for ev in evs:
            if all_codes and not codes_in(ev):
                errs.append(f"{where}.evidence“{ev[:30]}”没有规则号：证据位置=规则号＋结构位置")
    if isinstance(steps, list):
        missing = [c for c in model["select_codes"] if c not in covered]
        if missing:
            errs.append("这些加工规则没出现在任何步骤里：" + "、".join(missing))

    split = card.get("split")
    n_select = len(model["select_codes"])
    n_ctes = sum(len(model["by_code"][c]["ctes"]) for c in model["select_codes"])
    if not isinstance(split, dict):
        errs.append("split 必须是对象")
    else:
        depth = _text(split.get("depth"))
        if depth not in DEPTHS:
            errs.append("split.depth 只能是 " + " / ".join(DEPTHS))
        elif depth == M.DEPTH_TABLE and n_select < 2:
            errs.append(f"split.depth 写了 {M.DEPTH_TABLE}，但本资产只有 {n_select} 条加工规则、没有落中间表——应写 "
                        f"{M.DEPTH_CTE if n_ctes else M.DEPTH_NONE}")
        elif depth == M.DEPTH_CTE and n_select > 1:
            errs.append(f"split.depth 写了 {M.DEPTH_CTE}，但本资产有 {n_select} 条加工规则——多条规则就是 {M.DEPTH_TABLE}")
        elif depth == M.DEPTH_CTE and not n_ctes:
            errs.append(f"split.depth 写了 {M.DEPTH_CTE}，但加工规则里没有公用表表达式——应写 {M.DEPTH_NONE}")
        elif depth == M.DEPTH_NONE and n_select > 1:
            errs.append(f"split.depth 写了 {M.DEPTH_NONE}，但本资产有 {n_select} 条加工规则——应写 {M.DEPTH_TABLE}")
        field_text(split, "note", "split", MIN_LEN["note"])

    for key in ("techniques", "unclear"):
        _str_list(card.get(key), key, errs)
    return errs


def stub_card(model: dict) -> dict:
    """能通过校验的占位卡——只给冒烟和测试用，不是阅读结果。"""
    rules = model["select_codes"]
    if len(rules) > 1:
        depth = M.DEPTH_TABLE
    elif any(model["by_code"][c]["ctes"] for c in rules):
        depth = M.DEPTH_CTE
    else:
        depth = M.DEPTH_NONE
    return {
        "schema_version": SCHEMA_VERSION,
        "asset": model["asset"],
        "summary": "占位卡：只用于冒烟测试，不是阅读结果",
        "scenarios": [{"label": "占位", "evidence": f"依据 {rules[0]}"}] if rules else
                     [{"label": "无加工规则", "evidence": "该资产没有取数类规则"}],
        "steps": [{"rules": [c], "action": "占位：这一步做了什么", "why": "占位：为什么单独成一步",
                   "evidence": [f"{c} 的结构"]} for c in rules],
        "split": {"depth": depth, "note": "占位：拆的深度的说明"},
        "techniques": [],
        "unclear": ["占位卡，不是阅读结果"],
    }


def render(card: Any) -> str:
    """卡 → 人读的文本。"""
    if not isinstance(card, dict):
        return "（卡片不是 JSON 对象）"

    def items(key: str) -> list:
        return [x for x in card.get(key) if isinstance(x, dict)] if isinstance(card.get(key), list) else []

    def joined(key: str) -> str:
        vals = card.get(key) if isinstance(card.get(key), list) else []
        return "；".join(str(v) for v in vals if _text(v)) or "无"

    L = [f"# {_text(card.get('asset')) or '—'}", "", f"一句话：{_text(card.get('summary')) or '—'}", ""]
    L.append("场景：" + ("；".join(f"{_text(s.get('label'))}（依据：{_text(s.get('evidence'))}）"
                                  for s in items("scenarios")) or "—"))
    L += ["", "步骤："]
    for i, st in enumerate(items("steps"), 1):
        rules = st.get("rules") if isinstance(st.get("rules"), list) else []
        L.append(f"{i}. [{'、'.join(str(r) for r in rules)}] {_text(st.get('action')) or '—'}")
        L.append(f"   为什么：{_text(st.get('why')) or '—'}")
        evs = st.get("evidence") if isinstance(st.get("evidence"), list) else []
        L.append(f"   证据：{'；'.join(str(e) for e in evs) or '—'}")
    if not items("steps"):
        L.append("（无）")
    split = card.get("split") if isinstance(card.get("split"), dict) else {}
    depth = _text(split.get("depth"))
    label = M.DEPTH_LABEL.get(depth, depth) or "—"
    note = _text(split.get("note"))
    L += ["", f"拆的深度：{label}" + (f"｜{note}" if note else "")]
    for key, title in (("techniques", "特殊技法"), ("unclear", "说不清")):
        L += ["", f"{title}：{joined(key)}"]
    return "\n".join(L)


def _keep(tok: str) -> bool:
    return len(tok) == 1 or bool(_CODE_RE.match(tok)) or tok.upper() in KEEP_WORDS


def mask_text(text: str) -> str:
    """把英文标识符（表名、字段名、别名等）换成 名1、名2…；同一名在同一份文本里代号不变。
    SQL 关键字、常见函数、单字母、规则号保留。中文不动——业务词要靠人眼过。"""
    mapping: dict[str, str] = {}

    def rep(m: "re.Match[str]") -> str:
        tok = m.group(0)
        if "." not in tok and _keep(tok):
            return tok
        code = mapping.get(tok.lower())
        if code is None:
            code = f"名{len(mapping) + 1}"
            mapping[tok.lower()] = code
        return code

    return _IDENT_RE.sub(rep, text)


def ascii_leaks(text: str) -> list[str]:
    """文本里没被遮掉、也不在通用词表里的英文标识符。用于遮名后与 AI 小结的出网前检查。"""
    return sorted({t for t in _IDENT_RE.findall(text) if not _keep(t)})
