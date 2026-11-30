"""存量设计蒸馏·出卡调度：逐资产起一个无界面 run 进程，让阅读员写资产卡。

调度全在脚本，没有 AI 编排者。只解决四件事：
    进度  屏幕每完成一个刷新一行（带预计剩余），同时落 progress.txt；status 随时可看
    续跑  卡文件在且校验通过=完成；中断、断电后再跑一次只补没完成的
    失败  校验不过带着原因重试，超时杀进程；单个资产失败不卡整批
    并发  一波同时跑 --jobs 个；--shard 切分可供多个输出目录并行
试点用：digest（总表，无名称可出网）、summarize（遮名卡片 + AI 小结）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from pathlib import Path
from typing import Any

import distill_card as C
import distill_features as F
import distill_model as M

SCRIPT = Path(__file__).resolve().with_name("distill.py")
SESSION, PROGRESS, PROGRESS_TXT = "session.json", "progress.json", "progress.txt"
CARDS, INTERNAL, LOGS, TASKS = "cards", "_internal", "logs", "tasks"
LOCK, TIMINGS, TABLE_INDEX = "read.lock", "timings.json", "table_index.json"
MASKED_CARDS, SUMMARY, REVIEW, DIGEST, DIGEST_MAP = "masked_cards.md", "summary.md", "review.md", "digest.md", "digest_map.json"
DEFAULT_JOBS, DEFAULT_TIMEOUT, DEFAULT_RETRIES = 10, 1200, 2
READ_COMMAND, SUMMARY_COMMAND = "distill-read", "distill-summarize"
SUMMARY_TIMEOUT, SUMMARY_MAX_CARDS = 900, 60
LOCK_STALE_SECONDS, ETA_MIN_SAMPLES, ERRORS_SHOWN = 300, 5, 8

_PERMISSION_RE = re.compile(r"permission|denied|not allowed|rejected|权限", re.I)
_PERMISSION_HINT = ("疑似权限被拒：无界面模式没有人点授权。给启动器加放行参数（如 --auto，出卡时填“附加参数”），"
                    "或在内网配置里给默认 agent 预先放行执行命令与写文件")


class ParamError(Exception):
    """参数或目录不对。调用方打印后以退出码 2 结束。"""


# ── 小工具 ─────────────────────────────────────────────────────────────────────

def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _jload(path: Any, default: Any) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _jdump(path: Any, obj: Any) -> None:
    """原子写：先写临时文件再替换。临时名带进程号和线程号——多个线程同时写不同的文件也不会撞名。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _dur(sec: float) -> str:
    sec = int(sec)
    if sec < 60:
        return f"{sec}秒"
    if sec < 3600:
        return f"{sec // 60}分{sec % 60:02d}秒"
    return f"{sec // 3600}小时{(sec % 3600) // 60:02d}分"


def _eta(sec: float) -> str:
    sec = int(sec)
    if sec < 60:
        return "不到 1 分钟"
    if sec < 3600:
        return f"约 {round(sec / 60)} 分钟"
    return f"约 {sec // 3600} 小时 {(sec % 3600) // 60} 分"


def _p(out: Any, *parts: str) -> Path:
    return Path(out).joinpath(*parts)


def card_path(out: Any, asset: str) -> Path:
    return _p(out, CARDS, f"{asset}.json")


def _kill_tree(proc: subprocess.Popen) -> None:
    """结束启动器及其子进程（Windows 上直接 kill 会留下 node 子进程）。"""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=15)
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


# ── 输出目录的记录 ─────────────────────────────────────────────────────────────

def load_session(out: Any) -> dict | None:
    s = _jload(_p(out, INTERNAL, SESSION), None)
    return s if isinstance(s, dict) else None


def write_session(out: Any, **fields: Any) -> dict:
    s = load_session(out) or {}
    s.update(fields)
    s["updated"] = _now()
    _jdump(_p(out, INTERNAL, SESSION), s)
    return s


def resolve_root(out: str | None, root: str | None) -> tuple[Path, dict | None]:
    """脚本调用方给 --root 或 --out 二选一；--out 从出卡记录里反查逆向根目录。"""
    if root:
        return Path(root), (load_session(out) if out else None)
    if not out:
        raise ParamError("要给 --root（逆向产出根目录），或给 --out（出卡时用的输出目录）")
    s = load_session(out)
    if not s or not s.get("root"):
        raise ParamError(f"{out} 里没有出卡记录（_internal/session.json）——先运行 distill.py read")
    return Path(s["root"]), s


def load_model(root: Any, asset: str) -> tuple[dict | None, str]:
    path = _p(root, asset, F.DRAFT_NAME)
    if not path.is_file():
        return None, "找不到逆向知识草案"
    draft, reason = F.load_draft(path)
    if draft is None:
        return None, reason
    return M.build(draft, asset), ""


def check_asset(root: Any, out: Any, asset: str) -> tuple[bool, list[str], dict | None]:
    """卡 × 草稿的校验。返回 (是否通过, 问题清单, 资产模型)。"""
    model, reason = load_model(root, asset)
    if model is None:
        return False, [f"逆向草稿不可用：{reason}"], None
    path = card_path(out, asset)
    if not path.is_file():
        return False, ["卡片文件不存在"], model
    card, reason = C.load_card(path)
    if card is None:
        return False, [reason], model
    errs = C.check_card(card, model)
    return not errs, errs, model


