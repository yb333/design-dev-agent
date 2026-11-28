"""dws-distill：存量设计蒸馏——特征提取、归类、分级、卡片、泄漏扫描、CLI 真跑。

夹具全部用 dict 构造（知识草案的最小形态），不连库。名称一律用明显的假名（zz_ 前缀、
"机密"字样），泄漏扫描的用例靠它们判定。
"""
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import distill as D
import distill_features as F
import distill_report as R

DISTILL = "skills/dws-distill/scripts/distill.py"


# ── 夹具工厂（知识草案最小形态，键名对齐逆向引擎序列化）────────────────────────

def _join(table, alias, jt="LEFT"):
    return {"source_table": table, "alias": alias, "join_type": jt, "join_condition": ""}


def _flow(rule_code, step_id, target, write_mode, joins=(), where="", group_by=(), raw_sql="",
          union=0, drop=(), blocks=None, ctes=(), join_paths=None):
    d = {
        "step_id": step_id, "rule_code": rule_code, "target_table": target, "write_mode": write_mode,
        "joins": list(joins), "where_clause": where, "group_by": list(group_by), "having_clause": "",
        "ctes": list(ctes), "cte_joins": [], "raw_sql": raw_sql or "SELECT 1 FROM ods.zz_src",
        "join_paths": join_paths or {},
        "union_branches": [{"branch_index": i, "source_tables": [], "columns": []} for i in range(union)],
        "data_blocks": blocks if blocks is not None else [{"type": "main", "children": []}],
    }
    for k in drop:
        d.pop(k)
    return d


def _topo(rule_code, step_id, target, seq, delete_mode, reads=(), rule_type=1, is_view=False):
    return {
        "step_id": step_id, "rule_code": rule_code, "rule_type": rule_type, "exec_sequence": seq,
        "target_schema": target.split(".")[0], "target_table": target.split(".")[-1],
        "target_table_full": target, "delete_mode": delete_mode, "delete_condition": "",
        "source_tables_from_sql": list(reads), "all_tables_from_sql": list(reads),
        "is_exchange": rule_type == 9, "exchange_temp_table": "", "is_view_step": is_view,
    }


def make_draft(flows, topos, strategy="full", version="1.0"):
    return {
        "meta": {
            "version": version, "total_rules": len(topos), "target_table": topos[-1]["target_table_full"],
            "load_strategy": {"strategy": strategy, "label": "", "detail": ""},
            "patterns": [{"label": "聚合汇总", "category": "transform", "detail": ""}],
            "table_comment": "机密表注释",
        },
        "topology": {
            "steps": topos, "data_dependencies": [], "self_references": [], "target_write_groups": [],
            "scenarios": [{"id": "scenario_1", "name": "机密场景名", "rule_codes": [t["rule_code"] for t in topos],
                           "is_multi_scenario": False}],
        },
        "data_flow": {"steps": flows, "tables": []},
        "quality": {"complexity_metrics": {"max_join_count": 3}, "issues": []},
        "field_mappings": {"fields": [{"rule_code": t["rule_code"], "target_field": "机密字段甲"} for t in topos]},
    }


def make_incremental():
    """取范围 → 聚合 → 补维装配（增量，合并写）。"""
    topos = [
        _topo("R0001", "step_1", "dws.dwb_zz_tmp1", 1, "1", reads=["ods.zz_src"]),
        _topo("R0002", "step_2", "dws.dwb_zz_tmp2", 2, "1", reads=["dws.dwb_zz_tmp1"]),
        _topo("R0003", "step_3", "dws.dwb_zz_target_f", 3, "6", reads=["dws.dwb_zz_tmp2", "ods.zz_dim_d"]),
    ]
    flows = [
        _flow("R0001", "step_1", "dws.dwb_zz_tmp1", "TRUNCATE + INSERT",
              where="zz_src.upd_dt >= '${P_START_DATE}' AND zz_src.upd_dt < '${P_END_DATE}'",
              raw_sql="SELECT a FROM ods.zz_src WHERE upd_dt >= '${P_START_DATE}'"),
        _flow("R0002", "step_2", "dws.dwb_zz_tmp2", "TRUNCATE + INSERT",
              group_by=[{"field": "cust_id", "alias": "t"}],
              raw_sql="SELECT t.cust_id, SUM(t.amt) AS s FROM dws.dwb_zz_tmp1 t GROUP BY t.cust_id"),
        _flow("R0003", "step_3", "dws.dwb_zz_target_f", "delete_mode=6", joins=[_join("ods.zz_dim_d", "d")]),
    ]
    return make_draft(flows, topos, strategy="incremental")


