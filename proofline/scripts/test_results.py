#!/usr/bin/env python3
"""Run a project's test commands and judge red / green by test id.

Test ids (UT-1, IT-2, API-3, E2E-4, VIS-5, PBT-6) must appear in each test's name, e.g.
  xUnit:      IT_2_AC_1_Submitting_a_valid_enquiry_creates_one_lead
  Playwright: test('E2E-4 AC-3: the visitor sees a thank-you message', ...)

Commands come from .factory/config.json "test_commands":
  [{"levels": ["unit", "integration", "api"], "cmd": "dotnet test ... --logger \"trx;LogFileName=r.trx\" --results-directory {out}",
    "cwd": ".", "report": "trx", "results": "{out}/*.trx", "timeout": 1800, "env": {}}]
`{out}` is a fresh folder per run under .factory/tmp/. `{files}` / `{ids}` are the selected test files and ids (ids as
one quoted argument, joined by |)
(empty: the command runs whole); `{port}` and $PROOFLINE_PORT are a free port. A command runs in its own
process group: on timeout the whole tree is killed and the run fails. A report at a fixed path is moved
aside first, and one this run did not write is refused (stale_reports). Each command records `seconds`.

  test_results.py run --cwd <project> [--levels unit,e2e] [--json out.json]
  test_results.py evaluate <results.json> <testplan.md> --mode red|green|task [--task T3]
Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import glob
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import checks  # noqa: E402

TEST_ID = re.compile(r"(?<![A-Za-z0-9])(UT|IT|API|E2E|VIS|PBT)[-_ ](\d+)(?![0-9])", re.IGNORECASE)

# A red test must fail because the behaviour is missing. These failures mean the harness is broken instead,
# and a test that fails for them would "turn green" for the wrong reason too.
WRONG_REASON = [
    ("it does not compile", re.compile(r"\berror CS\d{4}\b|\berror TS\d{4}\b|SyntaxError|IndentationError")),
    ("an import fails", re.compile(r"ModuleNotFoundError|ImportError|Cannot find module|Failed to (?:resolve|load) "
                                   r"(?:import|url)|Could not load file or assembly", re.I)),
    ("the app is not running", re.compile(r"ECONNREFUSED|ERR_CONNECTION_REFUSED|Connection refused|actively refused",
                                          re.I)),
    ("the browser is not installed", re.compile(r"Executable doesn't exist|browserType\.launch", re.I)),
    ("a fixture or setup step failed", re.compile(r"failed on setup|error at setup|fixture '?[\w-]+'? not found|"
                                                  r"(?:Class|Collection) fixture type|\"before(?:All|Each)\" hook",
                                                  re.I)),
]


def wrong_reason(message: str | None) -> str | None:
    for label, rx in WRONG_REASON:
        if message and rx.search(message):
            return label
    return None


def test_id(name: str) -> str | None:
    m = TEST_ID.search(name or "")
    return f"{m.group(1).upper()}-{int(m.group(2))}" if m else None


# --------------------------------------------------------------- parsers
def parse_junit(path: str) -> list[dict]:
    out = []
    root = ET.parse(path).getroot()
    for tc in root.iter("testcase"):
        name = tc.get("name") or ""
        cls = tc.get("classname") or ""
        status, msg = "passed", ""
        for child in tc:
            tag = child.tag.lower()
            if tag in ("failure", "error"):
                status = "failed"
                msg = f"{tag}: {child.get('type') or ''} {child.get('message') or ''} {(child.text or '')[:600]}".strip()
            elif tag == "skipped":
                status = "skipped"
        out.append({"name": f"{cls} {name}".strip(), "status": status, "message": msg[:800]})
    return out


def parse_trx(path: str) -> list[dict]:
    out = []
    root = ET.parse(path).getroot()
    for el in root.iter():
        if el.tag.endswith("UnitTestResult"):
            outcome = (el.get("outcome") or "").lower()
            status = {"passed": "passed", "failed": "failed", "error": "failed", "timeout": "failed",
                      "aborted": "failed"}.get(outcome, "skipped")
            msg = " ".join((m.text or "") for m in el.iter() if m.tag.endswith(("Message", "StackTrace")))
            out.append({"name": el.get("testName") or "", "status": status,
                        "message": (f"{outcome}: " + msg)[:800] if status == "failed" else ""})
    return out


PARSERS = {"junit": parse_junit, "trx": parse_trx}


# --------------------------------------------------------------- run
def load_commands(cwd: str) -> list[dict]:
    try:
        with open(os.path.join(cwd, ".factory", "config.json"), "r", encoding="utf-8") as f:
            return json.load(f).get("test_commands") or []
    except (OSError, ValueError):
        return []


def _kill_tree(p: subprocess.Popen) -> None:
    """Stop the command and everything it started (a dev server, browsers, workers), not only the shell."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=60)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        try:
            p.kill()
        except OSError:
            pass