def last_error(out: Any, asset: str) -> str:
    """上一次尝试没通过校验的原因；没有就返回空串。"""
    rec = (_jload(_p(out, INTERNAL, PROGRESS), {}) or {}).get("assets", {}).get(asset)
    if not isinstance(rec, dict) or rec.get("status") == "done" or not rec.get("attempts"):
        return ""
    if not rec.get("error"):
        return ""
    return f"上次（第 {rec['attempts']} 次尝试）没通过校验：" + "；".join(
        f"{i + 1}) {e}" for i, e in enumerate(rec.get("errors") or [rec["error"]]))


# ── 跨资产事实索引 ─────────────────────────────────────────────────────────────

def build_table_index(root: Path, cache: Path, force: bool = False) -> dict:
    """每张表被哪些资产读、哪些资产写。按根目录与资产数判缓存，变了重建。"""
    items = F.discover_drafts(root)
    stamp = {"root": str(root.resolve()), "n": len(items)}
    if not force and cache.is_file():
        old = _jload(cache, None)
        if isinstance(old, dict) and all((old.get("stamp") or {}).get(k) == v for k, v in stamp.items()):
            return old
    tables: dict[str, dict[str, list]] = {}
    bad = 0
    for i, (asset, path) in enumerate(items, 1):
        draft, _ = F.load_draft(path)
        if draft is None:
            bad += 1
            continue
        reads, writes = set(), set()
        for t in draft["topology"]["steps"]:
            if not isinstance(t, dict):
                continue
            w = F._norm_table(t.get("target_table_full"))
            if w:
                writes.add(w)
            reads.update(F._norm_table(x) for x in (t.get("all_tables_from_sql") or []) if isinstance(x, str))
        for w in writes:
            tables.setdefault(w, {"r": [], "w": []})["w"].append(asset)
        for r in reads - writes:
            if r:
                tables.setdefault(r, {"r": [], "w": []})["r"].append(asset)
        if i % 500 == 0:
            print(f"  建立跨资产索引：{i}/{len(items)}")
    index = {"stamp": {**stamp, "built": _now()}, "tables": tables, "bad": bad}
    _jdump(cache, index)
    return index


# ── 启动器 ─────────────────────────────────────────────────────────────────────

def resolve_runner(arg: Any) -> list[str]:
    """agent 启动器：--runner > 环境变量 DISTILL_RUNNER > nga（内网包壳）> opencode。
    可以带参数；含空格的路径用引号包住。给列表（出卡记录里存的形态）就原样用。
    Windows 下 npm 装的是 .cmd，按 PATHEXT 解析成完整路径。"""
    if isinstance(arg, (list, tuple)):
        parts = [str(x) for x in arg]
    else:
        spec = (str(arg or "")).strip() or os.environ.get("DISTILL_RUNNER", "").strip()
        if not spec:
            exe = shutil.which("nga") or shutil.which("opencode")
            if not exe:
                raise ParamError("未找到 agent 启动器（先找 nga，再找 opencode）。确认已安装并在 PATH，"
                                 "或用 --runner 指定启动器")
            spec = exe
        parts = shlex.split(spec, posix=(os.name != "nt"))
    if not parts:
        raise ParamError("--runner 不能为空")
    if not Path(parts[0]).exists() and not shutil.which(parts[0]):
        raise ParamError(f"启动器不存在：{parts[0]}")
    return parts


def build_cmd(runner: list[str], command: str, title: str, run_args: str, message: list[str]) -> list[str]:
    """评测同款起调形态：run --command <命令> --title <标题> [附加参数] <参数…>。不带 --format json。"""
    return [*runner, "run", "--command", command, "--title", title,
            *shlex.split(run_args or "", posix=(os.name != "nt")), *message]


# ── 阅读员任务书 ───────────────────────────────────────────────────────────────

def task_file(out: Any, asset: str) -> Path:
    return _p(out, INTERNAL, TASKS, f"{asset}.txt")


def write_task(out: Any, asset: str, retry_errors: list[str]) -> None:
    """每次尝试前写：阅读员的全部指令都在这一份里（含绝对路径），不依赖 skill 目录的读权限。"""
    s = load_session(out) or {}
    out = Path(out)
    script = s.get("script") or str(SCRIPT)
    q = lambda p: f'"{p}"'  # noqa: E731
    # 用启动调度器的那个解释器：机器上可能只有 py 没有 python
    base = f'{q(s.get("python") or sys.executable)} {q(script)}'
    o = q(out)
    L = [
        f"你在做一次非交互的代码阅读任务：只读存量资产 {asset} 的加工代码，写一张“资产卡”。"
        "严格按下面六步做，不要扩展范围。",
        "",
        "1. 读完整读法（必读：每个字段怎么写、好坏例子）：",
        f"   {base} peek guide",
        "2. 取卡片模板（卡片结构的唯一来源，不得自编结构）：",
        f"   {base} peek template",
        "3. 按读法把这读完——先总览，再按执行顺序逐条规则看；长规则先看公用表表达式再看主查询，分段看：",
        f"   {base} peek overview --out {o} --asset {asset}",
        f"   {base} peek rule --out {o} --asset {asset} --rule R0001 [--part ctes|main] [--lines 100-300]",
        f"   {base} peek fields --out {o} --asset {asset} [--rule R0001] [--find 关键词]",
        f"   {base} peek comments --out {o} --asset {asset}",
        "   （规则号以总览为准，R0001 只是示例。）",
        f"4. 把卡写到：{q(card_path(out, asset))}",
        "   用写文件工具写，内容是 UTF-8 的 JSON。",
        "5. 自检，必须到“通过”：",
        f"   {base} check --out {o} --asset {asset}",
        "   不通过就按提示改卡再检，最多 5 轮。",
        "6. 完成后只回复一行：卡片路径与校验结果。",
        "",
        "纪律：只通过上面的 peek 命令看内容——不读逆向产出的 JSON 原文，不自写脚本，不改 cards/ 以外的任何文件，"
        "不调用 question 工具；拿不准的写进卡片的 unclear 字段，不要因此停下。",
    ]
    if retry_errors:
        L += ["", "注意：上一次尝试没有通过校验，原因如下。卡片文件可能已经存在，在它的基础上改："]
        L += [f"- {e}" for e in retry_errors]
    path = task_file(out, asset)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