def make_staged_merge():
    """两个来源各自落表，再由一个步骤汇入。"""
    topos = [
        _topo("R0001", "step_1", "dws.dwb_zz_tmp_a", 1, "1", reads=["ods.zz_src_a"]),
        _topo("R0002", "step_2", "dws.dwb_zz_tmp_b", 1, "1", reads=["ods.zz_src_b"]),
        _topo("R0003", "step_3", "dws.dwb_zz_target_f", 2, "1", reads=["dws.dwb_zz_tmp_a", "dws.dwb_zz_tmp_b"]),
    ]
    flows = [
        _flow("R0001", "step_1", "dws.dwb_zz_tmp_a", "TRUNCATE + INSERT"),
        _flow("R0002", "step_2", "dws.dwb_zz_tmp_b", "TRUNCATE + INSERT"),
        _flow("R0003", "step_3", "dws.dwb_zz_target_f", "TRUNCATE + INSERT"),
    ]
    return make_draft(flows, topos, strategy="full")


def make_multi_write():
    """两条规则共写同一目标：首条清空重写，次条追加且带合并分支。"""
    topos = [
        _topo("R0001", "step_1", "dws.dwb_zz_target_f", 1, "1", reads=["ods.zz_src_a"]),
        _topo("R0002", "step_2", "dws.dwb_zz_target_f", 1, "2", reads=["ods.zz_src_b"]),
    ]
    flows = [
        _flow("R0001", "step_1", "dws.dwb_zz_target_f", "TRUNCATE + INSERT"),
        _flow("R0002", "step_2", "dws.dwb_zz_target_f", "APPEND", union=2),
    ]
    return make_draft(flows, topos, strategy="full")


# ── 特征与归类 ─────────────────────────────────────────────────────────────────