def _exec(cmd: str, cwd: str, env: dict, timeout: int) -> tuple:
    """Run a shell command in its own process group. On timeout the whole tree is killed and the output is
    abandoned rather than waited for (children can hold the pipe open). Returns (exit, tail, seconds), where exit
    is the return code or "timeout"."""
    start = time.monotonic()
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", **kw)
    try:
        out, _ = p.communicate(timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(p)
        try:
            out, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            out = ""
        code = "timeout"
    return code, (out or "")[-1500:], round(time.monotonic() - start, 1)


def _quote(path: str) -> str:
    return f'"{path}"' if os.name == "nt" else shlex.quote(path)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _aside(pattern: str, out: str) -> list[str]:
    """Move earlier reports that match a fixed results path (outside this run's {out}) out of the way, so a
    command that dies before writing its report cannot be judged on the last run's file."""
    moved, here = [], os.path.normcase(os.path.abspath(out))
    for path in glob.glob(pattern):
        if os.path.normcase(os.path.abspath(path)).startswith(here):
            continue
        dest = os.path.join(os.path.dirname(out), "stale", os.path.basename(out))
        try:
            os.makedirs(dest, exist_ok=True)
            shutil.move(path, os.path.join(dest, os.path.basename(path)))
            moved.append(path)
        except OSError:
            pass
    return moved


WAVE_LEVELS = {"api", "e2e", "visual"}  # need a running app: proven once per wave, at the checkpoint
LOCK_NAME = "test-run.lock"
_HELD = False


def when(c: dict) -> str:
    """"task" (runs at task done) or "wave" (waits for the checkpoint). An explicit `when` wins."""
    if c.get("when") in ("task", "wave"):
        return c["when"]
    lv = set(c.get("levels") or [c.get("level", "unit")])
    return "wave" if lv and lv <= WAVE_LEVELS else "task"  # a unit command that also lists api runs at task time


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenProcess.restype = ctypes.c_void_p
            h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ctypes.get_last_error() == 5  # access denied: it exists
            code = ctypes.c_ulong()
            ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
            k.CloseHandle(ctypes.c_void_p(h))
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        except Exception:
            p = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
            return str(pid) in p.stdout
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def lock_state(home: str) -> tuple[str, dict | None, str]:
    """("free" | "live" | "stale", the lock's record, why it is stale) for the machine's test-run lock."""
    path = os.path.join(home, LOCK_NAME)
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        mtime = os.path.getmtime(path)
    except FileNotFoundError:
        return "free", None, ""
    except OSError as exc:
        return "stale", None, f"it cannot be read ({exc})"
    try:
        info = json.loads(raw)
        pid, until = int(info["pid"]), float(info["until"])
    except (ValueError, KeyError, TypeError):
        if time.time() - mtime < 5:  # being written right now
            return "live", None, ""
        return "stale", None, "it does not parse"
    if info.get("host") == socket.gethostname() and not pid_alive(pid):
        return "stale", info, f"its process {pid} has ended"
    if time.time() > until:
        return "stale", info, "it is older than its longest timeout plus 10 minutes"
    return "live", info, ""


@contextlib.contextmanager
def machine_lock(cwd: str, label: str, max_timeout: int, step: float = 2.0):
    """One test run at a time on this machine: browser suites share ports and databases, and two at once
    make each other fail or time out. Waits for a live holder, takes over a dead or expired one."""
    global _HELD
    if _HELD or os.environ.get("PROOFLINE_TEST_LOCK", "").lower() in ("off", "0", "no", "false"):
        yield 0.0
        return
    import learn
    home = learn.factory_home()
    path = os.path.join(home, LOCK_NAME)
    waited, told, fd = 0.0, False, None  # only time spent behind a live holder
    while fd is None:
        try:
            os.makedirs(home, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            state, info, why = lock_state(home)
            if state == "stale":
                print(f"proofline: taking over the test-run lock: {why}", file=sys.stderr)
                with contextlib.suppress(OSError):
                    os.remove(path)
                continue
            if state == "live" and not told and info:
                print(f"proofline: waiting for the test run of {info.get('project')} (pid {info.get('pid')}, "
                      f"since {info.get('ts')}) to finish", file=sys.stderr)
                told = True
            time.sleep(step)
            waited += step
        except OSError as exc:  # fail open, loud: a lock we cannot create must not stop the run
            print(f"proofline: test-run lock unavailable ({exc}); running without it", file=sys.stderr)
            break
    if fd is not None:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "host": socket.gethostname(), "project": os.path.basename(
                os.path.abspath(cwd)), "cmd": label[:120], "ts": _dt.datetime.now().isoformat(timespec="seconds"),
                "until": time.time() + max_timeout + 600}, f)
    _HELD = True
    try:
        yield round(waited, 1)
    finally:
        _HELD = False
        if fd is not None:
            with contextlib.suppress(OSError, ValueError):
                with open(path, encoding="utf-8") as f:
                    mine = json.load(f).get("pid") == os.getpid()
                if mine:
                    os.remove(path)