# ── 调度 ───────────────────────────────────────────────────────────────────────

def read_list(path: Path) -> list[str]:
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise ParamError(f"读不了清单文件：{e.__class__.__name__}")
    names: list[str] = []
    for line in raw.splitlines():
        t = line.strip().strip('"')
        if t and not t.startswith("#") and t not in names:
            names.append(t)
    if not names:
        raise ParamError("清单文件是空的")
    return names


def _shard_of(name: str, k: int, n: int) -> bool:
    return int(hashlib.sha1(name.encode("utf-8")).hexdigest(), 16) % n == k - 1


def _lock_path(out: Any) -> Path:
    return _p(out, INTERNAL, LOCK)


def _lock_alive(out: Any) -> str:
    """另一个出卡进程还在跑时返回描述，否则空串。靠心跳判活，不靠进程号（跨平台）。"""
    info = _jload(_lock_path(out), {})
    try:
        age = (datetime.now() - datetime.fromisoformat(info.get("heartbeat", ""))).total_seconds()
    except (TypeError, ValueError):
        return ""
    return f"心跳在 {int(age // 60)} 分钟前" if age < LOCK_STALE_SECONDS else ""


def _touch_lock(out: Any, started: str) -> None:
    _jdump(_lock_path(out), {"pid": os.getpid(), "started": started, "heartbeat": _now()})


def _load_history(out: Any) -> dict:
    h = _jload(_p(out, INTERNAL, TIMINGS), {})
    return h if isinstance(h, dict) and isinstance(h.get("n"), int) else {"n": 0, "total": 0.0, "max": 0.0}