class TestFeatures:
    def test_incremental_three_step(self):
        miss = F.Miss()
        rec = F.extract_asset(make_incremental(), "zz_asset", miss)
        s = {st["rule_code"]: st for st in rec["steps"]}
        assert s["R0001"]["transform_tags"] == ["范围取数"]
        assert s["R0001"]["param_classes"] == {F.PARAM_TIME: 1}
        assert s["R0002"]["transform_tags"] == ["聚合"] and s["R0002"]["agg_form"] == F.AGG_FORM_STEP
        assert s["R0003"]["transform_tags"] == ["补全"]
        assert s["R0003"]["n_dim_joins"] == 1 and s["R0003"]["write_family"] == "合并写"
        assert s["R0003"]["role_tags"] == [F.ROLE_FINAL]
        assert s["R0001"]["role_tags"] == [F.ROLE_INTERMEDIATE]
        assert s["R0002"]["role_tags"] == [F.ROLE_INTERMEDIATE]
        assert rec["skeleton"] == "范·聚·补"
        assert rec["strategy"] == "增量" and rec["layer"] == "dwb"
        assert rec["n_source_tables"] == 2
        assert not miss.counts

    def test_staged_merge_marks_aligners(self):
        rec = F.extract_asset(make_staged_merge(), "zz_asset", F.Miss())
        s = {st["rule_code"]: st for st in rec["steps"]}
        assert s["R0001"]["role_tags"] == [F.ROLE_ALIGN, F.ROLE_INTERMEDIATE]
        assert s["R0002"]["role_tags"] == [F.ROLE_ALIGN, F.ROLE_INTERMEDIATE]
        assert s["R0003"]["role_tags"] == [F.ROLE_ASSEMBLE, F.ROLE_FINAL]
        assert rec["n_align_steps"] == 2 and R._is_multi_source(rec) and not rec["has_union_step"]
        assert rec["skeleton"] == "透×3"

    def test_multi_write_protection_and_union(self):
        rec = F.extract_asset(make_multi_write(), "zz_asset", F.Miss())
        s = {st["rule_code"]: st for st in rec["steps"]}
        assert s["R0001"]["write_family"] == "清空重写" and s["R0002"]["write_family"] == "追加"
        assert s["R0002"]["transform_tags"] == ["合并"]
        assert rec["n_multi_write_tables"] == 1 and rec["has_union_step"]
        assert "首写清空" in rec["protections"]

    def test_core_key_missing_is_unclassified(self):
        draft = make_incremental()
        draft["data_flow"]["steps"][0].pop("joins")
        miss = F.Miss()
        rec = F.extract_asset(draft, "zz_asset", miss)
        assert rec["steps"][0]["unclassified"] is True
        assert rec["steps"][1]["unclassified"] is False
        assert rec["skeleton"] == "？·聚·补"
        assert miss.counts["data_flow.steps[].joins"] == 1

    def test_cte_inline_aggregate_and_bucket_and_dates(self):
        topos = [_topo("R0001", "step_1", "dws.dwb_zz_target_f", 1, "1", reads=["ods.zz_src"])]
        flows = [_flow(
            "R0001", "step_1", "dws.dwb_zz_target_f", "TRUNCATE + INSERT",
            raw_sql="/* [202403 新增] 机密改动 */ SELECT 1 FROM ods.zz_src WHERE MOD(cust_id, 10) = ${P_BUCKET_NO} "
                    "-- 2023-11-05 上线\nUNION ALL SELECT 2 FROM ods.zz_src",
            union=2,
            ctes=[{"name": "zz_c", "fields": [{"expression": "SUM(x)", "transform_type": "aggregate"}],
                   "raw_sql": "SELECT SUM(x) FROM t", "where_clause": ""}],
            blocks=[{"type": "main", "children": [{"type": "subquery", "children": []}]}],
        )]
        rec = F.extract_asset(make_draft(flows, topos), "zz_asset", F.Miss())
        st = rec["steps"][0]
        assert st["bucket_predicates"] == 1 and rec["bucketed"]
        assert (rec["comment_month_min"], rec["comment_month_max"]) == (202311, 202403)
        assert st["cte_has_agg"] and st["cte_has_window"] is False
        assert st["n_subqueries"] == 1 and st["block_depth"] == 2
        assert "合并" in st["transform_tags"] and "聚合" in st["transform_tags"] and st["purity"] == 2

    def test_join_family_normalization(self):
        assert F._join_family("FROM", "") == "FROM"
        assert F._join_family("LEFT JOIN", "") == "LEFT"
        assert F._join_family("JOIN_SUBQUERY_INNER", "INNER JOIN") == "INNER"
        assert F._join_family("JOIN_SUBQUERY_INNER", "") == F.JOIN_SUBQUERY
        assert F._write_family(9, F.RULE_KIND_EXCHANGE, "1", "") == F.TAG_EXCHANGE
        assert F._write_family(1, F.RULE_KIND_SELECT, "99", "") == F.WRITE_UNMAPPED
        assert F._write_family(2, F.RULE_KIND_DELETE, "4", "DELETE") == F.FAMILY_DELETE
        assert F._rule_kind(2) == F.RULE_KIND_DELETE and F._rule_kind(14) == F.RULE_KIND_SELECT
        assert F._rule_kind(13) == F.RULE_KIND_OTHER and F._rule_kind(None) == F.RULE_KIND_SELECT

    def test_delete_rule_is_a_write_action_not_a_processing_rule(self):
        """删数规则没有加工：不计入规则数、不进归类，算作独立删数保护。"""
        topos = [
            _topo("R0001", "step_1", "dws.dwb_zz_target_f", 1, "4", rule_type=2),
            _topo("R0002", "step_2", "dws.dwb_zz_target_f", 2, "2", reads=["ods.zz_src_a"]),
            _topo("R0003", "step_3", "dws.dwb_zz_target_f", 2, "2", reads=["ods.zz_src_b"]),
        ]
        flows = [
            _flow("R0001", "step_1", "dws.dwb_zz_target_f", "DELETE", raw_sql=""),
            _flow("R0002", "step_2", "dws.dwb_zz_target_f", "APPEND"),
            _flow("R0003", "step_3", "dws.dwb_zz_target_f", "APPEND"),
        ]
        rec = F.extract_asset(make_draft(flows, topos, strategy="incremental"), "zz_asset", F.Miss())
        assert rec["n_rules"] == 2 and rec["rule_kinds"] == {"删数规则": 1} and rec["n_delete_rules"] == 1
        assert rec["steps"][0]["transform_tags"] == [] and rec["steps"][0]["role_tags"] == []
        assert rec["steps"][0]["write_family"] == F.FAMILY_DELETE
        assert rec["skeleton"] == "透×2"
        assert rec["multi_write"][0]["combo"] == "追加×2" and rec["multi_write"][0]["has_delete_rule"]
        assert rec["multi_write"][0]["source_relation"] == F.REL_DISJOINT and rec["source_disjoint_write"]
        assert "独立删数规则" in rec["protections"] and "首写清空" not in rec["protections"]

    def test_write_combo_relation_and_subquery_aggregate(self):
        topos = [
            _topo("R0001", "step_1", "dws.dwb_zz_target_f", 1, "1", reads=["ods.zz_src_a"]),
            _topo("R0002", "step_2", "dws.dwb_zz_target_f", 2, "2", reads=["ods.zz_src_b"]),
            _topo("R0003", "step_3", "dws.dwb_zz_target_f", 3, "2", reads=["ods.zz_src_b"]),
        ]
        flows = [_flow("R0001", "step_1", "dws.dwb_zz_target_f", "TRUNCATE + INSERT"),
                 _flow("R0002", "step_2", "dws.dwb_zz_target_f", "APPEND"),
                 _flow("R0003", "step_3", "dws.dwb_zz_target_f", "APPEND",
                       joins=[_join("(subquery)", "s", "JOIN_SUBQUERY_INNER")],
                       join_paths={"s": {"table": "(subquery)", "subquery_sql": "SELECT k, SUM(v) FROM t GROUP BY k",
                                         "path": []}})]
        rec = F.extract_asset(make_draft(flows, topos), "zz_asset", F.Miss())
        g = rec["multi_write"][0]
        assert g["combo"] == "清空重写→追加×2" and g["source_relation"] == F.REL_OVERLAP and not g["has_delete_rule"]
        assert rec["steps"][2]["subq_has_agg"] and "聚合" in rec["steps"][2]["transform_tags"]
        assert rec["steps"][2]["agg_form"] == F.AGG_FORM_SUBQUERY
        topos[1] = _topo("R0002", "step_2", "dws.dwb_zz_target_f", 2, "2")
        flows[1] = _flow("R0002", "step_2", "dws.dwb_zz_target_f", "APPEND")
        rec = F.extract_asset(make_draft(flows, topos), "zz_asset", F.Miss())
        assert rec["multi_write"][0]["source_relation"] == F.REL_UNKNOWN

    def test_cycle_param_in_where_counts_as_range(self):
        topos = [_topo("R0001", "step_1", "dws.dwb_zz_tmp1", 1, "1", reads=["ods.zz_src"])]
        flows = [_flow("R0001", "step_1", "dws.dwb_zz_tmp1", "TRUNCATE + INSERT",
                       where="zz_src.crt_cycle_id = ${P_CYCLE_ID}",
                       raw_sql="SELECT 1 FROM ods.zz_src WHERE zz_src.crt_cycle_id = ${P_CYCLE_ID}")]
        rec = F.extract_asset(make_draft(flows, topos, strategy="partition"), "zz_asset", F.Miss())
        assert rec["steps"][0]["range_param_in_where"] and rec["steps"][0]["transform_tags"] == ["范围取数"]
        assert rec["steps"][0]["param_classes"] == {F.PARAM_CYCLE: 1}

    def test_load_draft_rejections(self, tmp_path):
        ts = tmp_path / "ts.json"
        ts.write_text(json.dumps({"spec_type": "ts", "rules": {}}), encoding="utf-8")
        assert F.load_draft(ts)[1].startswith("类型不符")
        broken = tmp_path / "broken.json"
        broken.write_text("{not json", encoding="utf-8")
        assert F.load_draft(broken)[1].startswith("非法格式")
        flat = tmp_path / "flat.json"
        flat.write_text(json.dumps({"meta": {}}), encoding="utf-8")
        assert F.load_draft(flat)[1].startswith("缺段")

    def test_discover_skips_noise_dirs(self, tmp_path):
        for name in ("zz_a", "_internal", ".hidden", "batch_logs"):
            (tmp_path / name).mkdir()
            (tmp_path / name / F.DRAFT_NAME).write_text("{}", encoding="utf-8")
        (tmp_path / "zz_b.txt").write_text("{}", encoding="utf-8")
        assert [a for a, _ in F.discover_drafts(tmp_path)] == ["zz_a"]