def _id_parts(ids: list[str]) -> list[tuple[str, int]]:
    out = []
    for i in sorted(set(ids)):
        m = re.match(r"^([A-Za-z0-9]+)-(\d+)$", i)
        if m:
            out.append((m.group(1), int(m.group(2))))
    return out


def ids_re(ids: list[str]) -> str:
    """A regular expression that finds exactly these ids in a test name, in the forms test_id() reads
    (UT-1, UT_1, UT 1), and never a longer number (UT-10)."""
    def any_case(word):
        return "".join(f"[{ch.upper()}{ch.lower()}]" if ch.isalpha() else ch for ch in word)
    alt = "|".join(f"{any_case(p)}[-_ ]0*{n}" for p, n in _id_parts(ids))
    return f"(?<![A-Za-z0-9])({alt})(?![0-9])" if alt else ""


def not_ids_re(ids: list[str]) -> str:
    inner = ids_re(ids)
    return f"^(?!.*{inner})" if inner else ""


def ids_dotnet(ids: list[str]) -> str:
    """A `dotnet test --filter` expression. It matches by part of the name, so it may select more, never less."""
    return "|".join(f"{field}~{p}{sep}{n}" for p, n in _id_parts(ids) for sep in ("_", "-")
                    for field in ("FullyQualifiedName", "DisplayName"))


def ids_k(ids: list[str]) -> str:
    return " or ".join(f"{p}{sep}{n}" for p, n in _id_parts(ids) for sep in ("_", "-"))


SELECTION_LIMIT = 6000  # characters; a longer fragment risks the shell's command-line limit
_FORMS = {"{ids_re}": ids_re, "{not_ids_re}": not_ids_re, "{ids_dotnet}": ids_dotnet, "{ids_k}": ids_k}


def selection(c: dict, ids: list[str], skip: list[str]) -> tuple[str, str | None]:
    """(text to append to the command, what was applied). `select` runs only `ids`; `skip` leaves `skip` out.
    A command without the template, or with no ids for its levels, runs whole."""
    if ids and c.get("select"):
        tpl, use, tag = c["select"], ids, "select"
    elif skip and c.get("skip"):
        tpl, use, tag = c["skip"], skip, "skip"
    else:
        return "", None
    for key, form in _FORMS.items():
        if key in tpl:
            value = form(use)
            if not value:
                return "", None
            tpl = tpl.replace(key, _quote(value))
    if len(tpl) > SELECTION_LIMIT:
        return "", "whole: too long"
    return tpl, tag


def _same(c: dict) -> tuple:
    """Two commands are the same run when only quotes and spacing of the command text differ. Different levels,
    environment, report or selection make them different commands."""
    return (os.path.normpath(c.get("cwd", ".")), " ".join(re.sub(r"[\"']", "", c.get("cmd", "")).split()),
            tuple(sorted(c.get("levels") or [c.get("level", "unit")])),
            json.dumps(c.get("env") or {}, sort_keys=True), c.get("report", "junit"), c.get("results", ""),
            c.get("select", ""), c.get("skip", ""))


def duplicates(cmds: list[dict]) -> list[str]:
    seen, out = set(), []
    for c in cmds:
        if _same(c) in seen:
            out.append(c.get("cmd", "")[:120])
        seen.add(_same(c))
    return out