class _Run:
    def __init__(self, root: Path, out: Path, jobs: int, runner: list[str], run_args: str, cwd: Path,
                 timeout: float, max_attempts: int):
        self.root, self.out, self.jobs, self.runner, self.run_args = root, out, jobs, runner, run_args
        self.cwd, self.timeout, self.max_attempts = cwd, timeout, max_attempts
        self.state: dict[str, dict] = {}
        self.queue: deque[str] = deque()
        self.procs: set[subprocess.Popen] = set()
        self.durations: list[float] = []
        self.permission_hits: list[str] = []
        self.history = _load_history(out)
        self.stop = False
        self.started = ""
        self._lock = threading.Lock()
        self._last_flush = 0.0
        self._log_dir = _p(out, INTERNAL, LOGS)
        self._log_dir.mkdir(parents=True, exist_ok=True)

    # 状态与进度 ──
    def _counts(self) -> tuple[int, int, int, int]:
        c = Counter(r["status"] for r in self.state.values())
        return c["done"], c["failed"], c["running"], c["pending"]

    def _eta(self) -> str:
        samples = list(self.durations)
        if self.history["n"]:
            samples += [self.history["total"] / self.history["n"]] * self.history["n"]
        if len(samples) < ETA_MIN_SAMPLES:
            return "预计剩余：—（完成 5 个后给出）"
        mean = sum(samples) / len(samples)
        left = len(self.queue) + sum(1 for r in self.state.values() if r["status"] == "running")
        return f"预计剩余：{_eta(left * mean / self.jobs)}（按平均 {_dur(mean)} 估算）"

    def _progress(self) -> str:
        done, failed, running, pending = self._counts()
        L = ["存量设计蒸馏·出资产卡",
             f"更新时间：{_now()}",
             f"资产总数 {len(self.state)} ｜ 已完成 {done} ｜ 失败 {failed} ｜ 进行中 {running} ｜ 待跑 {pending} ｜ 并发 {self.jobs}",
             self._eta()]
        if self.stop:
            L.append("状态：已中断——再运行一次会接着跑没完成的")
        bad = sorted(a for a, r in self.state.items() if r["status"] == "failed")
        if bad:
            L.append(f"失败 {len(bad)} 个（清单见 progress.json）：{'、'.join(bad[:20])}{'…' if len(bad) > 20 else ''}")
        return "\n".join(L)

    def _flush(self, force: bool = False) -> None:
        if not force and time.monotonic() - self._last_flush < 2:
            return
        self._last_flush = time.monotonic()
        _jdump(_p(self.out, INTERNAL, PROGRESS), {"updated": _now(), "assets": self.state})
        _p(self.out, PROGRESS_TXT).write_text(self._progress() + "\n", encoding="utf-8")
        _touch_lock(self.out, self.started)

    def _event(self, asset: str, ok: bool) -> None:
        done, failed, running, _ = self._counts()
        print(f"[{done}/{len(self.state)}] {'完成' if ok else '失败'} {asset} 用时{_dur(self.state[asset].get('seconds', 0))}"
              f"｜进行中 {running}｜失败 {failed}｜{self._eta()}", flush=True)

    # 单个资产的一次尝试。状态落盘只由主循环做；这里只改自己这一个资产的记录，
    # 且键集在起步时建全（只换值不增键）——主循环序列化时不会撞上字典变大。
    def _attempt(self, asset: str) -> bool:
        rec = self.state[asset]
        t0, spent_before = time.monotonic(), rec["seconds"]
        rec.update(status="running", attempts=rec["attempts"] + 1, started=_now())
        model, reason = load_model(self.root, asset)
        if model is None:
            rec.update(errors=[f"逆向草稿不可用：{reason}"], error=f"逆向草稿不可用：{reason}", fatal=True)
            return False
        write_task(self.out, asset, list(rec.get("errors") or []))
        cmd = build_cmd(self.runner, READ_COMMAND, f"distill {asset}", self.run_args, [str(self.out), asset])
        with open(self._log_dir / f"{asset}.log", "a", encoding="utf-8") as log:
            log.write(f"\n===== {_now()} 第 {rec['attempts']} 次尝试 =====\n$ {' '.join(cmd)}\n")
            log.flush()
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, cwd=str(self.cwd),
                                        text=True, encoding="utf-8", errors="replace",
                                        start_new_session=(os.name != "nt"))
            except OSError as e:
                rec.update(errors=[f"启动器起不来：{e}"], error=f"启动器起不来：{e}", fatal=True)
                return False
            with self._lock:
                self.procs.add(proc)
            tail: deque[str] = deque(maxlen=40)

            def pump() -> None:
                try:
                    for line in proc.stdout:  # type: ignore[union-attr]
                        log.write(line)
                        tail.append(line)
                except Exception:
                    pass

            th = threading.Thread(target=pump, daemon=True)
            th.start()
            timed_out = False
            try:
                proc.wait(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(proc)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
            th.join(timeout=5)
            with self._lock:
                self.procs.discard(proc)
        elapsed = time.monotonic() - t0
        rec["seconds"] = round(spent_before + elapsed, 1)
        ok, errs, _ = check_asset(self.root, self.out, asset)
        if ok:
            rec.update(errors=[], error="")
            self.durations.append(elapsed)
            return True
        problems = list(errs)
        if timed_out:
            problems.insert(0, f"超过 {int(self.timeout)} 秒没结束，进程已被终止")
        elif proc.returncode:
            problems.insert(0, f"启动器退出码 {proc.returncode}")
        if not card_path(self.out, asset).is_file() and _PERMISSION_RE.search("".join(tail)):
            self.permission_hits.append(asset)
            problems.append("输出里有 permission/denied 字样")
        if not card_path(self.out, asset).is_file():
            lines = [ln.strip() for ln in tail if ln.strip()]
            if lines:
                problems.insert(1, "启动器输出末尾：" + " ｜ ".join(ln[:160] for ln in lines[-2:]))
        rec.update(errors=problems[:ERRORS_SHOWN], error="；".join(problems[:ERRORS_SHOWN]))
        return False

    # 主循环 ──
    def execute(self) -> int:
        self.started = self.started or _now()
        ex = ThreadPoolExecutor(max_workers=self.jobs)
        futs: dict = {}

        def fill() -> int:
            n = 0
            while len(futs) < self.jobs and self.queue and not self.stop:
                asset = self.queue.popleft()
                futs[ex.submit(self._attempt, asset)] = asset
                n += 1
            return n

        interrupted = False
        self._flush(force=True)
        fill()
        try:
            while futs:
                done, _ = wait(list(futs), timeout=15, return_when=FIRST_COMPLETED)
                for f in done:
                    asset = futs.pop(f)
                    try:
                        ok = f.result()
                    except Exception as e:  # 调度自身出错：记到该资产，不拖垮整批
                        ok = False
                        self.state[asset].update(error=f"调度内部错误：{e.__class__.__name__}: {e}",
                                                 errors=[f"调度内部错误：{e.__class__.__name__}"])
                    rec = self.state[asset]
                    if ok:
                        rec.update(status="done", finished=_now())
                        self._event(asset, True)
                        continue
                    if not rec["fatal"] and rec["attempts"] < self.max_attempts and not self.stop:
                        rec["status"] = "pending"
                        self.queue.append(asset)
                        print(f"  {asset} 第 {rec['attempts']} 次没通过，稍后重试：{rec['error'][:200]}", flush=True)
                    else:
                        rec.update(status="failed", finished=_now())
                        self._event(asset, False)
                self._flush()
                if fill():
                    self._flush(force=True)
        except KeyboardInterrupt:
            interrupted = True
            self.stop = True
            print("\n收到中断：不再起新的，正在结束进行中的进程…", flush=True)
            with self._lock:
                running = list(self.procs)
            for p in running:
                _kill_tree(p)
            for f in list(futs):
                futs.pop(f)
                try:
                    f.result()
                except Exception:
                    pass
        finally:
            ex.shutdown(wait=True)
        for rec in self.state.values():
            if rec["status"] == "running":
                rec["status"] = "pending"
        for asset in list(self.queue):
            self.state[asset]["status"] = "pending"
        self._flush(force=True)
        return 130 if interrupted else 0

    def write_review(self, scope: list[str]) -> None:
        """全部已出卡片的可读渲染（含名称，仅内网）。"""
        L = ["# 资产卡汇总（仅内网，含名称，勿拍照）", ""]
        for asset in scope:
            path = card_path(self.out, asset)
            if path.is_file():
                card, _ = C.load_card(path)
                L += [C.render(card), "", "---", ""]
        _p(self.out, REVIEW).write_text("\n".join(L), encoding="utf-8")

    def save_history(self) -> None:
        if not self.durations:
            return
        h = self.history
        total = h["total"] + sum(self.durations)
        n = h["n"] + len(self.durations)
        _jdump(_p(self.out, INTERNAL, TIMINGS),
               {"n": n, "total": round(total, 1), "max": round(max(h["max"], max(self.durations)), 1)})


def _parse_shard(spec: str) -> tuple[int, int]:
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", spec or "")
    if not m:
        raise ParamError("--shard 的格式是 序号/总数，如 1/3")
    k, n = int(m.group(1)), int(m.group(2))
    if n < 1 or not 1 <= k <= n:
        raise ParamError("--shard 的序号要从 1 到总数")
    return k, n


def cmd_read(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="出资产卡：逐资产起阅读员（无界面 run），可续跑")
    ap.add_argument("--root", required=True, help="逆向产出根目录")
    ap.add_argument("--out", default="", help="输出目录（缺省=根目录同级的 <根目录名>_cards）")
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help=f"一波同时跑几个（缺省 {DEFAULT_JOBS}）")
    ap.add_argument("--list", default="", help="只跑清单里的资产：文件，一行一个资产文件夹名")
    ap.add_argument("--shard", default="", help="按资产名哈希切分：序号/总数，供多个输出目录并行")
    ap.add_argument("--limit", type=int, default=0, help="本次最多跑几个没完成的（试跑用）")
    ap.add_argument("--runner", default="", help="agent 启动器（缺省：环境变量 DISTILL_RUNNER > nga > opencode）")
    ap.add_argument("--run-args", default="", help='启动器附加参数，如 "--auto"')
    ap.add_argument("--cwd", default="", help="启动器的工作目录（缺省=逆向产出根目录的上一级）")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help=f"单个资产一次尝试的上限秒数（缺省 {DEFAULT_TIMEOUT}）")
    ap.add_argument("--retries", type=int, default=DEFAULT_RETRIES, help=f"没通过校验最多重试几次（缺省 {DEFAULT_RETRIES}）")
    ap.add_argument("--retry-failed", action="store_true", help="把之前标了失败的资产也重新排队")
    ap.add_argument("--force", action="store_true", help="无视出卡锁（确认没有别的进程在跑时用）")
    args = ap.parse_args(argv)
    try:
        return _read(args)
    except ParamError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2