# ── 统计、分级、泄漏扫描 ───────────────────────────────────────────────────────

class TestReport:
    def test_grade_thresholds(self):
        assert R._grade(0.96, 100) == "A" and R._grade(0.95, 100) == "A"
        assert R._grade(0.85, 100) == "B" and R._grade(0.80, 100) == "B"
        assert R._grade(0.60, 100) == "C" and R._grade(0.55, 100) == "C"
        assert R._grade(0.30, 100) == "D"
        assert R._grade(1.0, 5) == R.GRADE_INSUFFICIENT

    def test_split_half_is_deterministic(self):
        items = [(f"zz_a{i}", {"ok": i % 4 != 0}) for i in range(40)]
        r1, r2 = R._eval(items, lambda x: x["ok"]), R._eval(items, lambda x: x["ok"])
        assert r1 == r2 and r1["样本数"] == 40 and r1["一致率"] == 75
        assert r1["分半"] in (R.STABLE, R.UNSTABLE) and r1["分半"] == r2["分半"]
        assert R._eval(items[:6], lambda x: x["ok"])["分半"] == R.NA

    def test_quantiles_nearest_rank(self):
        q = R._dist(range(1, 11))
        assert (q["样本数"], q["最小"], q["中位数"], q["90分位"], q["最大"]) == (10, 1, 5, 9, 10)
        assert R._dist([]) == {"样本数": 0}

    def _profile(self):
        assets = [F.extract_asset(d, name, F.Miss()) for d, name in (
            (make_incremental(), "zz_inc"), (make_staged_merge(), "zz_staged"), (make_multi_write(), "zz_mw"))]
        bad = [{"asset": "zz_bad", "reason": "非法格式：第 1 行"}]
        return R.build_profile(assets, bad, F.Miss(), Counter({"1.0": 3})), assets

    def test_card_and_profile_pass_leak_scan(self):
        prof, assets = self._profile()
        card, as_json = R.render_card(prof), json.dumps(prof, ensure_ascii=False)
        assert R.leak_scan(card) == [] and R.leak_scan(as_json) == []
        for secret in ("机密", "zz_", "null", "CTE"):
            assert secret not in card and secret not in as_json
        assert "| 资产数 | 3 |" in card and "| 加工规则数 | 8 |" in card and "| 增量 | 33% |" in card
        hyp = {h["命题"]: h for h in prof["假设对表"]}
        # 多来源资产=分来源落表的那一个 + 来源不相交共写的那一个，增量那个不算
        assert hyp["多来源的形态"]["指标"][1]["值"] == 50 and hyp["多来源的形态"]["指标"][3]["值"] == 50
        assert hyp["多来源的形态"]["指标"][4]["值"] == 0
        assert hyp["粒度变化处断开"]["指标"][0]["值"] == 100
        assert hyp["共写的重跑保护"]["指标"][0]["值"] == 0
        assert hyp["多条规则共写同一目标"]["指标"][4]["指标"] == "写入方式组合：清空重写→追加"
        assert all(isinstance(m["值"], int) or m["值"] == R.NA for h in prof["假设对表"] for m in h["指标"])

    def test_leak_scan_catches_names(self):
        problems = R.leak_scan("资产 3 个 dwb，表 zz_leak_tbl，客户信息表 comment")
        assert "英文词 comment" in problems and "英文词 zz_leak_tbl" in problems
        assert "中文串 客户信息表" in problems
        assert R.leak_scan("| 增量 | 33% | 每条加工规则表引用数 | 25分位 |") == []

    def test_regularities_cover_units(self):
        prof, _ = self._profile()
        regs = {r["命题"]: r for r in prof["规律分级"]}
        assert len(regs) == 10
        assert regs["增量资产用一条加工规则直接写目标"]["样本单位"] == "资产"
        assert regs["增量资产用一条加工规则直接写目标"]["样本数"] == 1
        assert regs["每条加工规则的表引用数不超过参考线"]["样本单位"] == "加工规则"
        assert regs["每条加工规则的表引用数不超过参考线"]["一致率"] == 100
        assert all(r["档"] == R.GRADE_INSUFFICIENT for r in prof["规律分级"])