def run(cwd: str, levels: list[str] | None = None, cmds: list[dict] | None = None,
        out_root: str | None = None, files: list[str] | dict | None = None,
        ids: list[str] | dict | None = None, skip_ids: list[str] | dict | None = None) -> dict:
    """Run the test commands in `cwd`. `cmds`/`out_root` let best-of-N run the main tree's commands inside
    a worktree (which has no .factory/ of its own). `files`/`ids` fill a command's {files}/{ids} and its
    `select` template; `skip_ids` fill its `skip` template. A command without them runs whole."""
    cmds = load_commands(cwd) if cmds is None else cmds
    if not cmds:
        return {"ok": False, "error": "no test_commands in .factory/config.json (factory.py tests-config)"}
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    result = {"ts": _dt.datetime.now().isoformat(timespec="seconds"), "commands": [], "tests": {}, "untagged": {
        "passed": 0, "failed": [], "skipped": 0}}
    chosen = [c for c in cmds if not levels or set(c.get("levels") or [c.get("level", "unit")]) & set(levels)]
    with machine_lock(cwd, " && ".join(c["cmd"] for c in chosen),
                      max((int(c.get("timeout", 1800)) for c in chosen), default=1800)) as waited:
        if waited:
            result["waited"] = waited
        _run_commands(cwd, cmds, levels, out_root, stamp, files or [], ids or [], result, skip_ids or [])
    return result


def _for_levels(sel, lv) -> list[str]:
    """A selection is a list (every command) or {level: [...]} (each command gets its own levels' share)."""
    if isinstance(sel, dict):
        return sorted(set().union(*(sel.get(x, []) for x in lv)))
    return list(sel)


def _run_commands(cwd, cmds, levels, out_root, stamp, files, ids, result, skip_ids=()) -> None:
    ran = set()
    for i, c in enumerate(cmds):
        lv = c.get("levels") or [c.get("level", "unit")]
        if levels and not set(lv) & set(levels):
            continue
        if _same(c) in ran:  # the same command twice proves nothing new
            result.setdefault("duplicates", []).append(c["cmd"][:120])
            continue
        ran.add(_same(c))
        root = out_root or os.path.join(cwd, ".factory", "tmp")
        os.makedirs(root, exist_ok=True)
        # a new, empty folder every time: two runs in the same second must never share reports
        out = tempfile.mkdtemp(prefix=f"{stamp}-{i}-", dir=root)
        port = str(_free_port())
        here = os.path.join(cwd, c.get("cwd", "."))  # {files} are relative to where the command runs
        sel_files = " ".join(_quote(os.path.relpath(os.path.join(cwd, f), here).replace("\\", "/"))
                             for f in _for_levels(files, lv))
        mine = _for_levels(ids, lv)
        sel_ids = _quote("|".join(mine)) if mine else ""  # one argument: a bare | is a shell pipe

        def fill(s, out=out, port=port, sel_files=sel_files, sel_ids=sel_ids):
            return s.replace("{out}", out.replace("\\", "/")).replace("{files}", sel_files) \
                .replace("{ids}", sel_ids).replace("{port}", port)
        env = dict(os.environ, PROOFLINE_PORT=port, **{k: fill(v) for k, v in (c.get("env") or {}).items()})
        limit = int(c.get("timeout", 1800))
        rec = {"levels": lv, "cmd": c["cmd"], "exit": None, "reports": 0, "tests": 0}
        extra, applied = selection(c, mine, _for_levels(skip_ids, lv))
        if applied:
            rec["selection"] = applied
        pattern = fill(c.get("results", "{out}/*.xml"))
        if not os.path.isabs(pattern):
            pattern = os.path.join(cwd, pattern)
        moved = _aside(pattern, out)
        if moved:
            rec["moved_aside"] = [os.path.relpath(m, cwd).replace("\\", "/") for m in moved]
        started = time.time()
        rec["exit"], rec["tail"], rec["seconds"] = _exec(fill(c["cmd"]) + (f" {extra}" if extra else ""),
                                                         os.path.join(cwd, c.get("cwd", ".")), env, limit)
        if rec["exit"] == "timeout":
            rec["timeout"] = limit
        for path in sorted(glob.glob(pattern)):
            try:
                if os.path.getmtime(path) < started - 1:  # not written by this run
                    rec.setdefault("stale_reports", []).append(os.path.relpath(path, cwd).replace("\\", "/"))
                    continue
            except OSError:
                continue
            try:
                cases = PARSERS[c.get("report", "junit")](path)
            except (ET.ParseError, OSError, KeyError) as exc:
                rec.setdefault("parse_errors", []).append(f"{os.path.basename(path)}: {exc}")
                continue
            rec["reports"] += 1
            for case in cases:
                rec["tests"] += 1
                tid = test_id(case["name"])
                if tid:
                    prev = result["tests"].get(tid)
                    # several cases can share an id (parametrised); any failure wins
                    if not prev or case["status"] == "failed":
                        result["tests"][tid] = {"status": case["status"], "name": case["name"], "levels": lv,
                                                **({"message": case["message"]} if case.get("message") else {})}
                elif case["status"] == "failed":
                    result["untagged"]["failed"].append(case["name"])
                elif case["status"] == "passed":
                    result["untagged"]["passed"] += 1
                else:
                    result["untagged"]["skipped"] += 1
        result["commands"].append(rec)
    result["ok"] = True