def _read(args: argparse.Namespace) -> int:
    # 启动器的工作目录不是调度器的工作目录：路径一律先转成绝对路径再往下传
    root = Path(args.root).resolve()
    out = (Path(args.out) if args.out else root.parent / f"{root.name}_cards").resolve()
    if not root.is_dir():
        raise ParamError(f"逆向产出根目录不存在：{root}")
    if " " in str(out):
        raise ParamError("输出目录的路径里有空格，命令行参数传不了——换一个不带空格的目录")
    if args.jobs < 1:
        raise ParamError("--jobs 至少是 1")
    items = dict(F.discover_drafts(root))
    if not items:
        raise ParamError(F.no_draft_hint(root))
    selected = sorted(items)
    if args.list:
        names = read_list(Path(args.list))
        missing = [n for n in names if n not in items]
        if missing:
            print(f"[提示] 清单里有 {len(missing)} 个名字在根目录下找不到，已跳过：{'、'.join(missing[:10])}", file=sys.stderr)
        selected = [n for n in names if n in items]
        if not selected:
            raise ParamError("清单里的资产在根目录下一个都没找到")
    if args.shard:
        k, n = _parse_shard(args.shard)
        selected = [a for a in selected if _shard_of(a, k, n)]
    cwd = (Path(args.cwd) if args.cwd else root.parent).resolve()
    if not cwd.is_dir():
        raise ParamError(f"启动器的工作目录不存在：{cwd}")
    runner = resolve_runner(args.runner)
    max_attempts = args.retries + 1

    _p(out, CARDS).mkdir(parents=True, exist_ok=True)
    internal = _p(out, INTERNAL)
    internal.mkdir(parents=True, exist_ok=True)
    old = load_session(out)
    if old and old.get("root") and Path(old["root"]) != root:
        raise ParamError(f"这个输出目录之前用于另一个逆向根目录（{old['root']}）——换一个输出目录")
    alive = _lock_alive(out)
    if alive and not args.force:
        raise ParamError(f"另一个出卡进程可能还在跑（{alive}）。确认它已经停了，再加 --force")
    started = _now()
    _touch_lock(out, started)
    try:
        return _read_locked(args, root, out, cwd, runner, internal, selected, max_attempts, started)
    finally:
        _lock_path(out).unlink(missing_ok=True)      # 中途异常也不留锁


