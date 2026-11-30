"""存量设计蒸馏·查询工具 peek：阅读员按需下钻一个资产，不读整份知识草案。

四种视图（先总后分）：
    overview  一屏总览：规则按执行序列表、规则之间怎么读写、跨资产事实、参数、注释日期、规模
    rule      一条规则：源表与关联、过滤分组、公用表表达式、原文（可分段）
    fields    目标字段：类型、加工方式、中文名、制品里写的加工逻辑（可检索）
    comments  变更注释
另有 guide / template（读法与卡片模板）、last-error（上次没通过校验的原因）。

超长内容不静默截断：只给一段，并提示怎么取下一段。输出纯文本，全确定性。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import distill_features as F
import distill_model as M

PAGE_LINES = 240       # 一次最多给的行数
ON_MAX = 160           # 关联条件的截断长度
CROSS_MAX = 40         # 跨资产事实最多列几行
SKILL_DIR = Path(__file__).resolve().parent.parent
GUIDE_PATH = SKILL_DIR / "references" / "reader-guide.md"
TEMPLATE_PATH = SKILL_DIR / "assets" / "asset-card-template.json"

_WITH_RE = re.compile(r"\s*(?:(?:/\*.*?\*/|--[^\n]*\n)\s*)*WITH\s+(?:RECURSIVE\s+)?", re.I | re.S)
_NAME_RE = re.compile(r'[\w$#]+|"[^"]+"')
_LINES_RE = re.compile(r"^\s*(\d+)\s*(?:-\s*(\d+))?\s*$")


# ── 分段 ───────────────────────────────────────────────────────────────────────

def slice_lines(text: str, spec: str = "") -> tuple[str, str]:
    """按行取一段。返回 (正文, 提示)。spec 形如 100-300 或 100；不给=从头取一页。"""
    all_lines = text.split("\n")
    total = len(all_lines)
    if spec:
        m = _LINES_RE.match(spec)
        if not m:
            raise ValueError("--lines 的格式是 起始-结束，如 100-300")
        a = max(1, int(m.group(1)))
        b = int(m.group(2)) if m.group(2) else a + PAGE_LINES - 1
        if b < a:
            raise ValueError("--lines 的结束行不能小于起始行")
    else:
        a, b = 1, PAGE_LINES
    b = min(b, total)
    body = "\n".join(all_lines[a - 1:b])
    if b < total:
        notice = f"【共 {total} 行，这里显示第 {a}–{b} 行；继续看加 --lines {b + 1}-{min(b + PAGE_LINES, total)}】"
    elif a > 1:
        notice = f"【共 {total} 行，这里显示第 {a}–{b} 行】"
    else:
        notice = ""
    return body, notice


def _skip_trivia(s: str, i: int) -> int:
    n = len(s)
    while i < n:
        if s[i].isspace():
            i += 1
        elif s.startswith("--", i):
            j = s.find("\n", i)
            i = n if j < 0 else j + 1
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            break
    return i


def _close_paren(s: str, i: int) -> int:
    """s[i] 是 '('，返回配对 ')' 的下一位；跳过字符串与注释。找不到返回 -1。"""
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "'":
            i += 1
            while i < n:
                if s[i] == "'":
                    if i + 1 < n and s[i + 1] == "'":
                        i += 2
                        continue
                    break
                i += 1
        elif c in ('"', "`"):
            i += 1
            while i < n and s[i] != c:
                i += 1
        elif s.startswith("--", i):
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def split_main(sql: str) -> tuple[str, str]:
    """WITH 子句与主查询分开，返回 (WITH 段, 主查询段)。认不出结构时返回 ("", sql)。

    认三种写法：名字 AS (…)、名字 (列清单) AS (…)、名字 (…)（省略 AS）。
    """
    m = _WITH_RE.match(sql)
    if not m:
        return "", sql
    n = len(sql)
    i = m.end()
    while True:
        i = _skip_trivia(sql, i)
        nm = _NAME_RE.match(sql, i)
        if not nm:
            return "", sql
        i = _skip_trivia(sql, nm.end())
        first = -1
        if i < n and sql[i] == "(":
            first = _close_paren(sql, i)
            if first < 0:
                return "", sql
            i = _skip_trivia(sql, first)
        am = re.match(r"AS\b", sql[i:], re.I)
        if am:
            i = _skip_trivia(sql, i + am.end())
            if i >= n or sql[i] != "(":
                return "", sql
            i = _close_paren(sql, i)
            if i < 0:
                return "", sql
            i = _skip_trivia(sql, i)
        elif first < 0:
            return "", sql          # 没有括号也没有 AS：不是公用表表达式
        if i < n and sql[i] == ",":
            i += 1
            continue
        break
    if i >= n:
        return "", sql
    return sql[:i].rstrip(), sql[i:].rstrip()


# ── 跨资产事实 ─────────────────────────────────────────────────────────────────

def load_index(out: Path) -> dict | None:
    p = Path(out) / "_internal" / "table_index.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cross_facts(m: dict, index: dict | None) -> tuple[list[str] | None, str]:
    """本资产读写的表在别的资产那里的使用情况。返回 (事实行, 口径说明)；索引缺失返回 (None, "")。"""
    if not index:
        return None, ""
    tables = index.get("tables") if isinstance(index, dict) else None
    if not isinstance(tables, dict):
        return None, ""
    me, writes = m["asset"], set(m["writes"])
    rows = []
    for t in sorted(set(m["reads"]) | writes):
        ent = tables.get(t)
        if not isinstance(ent, dict):
            continue
        readers = [a for a in ent.get("r", []) if a != me]
        writers = [a for a in ent.get("w", []) if a != me]
        if readers or writers:
            tag = "（本资产写）" if t in writes else ""
            rows.append((len(readers) + len(writers), t,
                         f"{t}{tag}：另被 {len(readers)} 个资产读、{len(writers)} 个资产写"))
    rows.sort(key=lambda x: (-x[0], x[1]))
    n_assets = (index.get("stamp") or {}).get("n", 0)
    return [r[2] for r in rows[:CROSS_MAX]], f"按全部 {n_assets} 个资产算"


# ── 视图 ───────────────────────────────────────────────────────────────────────

def _yn(b: Any) -> str:
    return "是" if b else "否"


def _rule_head(r: dict) -> str:
    name = f" 规则名={r['name']}" if r["name"] else ""
    return f"[{r['code']}] 序{r['seq']} {r['kind']}{name} 目标={r['target'] or '—'}"


def _rule_stats(r: dict) -> str:
    parts = []
    if r["kind"] == F.RULE_KIND_DELETE:
        parts.append("写入=删数")
    elif r["kind"] == F.RULE_KIND_EXCHANGE:
        parts.append("写入=分区交换" + (f"（临时表={r['exchange_temp']}）" if r["exchange_temp"] else ""))
    else:
        parts.append("写入=" + (r["write"] or "—") + (f"（{r['write_label']}）" if r["write_label"] else ""))
    if r["delete_condition"]:
        parts.append("删除条件=" + r["delete_condition"])
    if r["kind"] in (F.RULE_KIND_SELECT, M.VIEW_KIND):
        parts += [f"源表={len(r['sources'])}", f"关联={r['n_joins']}", f"合并分支={r['n_union']}",
                  f"公用表表达式={len(r['ctes'])}", f"分组={_yn(r['has_group_by'])}"]
        if r["sql"]:
            parts.append(f"行数={r['sql_lines']}")
        if r["parse_error"]:
            parts.append("逆向解析报错=是")
    if r["scenario"]:
        parts.append(f"场景={r['scenario']}")
    return " ".join(parts)


def relations(m: dict) -> list[str]:
    """规则之间怎么读写：读兄弟产出、先删后写、交换分区、自引用、删数规则与加工规则同目标。"""
    out, seen = [], set()
    target = m["target_by_code"]

    def add(line: str) -> None:
        if line not in seen:
            seen.add(line)
            out.append(line)

    for r in m["rules"]:
        for j in r["reads_sibling"]:
            add(f"{r['code']} 读 {j} 写的表 {target.get(j) or '—'}")
    for d in m["deps"]:
        a, b = d["from"], d["to"]
        if not a or not b:
            continue
        if d["type"] == "delete_before_write":
            add(f"{a}（删数）先删、{b} 后写：同一目标 {d['table'] or target.get(b) or '—'}")
        elif d["type"] == "exchange":
            add(f"{b} 把 {a} 写的临时表 {d['table'] or target.get(a) or '—'} 交换进 {target.get(b) or '—'}")
        else:
            add(f"{b} 读 {a} 写的表 {d['table'] or target.get(a) or '—'}")
    for r in m["rules"]:
        if r["self_ref"]:
            add(f"{r['code']} 读自己写的表（自引用）")
    for d in m["rules"]:
        if d["kind"] != F.RULE_KIND_DELETE or not d["target"]:
            continue
        for r in m["rules"]:
            if r["kind"] == F.RULE_KIND_SELECT and r["target"] == d["target"]:
                add(f"{d['code']}（删数）与 {r['code']} 写同一目标 {d['target']}")
    return out


def _param_line(m: dict) -> str:
    parts = []
    for r in m["rules"]:
        if r["params"]:
            names = "、".join(f"${{{p}}}（{F._param_class(p)}）" for p in r["params"])
            parts.append(f"{r['code']} 用 {names}")
    return "；".join(parts) if parts else "无"


def render_overview(m: dict, index: dict | None = None) -> str:
    rules = m["rules"]
    kinds = Counter(r["kind"] for r in rules)
    cross, cross_note = cross_facts(m, index)
    L = [f"=== 资产：{m['asset']} ===",
         f"目标表：{m['target_table'] or '—'}    表注释：{m['table_comment'] or '无'}"]
    strategy = m["strategy"] + (f"——{m['strategy_detail']}" if m["strategy_detail"] else "")
    L.append(f"加工方式（按写入方式判断）：{strategy}" + ("；全量+增量双链" if m["dual_chain"] else ""))
    L.append(f"规则共 {len(rules)} 条：" + ("、".join(f"{k} {v}" for k, v in kinds.most_common()) or "无"))
    sched = []
    for s in m["schedule"]:
        if s["rules"]:
            sched.append(f"序{s['sequence']}：" + "、".join(s["rules"]) + ("（并行）" if len(s["rules"]) > 1 else ""))
    if sched:
        L.append("调度顺序：" + "；".join(sched))
    scen = "、".join(s["name"] + (f"（分区 {s['partition']}）" if s["partition"] else "")
                     for s in m["scenarios"] if s["name"])
    if scen:
        L.append(f"场景分组：{scen}" + ("（多场景）" if m["multi_scenario"] else ""))
    L += ["", "规则清单（按执行顺序）："]
    for r in rules:
        L += [_rule_head(r), "      " + _rule_stats(r)]
    L += ["", "规则之间："] + (relations(m) or ["（无）"])
    descs = [f"- {r['code']}：{r['engine_desc']}" for r in rules if r["engine_desc"]]
    if descs:
        L += ["", "引擎概述（脚本按结构生成，供对照）："] + descs
    if cross is None:
        L += ["", "跨资产：未建立索引（单查时属正常；出卡时由 read 预先建好）"]
    else:
        L += ["", f"跨资产（{cross_note}）："] + (cross or ["（读写的表没有被别的资产读写）"])
    L += ["", f"参数：{_param_line(m)}"]
    if m["comment_months"]:
        L.append(f"注释里的日期：{min(m['comment_months'])}–{max(m['comment_months'])}（{len(m['comments'])} 条注释）")
    sqls = [r for r in rules if r["sql"]]
    if sqls:
        longest = max(sqls, key=lambda r: r["sql_lines"])
        L.append(f"规模：SQL 共 {sum(r['sql_lines'] for r in sqls)} 行；最长 {longest['code']}（{longest['sql_lines']} 行）")
    return "\n".join(L)


def _join_lines(r: dict) -> list[str]:
    if not r["joins"]:
        return [f"源表：{'、'.join(r['sources']) or '—'}"] if r["sources"] else []
    out = []
    for j in r["joins"]:
        jt = (j["join_type"] or "").upper().replace(" JOIN", "").strip()
        if jt in ("", "FROM"):
            out.append(f"- {j['alias']} {j['source_table']}（主表）")
            continue
        cond = j["join_condition"]
        if len(cond) > ON_MAX:
            cond = cond[:ON_MAX] + "…"
        real = j["real_join_type"].replace(" JOIN", "").strip() if j["real_join_type"] else ""
        label = real or jt
        out.append(f"- {j['alias']} {j['source_table']}（{label}）" + (f" ON {cond}" if cond else ""))
    return out


def _cte_lines(r: dict) -> list[str]:
    out = []
    for i, c in enumerate(r["ctes"], 1):
        facts = [f"源表 {len(c['sources'])}", "有聚合" if c["agg"] else "无聚合",
                 f"{c['sql'].count(chr(10)) + 1} 行" if c["sql"] else "无原文"]
        out.append(f"- 公用表表达式 {i}：{c['name'] or '（无名）'}（{'，'.join(facts)}）")
    return out


def render_rule(m: dict, code: str, part: str = "sql", lines: str = "") -> str:
    r = m["by_code"].get(code)
    if r is None:
        raise KeyError(f"该资产下没有规则 {code}")
    L = [f"=== [{r['code']}] {r['kind']}"
         + (f" 规则名={r['name']}" if r["name"] else "")
         + f" 序{r['seq']}"
         + (f" 场景={r['scenario']}" if r["scenario"] else "") + " ===",
         f"目标：{r['target'] or '—'}    " + _rule_stats(r)]
    if not r["sql"]:
        return "\n".join(L + ["（这条规则没有 SQL：是写入动作，条件见上）"])
    if part in ("sql", "main"):
        if r["engine_desc"]:
            L.append(f"引擎概述：{r['engine_desc']}")
        L += ["源表与关联："] + (_join_lines(r) or ["- （无）"])
        if r["where"]:
            L.append(f"过滤条件：{r['where']}")
        if r["group_by"]:
            L.append("分组：" + "、".join(r["group_by"]))
        if r["having"]:
            L.append(f"分组后过滤：{r['having']}")
    if r["ctes"] and part != "ctes":
        L += _cte_lines(r)
    if part == "ctes":
        blocks = []
        for i, c in enumerate(r["ctes"], 1):
            head = f"--- 公用表表达式 {i}：{c['name'] or '（无名）'}"
            if c["sources"]:
                head += f"（源表：{'、'.join(c['sources'])}）"
            blocks.append(head + " ---\n" + (c["sql"] or "（无原文）"))
        body, notice = slice_lines("\n\n".join(blocks), lines)
        return "\n".join(L + [notice, body] if notice else L + [body])
    if part == "main":
        _, main = split_main(r["sql"])
        title = "--- 主查询（不含公用表表达式的定义）---"
        if not main:
            main, title = r["sql"], "--- 原文（认不出主查询起点，给全文）---"
    else:
        main, title = r["sql"], "--- 原文 ---"
    body, notice = slice_lines(main, lines)
    return "\n".join(L + [title, notice, body] if notice else L + [title, body])


def _field_row(f: dict) -> str:
    return " | ".join([f["rule"], f["field"], f["type"] or "—", f["transform"] or "—",
                       f["comment"] or "—", f["expr"] or "—"])


def render_fields(m: dict, rule: str = "", find: str = "", lines: str = "") -> str:
    rows = [f for f in m["fields"]
            if (not rule or f["rule"] == rule) and (not find or find.lower() in _field_row(f).lower())]
    head = f"=== 字段：{m['asset']}" + (f" 规则 {rule}" if rule else "") + \
           (f" 检索“{find}”" if find else "") + f"（命中 {len(rows)} 行）==="
    if not rows:
        return head + "\n（没有命中）"
    body, notice = slice_lines("\n".join(_field_row(f) for f in rows), lines)
    cols = "规则 | 字段 | 类型 | 加工方式 | 中文名 | 制品里写的加工逻辑"
    return "\n".join([head, cols] + ([notice] if notice else []) + [body])


def render_comments(m: dict) -> str:
    if not m["comments"]:
        return f"=== 注释：{m['asset']} ===\n（代码里没有注释）"
    return "\n".join([f"=== 注释：{m['asset']}（共 {len(m['comments'])} 条）==="]
                     + [f"{c['rule']}:{c['line']}  {c['text']}" for c in m["comments"]])


def render_static(name: str) -> str:
    """读法（guide）与卡片模板（template）：阅读员只经脚本取，不依赖 skill 目录的读权限。"""
    path = {"guide": GUIDE_PATH, "template": TEMPLATE_PATH}[name]
    return path.read_text(encoding="utf-8").rstrip()
