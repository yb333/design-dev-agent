"""存量设计蒸馏·入口。

前置：先用逆向 skill 把存量解析成知识草案（每个资产一个文件夹，里面有 knowledge_draft.json）；
本工具不解析制品。

两步走：
  出卡   read      逐资产起阅读员（无界面 run），写资产卡；并发、进度、续跑都在脚本里
  归纳   digest / summarize   卡齐后：总表（可出网）、遮名卡片、AI 小结
阅读员与维护者共用的查询工具：peek / check / card / show。人手工入口：distill.bat 或 /distill。

    python distill.py --ask                                   菜单（distill.bat 调的就是它）
    python distill.py read --root <逆向产出根目录> [--out <输出目录>] [--jobs 10]
    python distill.py status | digest | mask | summarize --out <输出目录>
    python distill.py peek overview --out <输出目录> --asset <资产目录名>
    python distill.py check --out <输出目录> --asset <资产目录名>
    python distill.py census --root <逆向产出根目录> [--out <输出目录>]      （脚本统计版概况）
    python distill.py show --root <逆向产出根目录> --asset <资产目录名> --rule <规则号>

退出码：0 完成；2 参数或目录错误；1 有失败或出网检查未过；130 被中断（再跑一次接着来）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import distill_card as C
import distill_features as F
import distill_peek as P
import distill_read as RD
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


def cmd_census(argv=None) -> int:
    ap = argparse.ArgumentParser(description="存量设计蒸馏（脚本统计版）：读一批逆向知识草案，出设计概况卡片")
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
        hint = F.no_draft_hint(root)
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


def cmd_peek(argv=None) -> int:
    ap = argparse.ArgumentParser(description="查询工具：按需看一个资产的内容（含名称，仅内网）")
    ap.add_argument("view", choices=("overview", "rule", "fields", "comments", "guide", "template", "last-error"))
    ap.add_argument("--out", default="", help="输出目录（出卡时用的那个；给了就不必给 --root）")
    ap.add_argument("--root", default="", help="逆向产出根目录")
    ap.add_argument("--asset", default="", help="资产目录名")
    ap.add_argument("--rule", default="", help="规则号（rule 视图必给；fields 视图可选）")
    ap.add_argument("--part", default="sql", choices=("sql", "ctes", "main"), help="rule 视图看哪部分")
    ap.add_argument("--lines", default="", help="行范围，如 100-300；不给=从头取一页")
    ap.add_argument("--find", default="", help="fields 视图按关键词检索")
    args = ap.parse_args(argv)
    try:
        return _peek(args)
    except (RD.ParamError, ValueError, KeyError) as e:
        print(f"[错误] {str(e).strip(chr(34))}", file=sys.stderr)
        return 2


def _peek(args: argparse.Namespace) -> int:
    if args.view in ("guide", "template"):
        print(P.render_static(args.view))
        return 0
    root, _ = RD.resolve_root(args.out, args.root)
    if not args.asset:
        raise RD.ParamError("要给 --asset（资产目录名）")
    if args.view == "last-error":
        if not args.out:
            raise RD.ParamError("last-error 要给 --out（输出目录）")
        print(RD.last_error(args.out, args.asset) or "（没有：这是第一次尝试）")
        return 0
    model, reason = RD.load_model(root, args.asset)
    if model is None:
        raise RD.ParamError(f"{args.asset} 的逆向草稿不可用：{reason}")
    if args.view == "overview":
        text = P.render_overview(model, P.load_index(args.out) if args.out else None)
    elif args.view == "rule":
        if not args.rule.strip():
            raise RD.ParamError("rule 视图要给 --rule（规则号）")
        text = P.render_rule(model, args.rule.strip(), args.part, args.lines)
    elif args.view == "fields":
        text = P.render_fields(model, args.rule.strip(), args.find, args.lines)
    else:
        text = P.render_comments(model)
    print(text)
    return 0


def _need_asset_out(args: argparse.Namespace) -> None:
    if not args.out or not args.asset:
        raise RD.ParamError("要给 --out（输出目录）和 --asset（资产目录名）")


def cmd_check(argv=None) -> int:
    ap = argparse.ArgumentParser(description="校验一张资产卡（阅读员交卷前自己跑；调度器在进程退出后再跑一次）")
    ap.add_argument("--out", default="", help="输出目录")
    ap.add_argument("--root", default="", help="逆向产出根目录（可省，从输出目录的出卡记录里取）")
    ap.add_argument("--asset", default="", help="资产目录名")
    args = ap.parse_args(argv)
    try:
        _need_asset_out(args)
        root, _ = RD.resolve_root(args.out, args.root)
        ok, errs, _ = RD.check_asset(root, args.out, args.asset)
    except RD.ParamError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    if ok:
        print("通过")
        return 0
    print(f"没通过，{len(errs)} 个问题：")
    for i, e in enumerate(errs, 1):
        print(f"  {i}) {e}")
    return 1


def cmd_card(argv=None) -> int:
    ap = argparse.ArgumentParser(description="把一张资产卡渲染成可读文本（含名称，仅内网）")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--asset", required=True, help="资产目录名")
    args = ap.parse_args(argv)
    path = RD.card_path(args.out, args.asset)
    card, reason = C.load_card(path) if path.is_file() else (None, "卡片文件不存在")
    if card is None:
        print(f"[错误] {reason}", file=sys.stderr)
        return 2
    print(C.render(card))
    return 0


# ── 菜单（distill.bat 双击后的入口）────────────────────────────────────────────

def _ask(prompt: str, default: str = "") -> str:
    suffix = f"（回车={default}）" if default else ""
    try:
        ans = input(f"{prompt}{suffix}：").strip()
    except EOFError:
        raise RD.ParamError("读不到键盘输入——双击 distill.bat 运行，或直接用命令行参数")
    return ans or default


def _clean_path(text: str) -> Path:
    """容忍拖进窗口的路径：带引号、带尾随空格、带尾随斜杠。"""
    s = text.strip().strip('"').strip()
    if len(s) > 3:
        s = s.rstrip("\\/")
    return Path(s).expanduser()


def _ask_int(prompt: str, default: int) -> int:
    raw = _ask(prompt, str(default))
    if not raw.isdigit() or int(raw) < 1:
        raise RD.ParamError(f"这里要填一个正整数（现在是“{raw}”）")
    return int(raw)


def _ask_out(default: Path) -> Path:
    out = _clean_path(_ask("输出目录", str(default)))
    if " " in str(out):
        raise RD.ParamError("输出目录的路径里有空格，命令行参数传不了——换一个不带空格的目录")
    return out


def _ask_read() -> int:
    root = _clean_path(_ask("逆向产出根目录（每个资产的文件夹都放在它下面）"))
    if not root.name:
        raise RD.ParamError("必须填逆向产出根目录")
    out = _ask_out(root.parent / f"{root.name}_cards")
    prev = RD.load_session(out) or {}
    jobs = _ask_int("同时跑几个", int(prev.get("jobs") or RD.DEFAULT_JOBS))
    lst = _ask("只跑清单里的资产？填清单文件路径（一行一个资产文件夹名）", "")
    lst = str(_clean_path(lst)) if lst else ""
    limit = _ask("先试跑几个？填数字", "")
    if limit and (not limit.isdigit() or int(limit) < 1):
        raise RD.ParamError(f"试跑个数要填正整数（现在是“{limit}”）")
    run_args = _ask("启动器附加参数（如 --auto）", str(prev.get("run_args") or ""))
    runner = _ask("启动器", " ".join(prev.get("runner") or []) if isinstance(prev.get("runner"), list) else "")
    print(f"\n逆向产出：{root}\n输出目录：{out}\n同时跑 {jobs} 个"
          + (f"，清单 {lst}" if lst else "") + (f"，先试跑 {limit} 个" if limit else "")
          + (f"，附加参数 {run_args}" if run_args else "") + (f"，启动器 {runner}" if runner else ""))
    if _ask("开始？", "是") not in ("是", "y", "Y"):
        print("已取消。")
        return 0
    # 附加参数用等号连写：它本身以 -- 开头，分开写会被当成命令行参数
    args = ["--root", str(root), "--out", str(out), "--jobs", str(jobs), f"--run-args={run_args}"]
    if lst:
        args += ["--list", lst]
    if limit:
        args += ["--limit", limit]
    if runner:
        args += ["--runner", runner]
    return RD.cmd_read(args)


def _ask_out_dir() -> Path:
    out = _clean_path(_ask("输出目录（出卡时用的那个）"))
    if not out.name:
        raise RD.ParamError("必须填输出目录")
    return out


def cmd_ask() -> int:
    print("== 存量设计蒸馏 ==")
    print(" 1) 出资产卡：读逆向产出，逐资产写卡（可分多次跑完）")
    print(" 2) 出试点小结：卡齐后，出总表（可出网）、遮名卡片和 AI 小结")
    print(" 3) 看进度")
    try:
        choice = _ask("选", "1")
        if choice == "1":
            return _ask_read()
        if choice == "2":
            out = _ask_out_dir()
            other = _ask("第二遍阅读的输出目录（同批资产读了两遍时填，用来比对；回车=跳过）")
            code = RD.cmd_digest(["--out", str(out)] + (["--compare", other] if other else []))
            return max(code, RD.cmd_summarize(["--out", str(out)]))
        if choice == "3":
            return RD.cmd_status(["--out", str(_ask_out_dir())])
        raise RD.ParamError(f"没有选项 {choice}")
    except RD.ParamError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2


USAGE = ("用法：\n"
         "  python distill.py --ask                          菜单（distill.bat 调的就是它）\n"
         "  python distill.py read --root <逆向产出根目录> [--out <输出目录>] [--jobs 10] [--list 清单] [--limit N]\n"
         "  python distill.py status | digest | mask | summarize --out <输出目录>\n"
         "  python distill.py peek overview|rule|fields|comments --out <输出目录> --asset <资产目录名> [--rule R0001]\n"
         "  python distill.py check --out <输出目录> --asset <资产目录名>\n"
         "  python distill.py census --root <逆向产出根目录> [--out <输出目录>]\n"
         "  python distill.py <逆向产出根目录>            （等同 census --root）\n"
         "  python distill.py show --root <逆向产出根目录> --asset <资产目录名> --rule <规则号>")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 0 if argv else 2
    if argv[0] == "--ask":
        return cmd_ask()
    commands = {"census": cmd_census, "show": cmd_show, "peek": cmd_peek, "check": cmd_check, "card": cmd_card,
                "read": RD.cmd_read, "status": RD.cmd_status, "digest": RD.cmd_digest,
                "mask": RD.cmd_mask, "summarize": RD.cmd_summarize}
    if argv[0] in commands:
        return commands[argv[0]](argv[1:])
    if not argv[0].startswith("-"):   # 简写：<根目录> [census 的其他参数]
        return cmd_census(["--root", argv[0]] + argv[1:])
    print(f"[错误] 不认识的参数：{argv[0]}\n{USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