def _read_locked(args: argparse.Namespace, root: Path, out: Path, cwd: Path, runner: list[str],
                 internal: Path, selected: list[str], max_attempts: int, started: str) -> int:
    write_session(out, root=str(root), cwd=str(cwd), script=str(SCRIPT), python=sys.executable,
                  runner=runner, run_args=args.run_args, jobs=args.jobs, scope=selected)
    print("建立跨资产索引…")
    build_table_index(root, internal / TABLE_INDEX)

    # 起步状态：卡在且校验通过=完成；上次已失败且没让重试=仍算失败；其余=待跑（尝试次数接着上次算）
    run = _Run(root, out, args.jobs, runner, args.run_args, cwd, args.timeout, max_attempts)
    run.started = started
    saved = (_jload(internal / PROGRESS, {}) or {}).get("assets", {})
    for asset in selected:
        prev = saved.get(asset) if isinstance(saved.get(asset), dict) else {}
        attempts = 0 if args.retry_failed else int(prev.get("attempts") or 0)
        run.state[asset] = {"status": "pending", "attempts": attempts,
                            "seconds": float(prev.get("seconds") or 0.0), "errors": [], "error": "",
                            "started": "", "finished": "", "fatal": False}
        if not args.retry_failed and prev.get("status") == "failed":
            run.state[asset].update(status="failed", error=prev.get("error") or "之前失败",
                                    errors=list(prev.get("errors") or []))
    for asset in selected:
        if run.state[asset]["status"] == "pending" and card_path(out, asset).is_file() \
                and check_asset(root, out, asset)[0]:
            run.state[asset]["status"] = "done"
    pending = [a for a in selected if run.state[a]["status"] == "pending"]
    if args.limit > 0:
        pending = pending[:args.limit]
    run.queue.extend(pending)

    done, failed, _, _ = run._counts()
    history = run.history
    cmd_preview = " ".join(build_cmd(runner, READ_COMMAND, "distill <资产>", args.run_args, ["<输出目录>", "<资产>"]))
    print(f"逆向产出：{root}")
    print(f"输出目录：{out}")
    print(f"资产：{len(selected)} 个｜已完成 {done}｜失败 {failed}｜本次要跑 {len(pending)}"
          + ("（受 --limit 限制）" if args.limit and len(pending) == args.limit else ""))
    print(f"启动器：{cmd_preview}")
    print(f"并发 {args.jobs}｜单次超时 {int(args.timeout)} 秒｜每资产最多尝试 {max_attempts} 次")
    if pending and history["n"] >= ETA_MIN_SAMPLES:
        print(f"预计本次：{_eta(len(pending) * history['total'] / history['n'] / args.jobs)}"
              f"（按以往 {history['n']} 个的平均用时 {_dur(history['total'] / history['n'])}）")
    print("跑完的标志是本窗口打印总结。中途关掉也没关系：再运行一次只补没完成的。\n")

    code = run.execute() if pending else 0
    done, failed, running, left = run._counts()
    run.write_review(selected)
    run.save_history()
    _p(out, PROGRESS_TXT).write_text(run._progress() + "\n", encoding="utf-8")
    print("\n===== 总结 =====")
    print(f"资产 {len(selected)} 个｜完成 {done}｜失败 {failed}｜没跑 {left + running}"
          + ("｜被中断，再运行一次接着跑" if code == 130 else ""))
    if failed:
        bad = sorted(a for a in selected if run.state[a]["status"] == "failed")
        for a in bad[:20]:
            print(f"  失败 {a}：{run.state[a].get('error', '')[:300]}")
        if len(bad) > 20:
            print(f"  …另有 {len(bad) - 20} 个，见 progress.json")
    if run.permission_hits:
        print(f"\n提示：{len(run.permission_hits)} 个资产的输出像是权限被拒。{_PERMISSION_HINT}")
    print(f"\n逐卡可读版：{_p(out, REVIEW)}（含名称，仅内网）")
    print(f"逐资产日志：{_p(out, INTERNAL, LOGS)}")
    if code != 130 and not failed and not left and not running:
        print("下一步：双击 distill.bat 选 2，出试点小结（总表可出网、遮名卡片、AI 小结）。")
    return code if code == 130 else (1 if failed else 0)


# ── 进度 ───────────────────────────────────────────────────────────────────────

def cmd_status(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="看出卡进度（读进度文件，不起任何进程）")
    ap.add_argument("--out", required=True, help="输出目录")
    args = ap.parse_args(argv)
    s = load_session(args.out)
    if not s:
        print(f"[错误] {args.out} 里没有出卡记录（_internal/session.json）——先运行 distill.py read", file=sys.stderr)
        return 2
    txt = _p(args.out, PROGRESS_TXT)
    print(f"逆向产出：{s.get('root', '—')}")
    if alive := _lock_alive(args.out):
        print(f"出卡进程：在跑（{alive}）")
    print(txt.read_text(encoding="utf-8") if txt.is_file() else "还没开始跑。")
    return 0


# ── 试点：总表、遮名、小结 ─────────────────────────────────────────────────────

def _scope(out: Any) -> list[str]:
    s = load_session(out) or {}
    scope = s.get("scope")
    return sorted(scope) if isinstance(scope, list) and scope else sorted(
        p.stem for p in _p(out, CARDS).iterdir() if p.suffix == ".json")


def _cards_present(out: Any) -> list[str]:
    """输出目录里实际有的卡（合并过卡片目录时可能多于出卡时的范围）。"""
    return sorted(p.stem for p in _p(out, CARDS).iterdir() if p.suffix == ".json")


def _codes(assets: list[str]) -> dict[str, str]:
    return {a: f"资产{i:02d}" for i, a in enumerate(sorted(assets), 1)}