# --------------------------------------------------------------- judge
def flaky(runs: list[dict], ids: list[str] | None = None) -> list[str]:
    """Tests whose result changed between repeated runs of the same code."""
    out = []
    keys = ids if ids is not None else sorted(set().union(*(r.get("tests", {}).keys() for r in runs)))
    for tid in keys:
        seen = {(r.get("tests", {}).get(tid) or {}).get("status", "missing") for r in runs}
        seen.discard("skipped")
        if len(seen) > 1:
            out.append(f"{tid} ({' / '.join(sorted(seen))})")
    untagged = [set(r.get("untagged", {}).get("failed", [])) for r in runs]
    if untagged and any(u != untagged[0] for u in untagged):
        out += [f"{n} (untagged)" for n in sorted(set().union(*untagged) - set.intersection(*untagged))][:10]
    return out


def evaluate(results: dict, plan_rows: list[dict], mode: str, task: str | None = None,
             done: list[str] | None = None) -> dict:
    errors = []
    tests = results.get("tests", {})
    for c in results.get("commands", []):
        if c.get("exit") == "timeout":
            errors.append(f"`{c['cmd'][:80]}` timed out after {c.get('timeout', '?')}s and was stopped: its results "
                          f"are not evidence (raise its timeout or make it faster)")
        if c.get("stale_reports"):
            errors.append(f"`{c['cmd'][:80]}` did not write its report this run; refusing the old file(s): "
                          f"{', '.join(c['stale_reports'][:3])}")
        if c.get("reports", 0) == 0:
            errors.append(f"`{c['cmd'][:80]}` produced no test report (exit {c.get('exit')}); does it build?")
    if mode == "red":
        rows = [r for r in plan_rows if r["phase"] == "red"]
    elif mode == "wave":  # a checkpoint between waves: everything done so far still passes
        rows = [r for r in plan_rows if r["task"] in set(done or [])]
    elif mode == "task":
        rows = [r for r in plan_rows if r["task"] == task]
        if not rows:  # a migration or config task: the final green gate proves it through the ACs
            return {"ok": True, "errors": [], "mode": mode, "checked": [], "note": f"no tests map to {task}"}
    else:
        rows = plan_rows
    for r in rows:
        got = tests.get(r["id"])
        if not got:
            errors.append(f"{r['id']} was not found in any test report (put the id in the test name)")
        elif mode == "red" and got["status"] != "failed":
            errors.append(f"{r['id']} {got['status']} before any code was written; a red test must fail")
        elif mode == "red" and wrong_reason(got.get("message")):
            errors.append(f"{r['id']} fails for the wrong reason ({wrong_reason(got.get('message'))}): a red test must "
                          f"fail because the behaviour is missing, not because the harness is broken. "
                          f"First line: {(got.get('message') or '').strip()[:160]}")
        elif mode in ("green", "task", "wave") and got["status"] != "passed":
            errors.append(f"{r['id']} {got['status']}")
    if mode in ("red", "green", "wave"):
        for name in results.get("untagged", {}).get("failed", [])[:20]:
            errors.append(f"existing test failing (regression): {name}")
    return {"ok": not errors, "errors": errors, "mode": mode, "checked": [r["id"] for r in rows]}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="test_results.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run"); s.add_argument("--cwd", default=os.getcwd()); s.add_argument("--levels"); s.add_argument("--json")
    s = sub.add_parser("evaluate"); s.add_argument("results"); s.add_argument("testplan")
    s.add_argument("--mode", choices=["red", "green", "task", "wave"], required=True); s.add_argument("--task")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        r = run(os.path.abspath(a.cwd), a.levels.split(",") if a.levels else None)
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(r, f, indent=2)
        print(json.dumps({k: r[k] for k in r if k != "commands"} | {"commands": [
            {k: v for k, v in c.items() if k != "tail"} for c in r.get("commands", [])]}, indent=2))
        sys.exit(0 if r.get("ok") else 1)
    with open(a.results, "r", encoding="utf-8") as f:
        res = json.load(f)
    rows = checks.parse_testplan(checks.read(a.testplan))
    r = evaluate(res, rows, a.mode, a.task)
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