# ── 命令行真跑 ─────────────────────────────────────────────────────────────────

def _run(args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, DISTILL] + args, capture_output=True, text=True,
                          encoding="utf-8", env=env)


def _write_root(tmp_path):
    root = tmp_path / "root"
    for name, draft in (("zz_inc", make_incremental()), ("zz_mw", make_multi_write())):
        (root / name).mkdir(parents=True)
        (root / name / F.DRAFT_NAME).write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
    (root / "zz_bad").mkdir()
    (root / "zz_bad" / F.DRAFT_NAME).write_text("{broken", encoding="utf-8")
    (root / "zz_ts").mkdir()
    (root / "zz_ts" / F.DRAFT_NAME).write_text('{"spec_type": "ts", "rules": {}}', encoding="utf-8")
    return root


class TestCli:
    def test_census_good_and_bad_drafts(self, tmp_path):
        root, out = _write_root(tmp_path), tmp_path / "out"
        rc = _run(["census", "--root", str(root), "--out", str(out)])
        assert rc.returncode == 0, rc.stderr
        card = (out / "card.md").read_text(encoding="utf-8")
        assert "| 资产数 | 2 |" in card and "| 坏草稿数 | 2 |" in card
        assert "机密" not in card and "zz_" not in card and not card.startswith(D.LEAK_HEADER)
        residue = (out / "_internal" / "residue.md").read_text(encoding="utf-8")
        assert "zz_bad：非法格式" in residue and "zz_ts：类型不符" in residue
        # 仅内网的文件才带名称
        assert "zz_inc" in (out / "_internal" / "signatures.json").read_text(encoding="utf-8")
        for name in ("profile.json", "_internal/signatures.json", "_internal/run_log.txt"):
            assert (out / name).is_file()
        assert "资产 2，加工规则 5，坏草稿 2" in rc.stdout and "可出网" in rc.stdout

    def test_census_exit_codes(self, tmp_path):
        assert _run(["census", "--root", str(tmp_path / "nope"), "--out", str(tmp_path / "o")]).returncode == 2
        empty = tmp_path / "empty"
        empty.mkdir()
        assert _run(["census", "--root", str(empty), "--out", str(tmp_path / "o2")]).returncode == 2
        all_bad = tmp_path / "allbad"
        (all_bad / "zz_x").mkdir(parents=True)
        (all_bad / "zz_x" / F.DRAFT_NAME).write_text("[]", encoding="utf-8")
        assert _run(["census", "--root", str(all_bad), "--out", str(tmp_path / "o3")]).returncode == 2

    def test_census_marks_unshippable_when_scan_fails(self, tmp_path, monkeypatch):
        root, out = _write_root(tmp_path), tmp_path / "out"
        monkeypatch.setattr(D.R, "leak_scan", lambda text: ["中文串 假泄漏"])
        assert D.cmd_census(["--root", str(root), "--out", str(out)]) == 1
        assert (out / "card.md").read_text(encoding="utf-8").startswith(D.LEAK_HEADER)
        assert "假泄漏" in (out / "_internal" / "run_log.txt").read_text(encoding="utf-8")

    def test_short_form_uses_default_out(self, tmp_path):
        root = _write_root(tmp_path)
        rc = _run([str(root)])
        assert rc.returncode == 0, rc.stderr
        out = root.parent / f"{root.name}_distill"
        assert (out / "card.md").is_file() and str(out) in rc.stdout

    def test_no_drafts_tells_user_to_run_reverse_first(self, tmp_path):
        pkgs = tmp_path / "pkgs"
        (pkgs / "zz_pkg").mkdir(parents=True)
        (pkgs / "zz_pkg" / "zz_artifact.xlsx").write_bytes(b"x")
        rc = _run([str(pkgs)])
        assert rc.returncode == 2 and "制品包" in rc.stderr and "先用逆向 skill" in rc.stderr
        bare = tmp_path / "bare"
        bare.mkdir()
        rc = _run([str(bare)])
        assert rc.returncode == 2 and "先用逆向 skill" in rc.stderr and "制品包" not in rc.stderr

    def test_command_shell_exists(self):
        cmd = (Path(__file__).resolve().parent.parent / "commands" / "distill.md").read_text(encoding="utf-8")
        assert cmd.startswith("---\ndescription:") and "dws-distill" in cmd and "$ARGUMENTS" in cmd

    def test_show_prints_rule_and_rejects_unknown(self, tmp_path):
        root = _write_root(tmp_path)
        rc = _run(["show", "--root", str(root), "--asset", "zz_inc", "--rule", "R0002"])
        assert rc.returncode == 0, rc.stderr
        assert "仅内网查看" in rc.stdout and "[R0002]" in rc.stdout and "变换标签=['聚合']" in rc.stdout
        assert _run(["show", "--root", str(root), "--asset", "zz_inc", "--rule", "R9999"]).returncode == 2

    def test_no_args_prints_usage(self):
        rc = _run([])
        assert rc.returncode == 2 and "census" in rc.stderr