def _card(out: Any, asset: str) -> dict | None:
    path = card_path(out, asset)
    if not path.is_file():
        return None
    return C.load_card(path)[0]


def cmd_digest(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="试点总表：每张卡一行，资产用代号，可出网")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--compare", default="", help="第二遍阅读所在的输出目录（同批资产读两遍时比对）")
    args = ap.parse_args(argv)
    try:
        root, _ = resolve_root(args.out, "")
    except ParamError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    scope = _scope(out)
    codes = _codes(scope)
    saved = (_jload(_p(out, INTERNAL, PROGRESS), {}) or {}).get("assets", {})
    rows, depth_c, strat_c, durs = [], Counter(), Counter(), []
    attempts = retries = retried = 0
    for a in scope:
        card = _card(out, a)
        model, _ = load_model(root, a)
        rec = saved.get(a) if isinstance(saved.get(a), dict) else {}
        attempts += rec.get("attempts", 0)
        if rec.get("attempts", 0) > 1:
            retries += rec["attempts"] - 1
            retried += 1
        if rec.get("seconds"):
            durs.append(rec["seconds"])
        if card is None:
            rows.append(f"| {codes[a]} | — | — | 未出卡 | — | — | — |")
            continue
        depth = ((card.get("split") or {}) if isinstance(card.get("split"), dict) else {}).get("depth")
        label = M.DEPTH_LABEL.get(depth, "—")
        depth_c[label] += 1
        strategy = model["strategy"] if model else "—"
        strat_c[strategy] += 1
        scen = card.get("scenarios") if isinstance(card.get("scenarios"), list) else []
        steps = card.get("steps") if isinstance(card.get("steps"), list) else []
        unc = card.get("unclear") if isinstance(card.get("unclear"), list) else []
        n_all = len(model["all_codes"]) if model else "—"
        rows.append(f"| {codes[a]} | {len(model['select_codes']) if model else '—'}/{n_all} | {strategy} | {label} "
                    f"| {len(steps)} | {len(scen)} | {len(unc)} |")
    done = sum(1 for a in scope if _card(out, a) is not None)
    failed = sum(1 for a in scope if isinstance(saved.get(a), dict) and saved[a].get("status") == "failed")
    L = ["# 资产卡试点总表", "",
         f"卡片 {done}/{len(scope)}（失败 {failed}，未出 {len(scope) - done - failed}）｜"
         f"尝试共 {attempts} 次，其中重试 {retries} 次（涉及 {retried} 个资产）", "",
         "| 代号 | 规则 加工/全部 | 加工方式 | 拆的深度 | 步骤数 | 场景词 | 说不清 |",
         "|---|---|---|---|---|---|---|"] + rows
    if durs:
        L += ["", f"耗时：平均 {_dur(sum(durs) / len(durs))}，最长 {_dur(max(durs))}，最短 {_dur(min(durs))}"]
    if depth_c:
        L.append("拆的深度：" + "、".join(f"{k} {v}" for k, v in depth_c.most_common()))
    if strat_c:
        L.append("加工方式：" + "、".join(f"{k} {v}" for k, v in strat_c.most_common()))
    if args.compare:
        L += ["", _compare(out, Path(args.compare), scope, codes)]
    peeks = _peek_calls(out, scope)
    if peeks:
        L.append(f"每资产的查询次数：平均 {peeks} 次（从日志里数，尽力而为）")
    text = "\n".join(L)
    leaks = C.ascii_leaks(text)
    _jdump(_p(out, INTERNAL, DIGEST_MAP), {"代号→资产": {v: k for k, v in codes.items()}})
    (out / DIGEST).write_text(("> 不可出网：有未遮掉的英文标识符\n\n" if leaks else "") + text + "\n", encoding="utf-8")
    print(text)
    if leaks:
        print(f"\n[警告] 总表里有英文标识符，不可出网：{'、'.join(leaks)}", file=sys.stderr)
        return 1
    print(f"\n已写入 {out / DIGEST}（按构造不含名称；中文业务词拍照前扫一眼）")
    return 0


def _compare(out: Path, other: Path, scope: list[str], codes: dict[str]) -> str:
    """同批资产读两遍：拆的深度与步骤数是否一致。"""
    def fact(o: Path, a: str) -> tuple | None:
        card = _card(o, a)
        if card is None:
            return None
        split = card.get("split") if isinstance(card.get("split"), dict) else {}
        steps = card.get("steps") if isinstance(card.get("steps"), list) else []
        return split.get("depth"), len(steps)

    pairs = [(a, fact(out, a), fact(other, a)) for a in scope]
    both = [(a, x, y) for a, x, y in pairs if x and y]
    if not both:
        return "两遍比对：第二遍目录里没有同一批资产的卡"
    same_depth = [a for a, x, y in both if x[0] == y[0]]
    same_steps = [a for a, x, y in both if x[1] == y[1]]
    diff = [codes[a] for a, x, y in both if x != y]
    return (f"两遍比对（第二遍 {len(both)} 张）：拆的深度一致 {len(same_depth)}/{len(both)}，"
            f"步骤数一致 {len(same_steps)}/{len(both)}"
            + (f"；不一致：{'、'.join(diff)}" if diff else "；全部一致"))


