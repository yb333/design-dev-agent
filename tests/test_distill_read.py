"""dws-distill 第二版（AI 逐资产阅读）：查询工具、资产卡校验、出卡调度、试点导出。

端到端用假启动器：按评测同款形态接收 `run --command distill-read --title T <out> <asset>`，
照任务书用会话里的绝对路径找到脚本，写占位卡。资产名里带关键字触发各种失败形态。
名称一律用 zz_ 前缀假名。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import distill_card as C
import distill_features as F
import distill_model as M
import distill_peek as P
import distill_read as RD
from test_distill import _flow, _topo, make_draft, make_incremental, make_multi_write, make_staged_merge

DISTILL = "skills/dws-distill/scripts/distill.py"
SKILL = Path(__file__).resolve().parent.parent / "skills" / "dws-distill"

FAKE_RUNNER = '''"""假启动器（测试用）。"""
import json, sys, time
from pathlib import Path
args = sys.argv[1:]
out = Path(args[-1] if args[2] == "distill-summarize" else args[-2])
asset = "" if args[2] == "distill-summarize" else args[-1]
internal = out / "_internal"
(internal / "calls.txt").open("a", encoding="utf-8").write(args[2] + " " + asset + "\\n")
if not asset:
    (out / "summary.md").write_text("# 小结\\n场景词候选：占位（例：资产01）\\n", encoding="utf-8")
    sys.exit(0)
if "hang" in asset:
    time.sleep(30)
if "crash" in asset:
    sys.exit(3)
if "deny" in asset:
    print("permission denied: bash")
    sys.exit(1)
sess = json.loads((internal / "session.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(sess["script"]).parent))
import distill_read as RD, distill_card as C
model, _ = RD.load_model(sess["root"], asset)
card = C.stub_card(model)
if "flaky" in asset and "上一次尝试没有通过校验" not in RD.task_file(out, asset).read_text(encoding="utf-8"):
    card["split"]["depth"] = "cte" if len(model["select_codes"]) > 1 else "table"
RD.card_path(out, asset).write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
'''


def _single_rule(ctes=(), name="dws.zz_single", reads=("ods.zz_src",)):
    """一条加工规则的资产；给 ctes 时规则内部有公用表表达式。"""
    topos = [_topo("R0001", "step_1", name, 1, "1", reads=list(reads))]
    flows = [_flow("R0001", "step_1", name, "TRUNCATE + INSERT", ctes=list(ctes))]
    return make_draft(flows, topos)


def _with_cte(name="dws.zz_cte"):
    return _single_rule(ctes=[{"name": "zz_c", "source_tables": [], "fields": [], "raw_sql": "SELECT 1 FROM ods.zz_src",
                               "where_clause": ""}], name=name)


def _write_draft(root, name, draft):
    (root / name).mkdir(parents=True)
    (root / name / F.DRAFT_NAME).write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")


class Harness:
    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.root = tmp_path / "reverse_out"
        self.out = tmp_path / "cards"
        self.fake = tmp_path / "fake_runner.py"
        self.fake.write_text(FAKE_RUNNER, encoding="utf-8")
        self.runner = f'"{sys.executable}" "{self.fake}"'

    def run(self, *args, **kw):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        script = kw.pop("script", DISTILL)
        return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                              encoding="utf-8", env=env, cwd=kw.pop("cwd", None), input=kw.pop("input", None), **kw)

    def read(self, *extra, root=None, out=None):
        return self.run("read", "--root", str(root or self.root), "--out", str(out or self.out),
                        "--jobs", "3", "--timeout", "2", "--retries", "1", "--runner", self.runner, *extra)

    def calls(self, out=None):
        p = Path(out or self.out) / "_internal" / "calls.txt"
        return [line.split()[-1] for line in p.read_text(encoding="utf-8").splitlines()] if p.is_file() else []


@pytest.fixture
def h(tmp_path):
    return Harness(tmp_path)


# ── 查询工具 ───────────────────────────────────────────────────────────────────

class TestPeek:
    def test_split_main(self):
        sql = "WITH a AS (SELECT 1 FROM t), b AS (SELECT '(' FROM u) SELECT * FROM a JOIN b ON 1 = 1"
        assert P.split_main(sql) == ("WITH a AS (SELECT 1 FROM t), b AS (SELECT '(' FROM u)",
                                     "SELECT * FROM a JOIN b ON 1 = 1")
        recursive = "/* 头\n注释 */ WITH RECURSIVE r(n) AS (SELECT 1 /* ) */ UNION ALL SELECT n + 1 FROM r) SELECT n FROM r"
        head, main = P.split_main(recursive)
        assert main == "SELECT n FROM r" and head.startswith("/* 头")
        # 没有 WITH、结构认不出：原文照给
        assert P.split_main("SELECT 1") == ("", "SELECT 1")
        assert P.split_main("WITH a AS (SELECT 1") == ("", "WITH a AS (SELECT 1")
        assert P.split_main('WITH a AS (SELECT \')\' FROM t) SELECT 1') == ("WITH a AS (SELECT \')\' FROM t)", "SELECT 1")

    def test_slice_lines(self):
        body, notice = P.slice_lines("\n".join(f"L{i}" for i in range(300)))
        assert body.startswith("L0\nL1") and body.endswith("L239") and "--lines 241-300" in notice
        body, notice = P.slice_lines("a\nb\nc", "2-3")
        assert (body, notice) == ("b\nc", "【共 3 行，这里显示第 2–3 行】")
        with pytest.raises(ValueError):
            P.slice_lines("a", "5-2")
        with pytest.raises(ValueError):
            P.slice_lines("a", "abc")

    def test_views(self, h):
        _write_draft(h.root, "zz_inc", make_incremental())
        model = M.build(F.load_draft(h.root / "zz_inc" / F.DRAFT_NAME)[0], "zz_inc")
        ov = P.render_overview(model)
        assert "规则共 3 条：加工 3" in ov and "R0003 读 R0002 写的表 dws.dwb_zz_tmp2" in ov
        assert "[R0001] 序1 加工" in ov and "未建立索引" in ov
        # 建了索引：别的资产也读同一张源表
        _write_draft(h.root, "zz_other", _single_rule(reads=["ods.zz_dim_d"]))
        assert h.read().returncode == 0
        model = M.build(F.load_draft(h.root / "zz_inc" / F.DRAFT_NAME)[0], "zz_inc")
        assert "跨资产（按全部 2 个资产算）" in P.render_overview(model, P.load_index(h.out))
        assert "ods.zz_dim_d：另被 1 个资产读、0 个资产写" in P.render_overview(model, P.load_index(h.out))
        rule = P.render_rule(model, "R0002")
        assert "分组：cust_id" in rule and "--- 原文 ---" in rule and "GROUP BY t.cust_id" in rule
        with pytest.raises(KeyError):
            P.render_rule(model, "R9999")

    def test_rule_parts_and_delete_rule(self, h):
        _write_draft(h.root, "zz_cte", _with_cte())
        draft = F.load_draft(h.root / "zz_cte" / F.DRAFT_NAME)[0]
        draft["data_flow"]["steps"][0]["raw_sql"] = "WITH zz_c AS (SELECT a FROM ods.zz_src) SELECT a FROM zz_c WHERE a > 1"
        draft["topology"]["steps"].append(_topo("R0002", "step_2", "dws.zz_cte", 2, "4", rule_type=2))
        model = M.build(draft, "zz_cte")
        assert "--- 主查询（不含公用表表达式的定义）---\nSELECT a FROM zz_c WHERE a > 1" in P.render_rule(model, "R0001", "main")
        assert "公用表表达式 1：zz_c ---\nSELECT 1 FROM ods.zz_src" in P.render_rule(model, "R0001", "ctes")
        assert "这条规则没有 SQL" in P.render_rule(model, "R0002")

    def test_fields_and_comments(self, h):
        draft = _single_rule()
        draft["data_flow"]["steps"][0]["raw_sql"] = "/* [202403 新增] 首版 */\nSELECT a FROM ods.zz_src -- 尾注"
        draft["source"] = {"target_fields_raw": [{"rule_code": "R0001", "target_field": "zz_amt", "remark": "机密金额"}]}
        _write_draft(h.root, "zz_one", draft)
        model = M.build(F.load_draft(h.root / "zz_one" / F.DRAFT_NAME)[0], "zz_one")
        fields = P.render_fields(model)
        assert "机密字段甲" in fields and "命中 1 行" in fields
        assert "命中 0 行" in P.render_fields(model, find="不存在的词")
        comments = P.render_comments(model)
        assert "R0002" not in comments and "R0001:1  /* [202403 新增] 首版 */" in comments and "R0001:2  -- 尾注" in comments
        assert "代码里没有注释" in P.render_comments(M.build(_single_rule(), "zz_x"))

    def test_static_views(self):
        assert "阅读员读法" in P.render_static("guide")
        assert json.loads(P.render_static("template"))["schema_version"] == C.SCHEMA_VERSION


# ── 资产卡 ─────────────────────────────────────────────────────────────────────

class TestCard:
    def _model(self, draft, name="zz_a"):
        return M.build(draft, name)

    def test_stub_passes_for_three_shapes(self):
        for draft in (make_incremental(), _with_cte(), _single_rule()):
            model = self._model(draft)
            card = C.stub_card(model)
            assert C.check_card(card, model) == []
        assert C.stub_card(self._model(make_incremental()))["split"]["depth"] == M.DEPTH_TABLE
        assert C.stub_card(self._model(_with_cte()))["split"]["depth"] == M.DEPTH_CTE
        assert C.stub_card(self._model(_single_rule()))["split"]["depth"] == M.DEPTH_NONE

    def test_check_reports_each_kind_of_problem(self):
        model = self._model(make_incremental())
        card = C.stub_card(model)
        card["asset"] = "zz_wrong"
        card["summary"] = "<一句话>"
        card["scenarios"] = []
        card["steps"] = card["steps"][1:]                       # 漏掉 R0001
        card["steps"][0]["rules"].append("R9999")
        card["steps"][0]["evidence"] = ["有分组"]                 # 没有规则号
        card["split"]["depth"] = "none"                          # 三条规则却写没拆
        card["techniques"] = "分桶"
        errs = C.check_card(card, model)
        joined = "\n".join(errs)
        for want in ("asset 必须是资产目录名 zz_a", "占位符", "scenarios 不能为空", "没出现在任何步骤里：R0001",
                     "R9999 不是这个资产的规则", "没有规则号", "应写 table", "techniques 必须是数组"):
            assert want in joined, joined
        card = C.stub_card(self._model(_single_rule()))
        card["split"]["depth"] = "cte"
        assert "没有公用表表达式" in "\n".join(C.check_card(card, self._model(_single_rule())))
        card["split"]["depth"] = "whatever"
        assert "split.depth 只能是" in "\n".join(C.check_card(card, self._model(_single_rule())))

    def test_load_card_rejects_bad_files(self, tmp_path):
        p = tmp_path / "c.json"
        p.write_text('{"a": 1,}', encoding="utf-8")
        assert "不是合法 JSON" in C.load_card(p)[1]
        p.write_bytes("一句话：机密".encode("gbk"))
        assert "不是 UTF-8" in C.load_card(p)[1]
        p.write_text("[1]", encoding="utf-8")
        assert "顶层必须是 JSON 对象" in C.load_card(p)[1]
        p.write_bytes(b"\xef\xbb\xbf" + '{"asset": "zz_a", "summary": "八个字的摘要在这里"}'.encode("utf-8"))
        assert C.load_card(p)[0]["asset"] == "zz_a"     # 带 BOM 也能读

    def test_mask_and_leaks(self):
        text = ("把 ods.zz_src 按 cust_id 汇总后 MERGE INTO dws.zz_target；R0002 的 zz_c 有分组，"
                "a 关联 b，取 nvl(x.flag, '0')，见 dws.zz_tmp.t1")
        masked = C.mask_text(text)
        for secret in ("zz_src", "cust_id", "zz_target", "zz_c", "zz_tmp"):
            assert secret not in masked
        assert "MERGE INTO" in masked and "R0002" in masked and "nvl" in masked and "a 关联 b，" in masked
        assert masked.count("名2 ") >= 1 and "dws.zz_tmp.t1" not in masked
        assert C.ascii_leaks(masked) == [] and C.ascii_leaks("泄漏 zz_x") == ["zz_x"]
        assert C.ascii_leaks("table / cte / none，R0001，true") == []

    def test_render(self):
        card = C.stub_card(M.build(make_incremental(), "zz_inc"))
        text = C.render(card)
        assert text.startswith("# zz_inc") and "一句话：" in text and "拆的深度：落中间表" in text
        assert "1. [R0001] 占位：这一步做了什么" in text and "特殊技法：无" in text


# ── 出卡调度（假启动器端到端）─────────────────────────────────────────────────

class TestRead:
    def test_happy_path(self, h):
        for name, draft in (("zz_inc", make_incremental()), ("zz_mw", make_multi_write()), ("zz_st", make_staged_merge())):
            _write_draft(h.root, name, draft)
        rc = h.read()
        assert rc.returncode == 0, rc.stdout + rc.stderr
        assert sorted(h.calls()) == ["zz_inc", "zz_mw", "zz_st"]
        for name in ("zz_inc", "zz_mw", "zz_st"):
            card = json.loads((h.out / "cards" / f"{name}.json").read_text(encoding="utf-8"))
            assert C.check_card(card, M.build(F.load_draft(h.root / name / F.DRAFT_NAME)[0], name)) == []
        progress = json.loads((h.out / "_internal" / "progress.json").read_text(encoding="utf-8"))["assets"]
        assert {a: r["status"] for a, r in progress.items()} == {"zz_inc": "done", "zz_mw": "done", "zz_st": "done"}
        assert all(r["attempts"] == 1 for r in progress.values())
        assert "已完成 3" in (h.out / "progress.txt").read_text(encoding="utf-8")
        assert "zz_inc" in (h.out / "review.md").read_text(encoding="utf-8")
        assert not (h.out / "_internal" / "read.lock").exists()
        assert (h.out / "_internal" / "table_index.json").is_file()
        session = json.loads((h.out / "_internal" / "session.json").read_text(encoding="utf-8"))
        assert Path(session["script"]).name == "distill.py" and Path(session["cwd"]) == h.root.parent.resolve()
        task = (h.out / "_internal" / "tasks" / "zz_inc.txt").read_text(encoding="utf-8")
        assert "资产 zz_inc" in task and str(SKILL / "scripts" / "distill.py") in task and "peek guide" in task
        assert "禁止" not in task and "不调用 question" in task and "cards/zz_inc.json" in task
        log = (h.out / "_internal" / "logs" / "zz_inc.log").read_text(encoding="utf-8")
        assert "run --command distill-read --title distill zz_inc" in log and "第 1 次尝试" in log
        # 全部完成后再跑：不起任何进程
        rc = h.read()
        assert rc.returncode == 0 and "本次要跑 0" in rc.stdout and "出试点小结" in rc.stdout and len(h.calls()) == 3

    def test_relative_paths_resolve_against_launcher_cwd(self, h):
        """启动器的工作目录是逆向产出的上一级：相对路径必须先转绝对再传。"""
        _write_draft(h.root, "zz_inc", make_incremental())
        rc = h.run("read", "--root", "reverse_out", "--out", "cards", "--jobs", "1", "--runner", h.runner,
                   cwd=h.tmp, script=Path(__file__).resolve().parent.parent / DISTILL)
        assert rc.returncode == 0, rc.stdout + rc.stderr
        assert (h.out / "cards" / "zz_inc.json").is_file()

    def test_resume_only_runs_the_missing(self, h):
        _write_draft(h.root, "zz_inc", make_incremental())
        _write_draft(h.root, "zz_st", make_staged_merge())
        assert h.read().returncode == 0
        (h.out / "cards" / "zz_st.json").write_text("{broken", encoding="utf-8")     # 卡坏了=没完成
        rc = h.read()
        assert rc.returncode == 0 and sorted(h.calls()) == ["zz_inc", "zz_st", "zz_st"]
        # 两个输出目录按 shard 切分，合起来正好是全部
        out_a, out_b = h.tmp / "a", h.tmp / "b"
        assert h.read("--shard", "1/2", out=out_a).returncode == 0
        assert h.read("--shard", "2/2", out=out_b).returncode == 0
        assert sorted(h.calls(out_a) + h.calls(out_b)) == ["zz_inc", "zz_st"]
        with pytest.raises(RD.ParamError):
            RD._parse_shard("3/2")

    def test_retry_carries_previous_errors(self, h):
        _write_draft(h.root, "zz_flaky", make_incremental())
        rc = h.read()
        assert rc.returncode == 0 and h.calls() == ["zz_flaky", "zz_flaky"], rc.stdout
        assert "第 1 次没通过，稍后重试" in rc.stdout and "多条规则就是 table" in rc.stdout
        assert "上一次尝试没有通过校验" in (h.out / "_internal" / "tasks" / "zz_flaky.txt").read_text(encoding="utf-8")
        rec = json.loads((h.out / "_internal" / "progress.json").read_text(encoding="utf-8"))["assets"]["zz_flaky"]
        assert rec["attempts"] == 2 and rec["status"] == "done" and rec["error"] == ""

    def test_failures_do_not_block_the_batch(self, h):
        src = make_incremental()
        for name in ("zz_ok", "zz_crash", "zz_hang", "zz_deny", "zz_flaky_exhausted"):
            _write_draft(h.root, name, make_incremental())
        (h.root / "zz_bad").mkdir()
        (h.root / "zz_bad" / F.DRAFT_NAME).write_text("{broken", encoding="utf-8")
        rc = h.read("--retries", "0")
        assert rc.returncode == 1
        calls = h.calls()
        assert "zz_bad" not in calls and "zz_ok" in calls        # 坏草稿不起进程
        state = json.loads((h.out / "_internal" / "progress.json").read_text(encoding="utf-8"))["assets"]
        assert state["zz_ok"]["status"] == "done" and state["zz_bad"]["status"] == "failed"
        assert "逆向草稿不可用" in state["zz_bad"]["error"]
        assert "退出码 3" in state["zz_crash"]["error"]
        assert "没结束，进程已被终止" in state["zz_hang"]["error"]
        assert "疑似权限被拒" in rc.stdout and "zz_deny" in state and "permission" in state["zz_deny"]["error"]
        # 失败的留在清单里，下次默认不再跑；--retry-failed 才重新排队
        n = len(calls)
        rc = h.read("--retries", "0")
        assert "本次要跑 0" in rc.stdout and len(h.calls()) == n
        rc = h.read("--retries", "0", "--retry-failed")
        assert len(h.calls()) == n + 4 and "zz_bad" not in h.calls()[n:]

    def test_list_and_limit(self, h):
        for name in ("zz_a", "zz_b", "zz_c"):
            _write_draft(h.root, name, make_incremental())
        lst = h.tmp / "pilot.txt"
        lst.write_text("# 试点\nzz_c\n\nzz_missing\nzz_a\n", encoding="utf-8")
        rc = h.read("--list", str(lst), "--limit", "1")
        assert rc.returncode == 0, rc.stdout + rc.stderr
        assert h.calls() == ["zz_c"] and "zz_missing" in rc.stderr and "受 --limit 限制" in rc.stdout   # 按清单顺序
        assert json.loads((h.out / "_internal" / "session.json").read_text(encoding="utf-8"))["scope"] == ["zz_c", "zz_a"]
        assert h.read("--list", str(lst)).returncode == 0 and sorted(h.calls()) == ["zz_a", "zz_c"]

    def test_lock_and_directory_guards(self, h):
        _write_draft(h.root, "zz_inc", make_incremental())
        RD._touch_lock(h.out, RD._now())
        rc = h.read()
        assert rc.returncode == 2 and "另一个出卡进程" in rc.stderr
        assert h.read("--force").returncode == 0
        # 心跳过期=锁失效
        RD._jdump(RD._lock_path(h.out), {"pid": 0, "started": "", "heartbeat": "2000-01-01T00:00:00"})
        assert h.read().returncode == 0
        # 同一个输出目录不能换逆向根目录
        other = h.tmp / "other_root"
        _write_draft(other, "zz_x", make_incremental())
        rc = h.read(root=other)
        assert rc.returncode == 2 and "另一个逆向根目录" in rc.stderr
        rc = h.run("read", "--root", str(h.root), "--out", str(h.tmp / "has space"), "--runner", h.runner)
        assert rc.returncode == 2 and "空格" in rc.stderr
        rc = h.run("read", "--root", str(h.tmp / "nope"), "--out", str(h.tmp / "o"), "--runner", h.runner)
        assert rc.returncode == 2 and "根目录不存在" in rc.stderr
        empty = h.tmp / "empty_root"
        empty.mkdir()
        rc = h.run("read", "--root", str(empty), "--out", str(h.tmp / "o2"), "--runner", h.runner)
        assert rc.returncode == 2 and "先用逆向 skill" in rc.stderr
        assert h.run("read", "--root", str(h.root), "--out", str(h.out), "--jobs", "0", "--runner", h.runner).returncode == 2

    def test_runner_resolution(self, h, monkeypatch):
        monkeypatch.delenv("DISTILL_RUNNER", None)
        with pytest.raises(RD.ParamError):
            RD.resolve_runner(str(h.tmp / "no_such_runner"))
        assert RD.build_cmd([sys.executable, "nga"], "distill-read", "标题", "--auto", ["O", "A"]) == \
            [sys.executable, "nga", "run", "--command", "distill-read", "--title", "标题", "--auto", "O", "A"]
        monkeypatch.setenv("DISTILL_RUNNER", f'"{sys.executable}" "{h.fake}"')
        assert RD.resolve_runner("") == [sys.executable, str(h.fake)]


# ── 试点导出与命令行 ───────────────────────────────────────────────────────────

def _fill(h):
    for name, draft in (("zz_inc", make_incremental()), ("zz_mw", make_multi_write()), ("zz_st", make_staged_merge())):
        _write_draft(h.root, name, draft)
    assert h.read().returncode == 0


class TestPilot:
    def test_digest_is_name_free_and_compares_two_readings(self, h):
        _fill(h)
        rc = h.run("digest", "--out", str(h.out))
        text = (h.out / "digest.md").read_text(encoding="utf-8")
        assert rc.returncode == 0 and "已写入" in rc.stdout and text in rc.stdout
        assert "| 资产01 | 3/3 | 增量 | 落中间表 | 3 | 1 | 1 |" in text and "拆的深度：落中间表 3" in text
        assert "zz_" not in text and "dws" not in text and C.ascii_leaks(text) == []
        mapping = json.loads((h.out / "_internal" / "digest_map.json").read_text(encoding="utf-8"))["代号→资产"]
        assert mapping["资产01"] == "zz_inc"
        # 第二遍：另一个输出目录，把其中一张卡的深度改掉
        second = h.tmp / "second"
        assert h.read(out=second).returncode == 0
        p = second / "cards" / "zz_inc.json"
        card = json.loads(p.read_text(encoding="utf-8"))
        card["steps"] = card["steps"][:2]
        p.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        rc = h.run("digest", "--out", str(h.out), "--compare", str(second))
        assert "拆的深度一致 3/3，步骤数一致 2/3；不一致：资产01" in rc.stdout

    def test_mask_and_summarize(self, h):
        _fill(h)
        rc = h.run("mask", "--out", str(h.out), "--assets", "zz_inc", "zz_mw")
        text = (h.out / "_internal" / "masked_cards.md").read_text(encoding="utf-8")
        assert rc.returncode == 0 and "2 张" in rc.stdout
        assert "## 资产02" in text and "## 资产01" in text and "zz_" not in text and C.ascii_leaks(text) == []
        assert h.run("mask", "--out", str(h.out)).returncode == 0
        assert "## 资产03" in (h.out / "_internal" / "masked_cards.md").read_text(encoding="utf-8")
        rc = h.run("summarize", "--out", str(h.out), "--runner", h.runner)
        assert rc.returncode == 0 and "场景词候选：占位" in rc.stdout, rc.stdout + rc.stderr
        assert h.calls()[-1] == "distill-summarize"             # 小结只起一个进程，参数是输出目录
        # 小结里出现英文标识符：标不可出网，退出码 1
        h.fake.write_text(FAKE_RUNNER.replace("# 小结\\n场景词候选：占位（例：资产01）\\n", "泄漏 zz_secret_table\\n"),
                          encoding="utf-8")
        rc = h.run("summarize", "--out", str(h.out), "--runner", h.runner)
        assert rc.returncode == 1 and "不可出网：zz_secret_table" in rc.stderr
        assert (h.out / "summary.md").read_text(encoding="utf-8").startswith("> 不可出网")

    def test_summarize_refuses_more_than_pilot_scale(self, h):
        _fill(h)
        monkey_cards = h.out / "cards"
        src = (monkey_cards / "zz_inc.json").read_text(encoding="utf-8")
        for i in range(RD.SUMMARY_MAX_CARDS):
            (monkey_cards / f"zz_pad{i:03d}.json").write_text(src, encoding="utf-8")
        rc = h.run("summarize", "--out", str(h.out), "--runner", h.runner)
        assert rc.returncode == 2 and "试点规模" in rc.stderr

    def test_status_check_card_and_peek_via_out(self, h):
        _fill(h)
        rc = h.run("status", "--out", str(h.out))
        assert rc.returncode == 0 and "已完成 3" in rc.stdout and str(h.root.resolve()) in rc.stdout
        assert h.run("status", "--out", str(h.tmp / "nowhere")).returncode == 2
        assert "通过" in h.run("check", "--out", str(h.out), "--asset", "zz_inc").stdout
        rc = h.run("check", "--out", str(h.out), "--asset", "zz_nope")
        assert rc.returncode == 1 and "逆向草稿不可用" in rc.stdout
        assert h.run("check", "--root", str(h.root), "--asset", "zz_inc").returncode == 2
        ov = h.run("peek", "overview", "--out", str(h.out), "--asset", "zz_inc")
        assert ov.returncode == 0 and "跨资产（按全部 3 个资产算）" in ov.stdout
        rule = h.run("peek", "rule", "--out", str(h.out), "--asset", "zz_inc", "--rule", "R0002")
        assert "GROUP BY t.cust_id" in rule.stdout
        assert "没有：这是第一次尝试" in h.run("peek", "last-error", "--out", str(h.out), "--asset", "zz_inc").stdout
        assert "读法" in h.run("peek", "guide").stdout
        assert h.run("peek", "rule", "--out", str(h.out), "--asset", "zz_inc").returncode == 2
        assert h.run("peek", "overview", "--asset", "zz_inc").returncode == 2       # 没给 --out 也没给 --root
        assert h.run("peek", "overview", "--out", str(h.tmp / "nowhere"), "--asset", "zz_inc").returncode == 2
        assert "一句话" in h.run("card", "--out", str(h.out), "--asset", "zz_inc").stdout
        assert h.run("card", "--out", str(h.out), "--asset", "zz_nope").returncode == 2

    def test_ask_menu(self, h):
        _write_draft(h.root, "zz_inc", make_incremental())
        answers = "\n".join(["1", str(h.root), str(h.out), "2", "", "", "", h.runner, "是"]) + "\n"
        rc = h.run("--ask", input=answers)
        assert rc.returncode == 0, rc.stdout + rc.stderr
        assert (h.out / "cards" / "zz_inc.json").is_file() and "同时跑 2 个" in rc.stdout
        # 记住上次的答案：这次只填目录，其余回车
        rc = h.run("--ask", input="\n".join(["1", str(h.root), str(h.out), "", "", "", "", "", "是"]) + "\n")
        assert rc.returncode == 0 and "启动器 " + sys.executable in rc.stdout, rc.stdout
        rc = h.run("--ask", input=f"3\n{h.out}\n")
        assert rc.returncode == 0 and "已完成 1" in rc.stdout
        # 小结=总表+AI 小结一次出齐；填了第二遍目录就带比对
        rc = h.run("--ask", input=f"2\n{h.out}\n\n")
        assert rc.returncode == 0 and "资产卡试点总表" in rc.stdout and "场景词候选：占位" in rc.stdout, rc.stdout + rc.stderr
        assert (h.out / "digest.md").is_file() and (h.out / "summary.md").is_file()
        second = h.tmp / "second"
        assert h.read(out=second).returncode == 0
        rc = h.run("--ask", input=f"2\n{h.out}\n{second}\n")
        assert rc.returncode == 0 and "拆的深度一致 1/1" in rc.stdout, rc.stdout + rc.stderr
        assert h.run("--ask", input="9\n").returncode == 2
        rc = h.run("--ask", input="")
        assert rc.returncode == 2 and "读不到键盘输入" in rc.stderr
        rc = h.run("--ask", input="\n".join(["1", str(h.root), str(h.out), "abc"]) + "\n")
        assert rc.returncode == 2 and "正整数" in rc.stderr
        rc = h.run("--ask", input="\n".join(["1", str(h.root), str(h.out), "1", "", "", "", "", "否"]) + "\n")
        assert rc.returncode == 0 and "已取消" in rc.stdout

    def test_bat_and_commands(self):
        raw = (SKILL / "distill.bat").read_bytes()
        assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"") and not raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8")
        assert 'chcp 65001' in text and '"%~dp0scripts\\distill.py" --ask' in text and text.count("--ask") == 2
        for name in ("distill-read.md", "distill-summarize.md"):
            cmd = (Path(__file__).resolve().parent.parent / "commands" / name).read_text(encoding="utf-8")
            assert cmd.startswith("---\ndescription:") and "$ARGUMENTS" in cmd and "非交互" in cmd
            assert "agent:" not in cmd                       # 用默认 agent，不设专门 agent
        read = (Path(__file__).resolve().parent.parent / "commands" / "distill-read.md").read_text(encoding="utf-8")
        assert "_internal/tasks/" in read and "question" in read

    def test_usage_lists_subcommands(self):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        rc = subprocess.run([sys.executable, DISTILL], capture_output=True, text=True, encoding="utf-8", env=env)
        assert rc.returncode == 2 and all(w in rc.stderr for w in ("read", "digest", "summarize", "peek", "check", "census"))
        assert subprocess.run([sys.executable, DISTILL, "frobnicate"], capture_output=True, text=True, env=env).returncode == 2
