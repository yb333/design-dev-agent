"""存量设计蒸馏·入口。

前置：先用逆向 skill 把存量解析成知识草案（每个资产一个文件夹，里面有 knowledge_draft.json）；
本工具不解析制品。用法（内网）：
    python distill.py census --root <逆向产出根目录> [--out <输出目录>]
    python distill.py <逆向产出根目录>            （等同 census --root；--out 缺省=同级的 <根目录名>_distill）
    python distill.py show --root <逆向产出根目录> --asset <资产目录名> --rule <规则号>

census 的产物：
    card.md、profile.json   可出网——只有代号和数字，已过标识符泄漏扫描
    _internal/              仅内网——含资产名、表名、规则特征、残差清单、运行日志

退出码：0 完成；2 参数或目录错误、零可用草稿；1 卡片泄漏扫描未过（文件已落盘，标不可出网）。
stdout 只出结论行，细节都在产物里。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import distill_features as F
import distill_report as R

LEAK_HEADER = "> 不可出网：标识符泄漏扫描未通过，明细见 _internal/run_log.txt\n\n"


def _dump(path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_internal(internal, assets, bad, problems, log) -> None:
    internal.mkdir(parents=True, exist_ok=True)
    with open(internal / "rule_features.jsonl", "w", encoding="utf-8") as fh:
        for a in assets:
            for st in a["steps"]:
                fh.write(json.dumps({"asset": a["asset"], **st}, ensure_ascii=False) + "\n")
    with open(internal / "asset_features.jsonl", "w", encoding="utf-8") as fh:
        for a in assets:
            fh.write(json.dumps({k: v for k, v in a.items() if k != "steps"}, ensure_ascii=False) + "\n")
    _dump(internal / "signatures.json", [
        {k: a[k] for k in ("asset", "layer", "strategy", "n_rules", "skeleton", "n_multi_write_tables",
                           "multi_write", "source_disjoint_write", "n_delete_rules", "n_align_steps",
                           "protections", "bucketed", "partitioned")}
        for a in sorted(assets, key=lambda a: (a["layer"], a["strategy"], a["skeleton"], a["asset"]))])

    lines = ["# 残差与坏草稿（仅内网，含名称）", "", "## 坏草稿", ""]
    lines += [f"- {b['asset']}：{b['reason']}" for b in bad] or ["- 无"]
    lines += ["", "## 无法归类的步骤（核心键缺失，看是不是知识草案换了字段）", ""]
    lines += [f"- {a['asset']} / {st['rule_code']}" for a in assets for st in a["steps"] if st["unclassified"]] or ["- 无"]
    lines += ["", "## 写入方式未映射的步骤（平台删除模式码不在词表里）", ""]
    lines += [f"- {a['asset']} / {st['rule_code']} / {st['write_family']}"
              for a in assets for st in a["steps"] if st["write_family"] == F.WRITE_UNMAPPED] or ["- 无"]
    lines += ["", "## 时间性未知的资产", ""]
    lines += [f"- {a['asset']}" for a in assets if a["strategy"] == F.STRATEGY_UNKNOWN] or ["- 无"]
    lines += ["", "## 带分桶谓词的步骤", ""]
    lines += [f"- {a['asset']} / {st['rule_code']} / {st['bucket_predicates']}"
              for a in assets for st in a["steps"] if st["bucket_predicates"]] or ["- 无"]
    (internal / "residue.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (internal / "run_log.txt").write_text("\n".join(log + problems) + "\n", encoding="utf-8")


def _no_draft_hint(root: Path) -> str:
    """没找到知识草案时说清下一步：指到制品包目录和没跑逆向是两种不同的错。"""
    xlsx_here = any(p.is_file() and p.suffix.lower() == ".xlsx" for p in root.iterdir())
    xlsx_below = any(p.is_file() and p.suffix.lower() == ".xlsx"
                     for child in root.iterdir() if child.is_dir() for p in child.iterdir())
    if xlsx_here or xlsx_below:
        return "这个目录里放的是制品包，不是逆向产出——先用逆向 skill 解析出知识草案，再把它的产出根目录传进来"
    return "先用逆向 skill 把存量解析成知识草案（每个资产一个文件夹，里面有 knowledge_draft.json），再把产出根目录传进来"


def cmd_census(argv=None) -> int:
    ap = argparse.ArgumentParser(description="存量设计蒸馏：读一批逆向知识草案，出设计概况卡片")
    ap.add_argument("--root", required=True, help="逆向产出根目录（每个资产的直接子目录里有 knowledge_draft.json）")
    ap.add_argument("--out", default="", help="输出目录（缺省=根目录同级的 <根目录名>_distill）")
    args = ap.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out) if args.out else root.parent / f"{root.name}_distill"
    log = [f"根目录：{root}"]
    if not root.is_dir():
        print(f"[错误] 根目录不存在：{root}", file=sys.stderr)
        return 2
    items = F.discover_drafts(root)
    log.append(f"发现草稿：{len(items)}")
    if not items:
        hint = _no_draft_hint(root)
        _write_internal(out / "_internal", [], [], [hint], log)
        print(f"[错误] {hint}", file=sys.stderr)
        return 2

    assets, bad, miss, versions = F.extract_all(items)
    log.append(f"可用：{len(assets)}  坏草稿：{len(bad)}")
    if not assets:
        _write_internal(out / "_internal", [], bad, ["零可用草稿"], log)
        print("[错误] 零可用草稿，原因见 _internal/residue.md", file=sys.stderr)
        return 2

    profile = R.build_profile(assets, bad, miss, versions)
    card = R.render_card(profile)
    problems = R.leak_scan(card) + R.leak_scan(json.dumps(profile, ensure_ascii=False))
    _write_internal(out / "_internal", assets, bad, ["泄漏扫描：" + p for p in problems], log)

    (out / "card.md").write_text((LEAK_HEADER if problems else "") + card, encoding="utf-8")
    _dump(out / "profile.json", profile)

    real = sum(a["n_rules"] for a in assets)
    resid = profile["残差"]
    print(f"资产 {len(assets)}，加工规则 {real}，坏草稿 {len(bad)}，"
          f"无法归类的加工规则 {R.pct_text(profile['样本与覆盖']['无法归类的加工规则占比'])}，"
          f"时间性未知资产 {R.pct_text(resid['时间性未知的资产占比'])}")
    print(f"卡片：{out / 'card.md'}（{'不可出网' if problems else '已过泄漏扫描，可出网'}）")
    print(f"仅内网：{out / '_internal'}（含资产名、表名、残差清单）")
    return 1 if problems else 0


def cmd_show(argv=None) -> int:
    ap = argparse.ArgumentParser(description="内网查看一条规则的原文与归类结果（含名称，勿拍照）")
    ap.add_argument("--root", required=True, help="逆向产出根目录")
    ap.add_argument("--asset", required=True, help="资产目录名")
    ap.add_argument("--rule", required=True, help="规则号，如 R0001")
    args = ap.parse_args(argv)
    path = Path(args.root) / args.asset / F.DRAFT_NAME
    if not path.is_file():
        print(f"[错误] 找不到 {path}", file=sys.stderr)
        return 2
    draft, reason = F.load_draft(path)
    if draft is None:
        print(f"[错误] {reason}", file=sys.stderr)
        return 2
    rec = F.extract_asset(draft, args.asset, F.Miss())
    hits = [st for st in rec["steps"] if st["rule_code"] == args.rule.strip()]
    if not hits:
        print(f"[错误] 该资产下没有规则 {args.rule}", file=sys.stderr)
        return 2
    print("=== 仅内网查看，含表名与 SQL 原文，勿拍照 ===")
    for st in hits:
        print(f"[{st['rule_code']}] 目标={st['target_table_full'] or '?'} 写入={st['write_family']} "
              f"执行序={st['exec_sequence']} 解析失败={'是' if st['parse_error'] else '否'}")
        print(f"  变换标签={st['transform_tags']} 纯度={st['purity']} 角色={st['role_tags']} "
              f"读兄弟={[rec['steps'][j]['rule_code'] for j in st['reads_sibling']]} "
              f"被消费={[rec['steps'][j]['rule_code'] for j in st['consumers']]}")
        print(f"  规模：关联 {st['n_joins']} 表引用 {st['n_from_items']} 合并分支 {st['n_union_branches']} "
              f"公用表表达式 {st['n_ctes']} 子查询 {st['n_subqueries']} 输出列 {st['n_output_cols']} "
              f"参数={st['param_classes']} 分桶谓词 {st['bucket_predicates']}")
        print(f"  形态：步骤级分组={'是' if st['has_group_by'] else '否'} "
              f"表达式内聚合={'是' if st['cte_has_agg'] else '否'} 去重={'是' if st['dedupe'] else '否'} "
              f"聚合形态={st.get('agg_form', '—')}")
    for f in draft["data_flow"]["steps"]:
        if isinstance(f, dict) and str(f.get("rule_code", "")).strip() == args.rule.strip():
            print("--- 原文 ---")
            print(f.get("raw_sql") or "")
    return 0


USAGE = ("用法：\n"
         "  python distill.py census --root <逆向产出根目录> [--out <输出目录>]\n"
         "  python distill.py <逆向产出根目录>            （等同 census --root）\n"
         "  python distill.py show --root <逆向产出根目录> --asset <资产目录名> --rule <规则号>")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 0 if argv else 2
    if argv[0] == "census":
        return cmd_census(argv[1:])
    if argv[0] == "show":
        return cmd_show(argv[1:])
    if not argv[0].startswith("-"):   # 简写：<根目录> [census 的其他参数]
        return cmd_census(["--root", argv[0]] + argv[1:])
    print(f"[错误] 不认识的参数：{argv[0]}\n{USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