def _peek_calls(out: Path, scope: list[str]) -> float:
    """日志里出现 peek 的行数，按资产平均。启动器的输出格式不定，数不到就返回 0。"""
    total = n = 0
    for a in scope:
        log = _p(out, INTERNAL, LOGS, f"{a}.log")
        if not log.is_file():
            continue
        try:
            hits = sum(1 for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                       if "distill.py" in line and " peek " in line and not line.startswith("$ "))
        except OSError:
            continue
        total += hits
        n += 1
    return round(total / n, 1) if n and total else 0.0


def write_masked(out: Any, assets: list[str]) -> tuple[Path, list[str]]:
    """遮名卡片汇总：资产用代号，英文标识符换成 名1、名2…。返回 (文件, 没遮掉的英文标识符)。"""
    out = Path(out)
    codes = _codes(assets)
    L = ["# 遮名资产卡", "",
         "（“资产”后面带数字的是资产代号，“名”后面带数字的是被遮掉的表名或字段名——按“某张表/某个字段”理解。规则号保留。）", ""]
    for a in sorted(assets):
        card = _card(out, a)
        if card is not None:
            L += [f"## {codes[a]}", C.mask_text(C.render(card)).split("\n", 1)[1].lstrip(), ""]
    text = "\n".join(L)
    _jdump(_p(out, INTERNAL, DIGEST_MAP), {"代号→资产": {v: k for k, v in codes.items()}})
    path = _p(out, INTERNAL, MASKED_CARDS)
    path.write_text(text, encoding="utf-8")
    return path, C.ascii_leaks(text)


def cmd_mask(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把资产卡遮名后导出（挑几张给外人看时用）")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--assets", nargs="*", default=[], help="要导出的资产目录名；不给=全部已出的卡")
    args = ap.parse_args(argv)
    assets = args.assets or [a for a in _scope(args.out) if _card(args.out, a) is not None]
    if not assets:
        print("[错误] 没有可导出的卡", file=sys.stderr)
        return 2
    path, leaks = write_masked(args.out, assets)
    print(f"已写入 {path}（{len(assets)} 张）")
    if leaks:
        print(f"[警告] 有没遮掉的英文标识符：{'、'.join(leaks)}——拍照前删掉", file=sys.stderr)
        return 1
    print("英文标识符已全部换成代号；中文业务词脚本认不出来，拍照前扫一眼。")
    return 0


def cmd_summarize(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="试点小结：遮名卡片交给一次无界面 run，写候选码表与质量自评")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--runner", default="", help="agent 启动器（缺省同 read）")
    ap.add_argument("--run-args", default="", help='启动器附加参数，如 "--auto"；缺省沿用出卡时的')
    ap.add_argument("--timeout", type=float, default=SUMMARY_TIMEOUT, help=f"上限秒数（缺省 {SUMMARY_TIMEOUT}）")
    args = ap.parse_args(argv)
    try:
        return _summarize(args)
    except ParamError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2


def _summarize(args: argparse.Namespace) -> int:
    out = Path(args.out)
    s = load_session(out)
    if not s:
        raise ParamError(f"{out} 里没有出卡记录——先运行 distill.py read")
    assets = [a for a in _cards_present(out) if _card(out, a) is not None]
    if not assets:
        raise ParamError("这个输出目录里还没有卡")
    if len(assets) > SUMMARY_MAX_CARDS:
        raise ParamError(f"已有 {len(assets)} 张卡，小结只用于试点规模（上限 {SUMMARY_MAX_CARDS} 张）——全量的归纳等码表定后另做")
    path, leaks = write_masked(out, assets)
    if leaks:
        print(f"[警告] 遮名卡片里有没遮掉的英文标识符：{'、'.join(leaks)}", file=sys.stderr)
    runner = resolve_runner(args.runner or s.get("runner") or "")
    run_args = args.run_args or s.get("run_args") or ""
    cwd = Path(s.get("cwd") or Path(s["root"]).parent)
    cmd = build_cmd(runner, SUMMARY_COMMAND, "distill-小结", run_args, [str(out)])
    summary = _p(out, SUMMARY)
    summary.unlink(missing_ok=True)
    print(f"卡片 {len(assets)} 张已遮名：{path}")
    print(f"启动器：{' '.join(cmd)}\n")
    log_path = _p(out, INTERNAL, LOGS, "_summarize.log")
    with open(log_path, "a", encoding="utf-8") as log:
        log.write(f"\n===== {_now()} =====\n$ {' '.join(cmd)}\n")
        log.flush()
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    cwd=str(cwd), text=True, encoding="utf-8", errors="replace",
                                    start_new_session=(os.name != "nt"))
            try:
                proc.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                _kill_tree(proc)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
                print(f"[错误] 小结超过 {int(args.timeout)} 秒没结束，已终止。日志：{log_path}", file=sys.stderr)
                return 1
            for line in proc.stdout:  # type: ignore[union-attr]
                log.write(line)
        except OSError as e:
            raise ParamError(f"启动器起不来：{e}")
    if not summary.is_file():
        print(f"[错误] 没有生成小结文件 {summary}（启动器退出码 {proc.returncode}）。日志：{log_path}", file=sys.stderr)
        return 1
    text = summary.read_text(encoding="utf-8-sig")
    leaks = C.ascii_leaks(text)
    if leaks:
        summary.write_text("> 不可出网：有英文标识符\n\n" + text, encoding="utf-8")
        print(f"[警告] 小结里有英文标识符，不可出网：{'、'.join(leaks)}", file=sys.stderr)
        return 1
    print(f"小结：{summary}（没有英文标识符；中文业务词拍照前扫一眼）\n")
    print(text)
    return 0
