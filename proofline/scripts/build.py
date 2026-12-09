#!/usr/bin/env python3
"""Build-phase mechanics behind `factory.py task ...`: micro-task budgets, context packs, contracts, the
escalation ladder, checkpoint commits, smoke boot and best-of-N.

Small tasks are built more accurately than big ones, so a task is one behaviour in one file and at most
60 changed lines (configurable in .factory/config.json "task_limits"). The developer works from a pack that
holds only what the task needs. A task that fails climbs a ladder the script enforces:

  attempt 1 fails -> retry with the failure in the pack
  attempt 2 fails -> split it (architect) or best-of-N (3 developers in separate worktrees, keep the best)
  best-of-N fails -> a human decides (task reset --by <name>)

This module computes and runs things; it never writes .factory/ state (factory.py is the single writer).
Standard library only.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

import checks  # noqa: E402  (local module)

LADDER = ["build", "retry", "escalate", "best-of-n", "human"]
BEST_OF_N = 3
WORKTREE_DIR = ".worktrees"
DEFAULT_BRANCHES = {"main", "master", "trunk", "develop", "default"}
PACK_FILE_LINES = 160      # current content of the task's file shown in the pack
SNIPPET_RADIUS = 8         # lines around a used contract in its provider's file


# ---------------------------------------------------------------- git
def git(cwd: str, *args: str, timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, str(exc)
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr or p.stdout).strip()


def is_git(cwd: str) -> bool:
    rc, out = git(cwd, "rev-parse", "--is-inside-work-tree")
    return rc == 0 and out == "true"


def head(cwd: str) -> str | None:
    rc, out = git(cwd, "rev-parse", "HEAD")
    return out if rc == 0 else None


def branch(cwd: str) -> str | None:
    rc, out = git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    return out if rc == 0 and out != "HEAD" else None


def ensure_run_branch(cwd: str, slug: str) -> dict:
    """Commits per task go to a run branch, never to the default branch. Returns {branch, created, warning}."""
    if not is_git(cwd):
        return {"branch": None, "created": False, "warning": "not a git repository: no checkpoint commits"}
    cur = branch(cwd)
    if cur and cur not in DEFAULT_BRANCHES:
        return {"branch": cur, "created": False, "warning": None}
    name = "factory/" + re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")[:50]
    rc, out = git(cwd, "switch", "-c", name)
    if rc != 0:
        rc, out = git(cwd, "switch", name)
    if rc != 0:
        return {"branch": cur, "created": False, "warning": f"could not create run branch {name}: {out[:200]}"}
    return {"branch": name, "created": True, "warning": None}


def commit(cwd: str, paths: list[str], message: str) -> dict:
    """Commit exactly these paths (nothing else that happens to be staged). Returns {sha, warning}."""
    if not is_git(cwd):
        return {"sha": None, "warning": "not a git repository: no checkpoint commit"}
    if (branch(cwd) or "") in DEFAULT_BRANCHES:
        return {"sha": None, "warning": f"on {branch(cwd)}: checkpoint commits go to a run branch only"}
    existing = [p for p in paths if os.path.exists(os.path.join(cwd, p))]
    tracked_gone = [p for p in paths if p not in existing and git(cwd, "ls-files", "--error-unmatch", p)[0] == 0]
    todo = existing + tracked_gone
    if not todo:
        return {"sha": None, "warning": "nothing to commit"}
    rc, out = git(cwd, "add", "-A", "--", *todo)
    if rc != 0:
        return {"sha": None, "warning": f"git add failed: {out[:200]}"}
    rc, out = git(cwd, "diff", "--cached", "--quiet", "--", *todo)
    if rc == 0:
        return {"sha": head(cwd), "warning": "no changes in the task's files since the last commit"}
    rc, out = git(cwd, "commit", "-m", message, "--", *todo, timeout=300)
    if rc != 0:
        return {"sha": None, "warning": f"git commit failed: {out[:300]}"}
    return {"sha": head(cwd), "warning": None}


def revert(cwd: str, sha: str) -> tuple[bool, str]:
    rc, out = git(cwd, "revert", "--no-edit", sha, timeout=300)
    if rc != 0:
        git(cwd, "revert", "--abort")
        return False, out[:300]
    return True, head(cwd) or ""


# ---------------------------------------------------------------- budgets
def count_lines(path: str) -> int:
    try:
        with open(path, "rb") as f:
            data = f.read()
        return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
    except OSError:
        return 0


def changed_lines(cwd: str, base: str | None, files: list[str]) -> int | None:
    """Added + deleted lines in `files` since `base` (working tree), new untracked files counted in full.
    None when it cannot be measured (no git, no base)."""
    if not files or not base or not is_git(cwd):
        return None
    rc, out = git(cwd, "diff", "--numstat", base, "--", *files)
    if rc != 0:
        return None
    total = 0
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            total += int(parts[0]) + int(parts[1])
    rc, out = git(cwd, "ls-files", "--others", "--exclude-standard", "--", *files)
    if rc == 0:
        total += sum(count_lines(os.path.join(cwd, p)) for p in out.splitlines() if p.strip())
    return total


def limits(cfg: dict) -> dict:
    lim = dict(checks.DEFAULT_LIMITS)
    for k, v in (cfg.get("task_limits") or {}).items():
        try:
            if k in lim:
                lim[k] = int(v)
        except (TypeError, ValueError):  # a hand-edited value that is no number keeps the default
            pass
    return lim


def code_files(task: dict) -> list[str]:
    return [f for f in task["files"] if not checks.is_test_file(f)]


def missing_provides(cwd: str, task: dict) -> list[str]:
    """Provides the task promised that its file does not contain."""
    text = ""
    for f in code_files(task):
        try:
            with open(os.path.join(cwd, f), "r", encoding="utf-8", errors="replace") as fh:
                text += fh.read() + "\n"
        except OSError:
            pass
    out = []
    for item in task["provides"]:
        if not all(re.search(r"(?<![\w$])" + re.escape(tok) + r"(?![\w$])", text) for tok in checks.contract_tokens(item)):
            out.append(checks.contract_key(item))
    return out


def line_exempt(task: dict) -> bool:
    """Scaffolds and tool-made migrations are long by nature, in one file. A setup task that lists several
    files is under the line budget like any other, so it cannot carry untested code at length."""
    return (task["kind"] or "") in checks.LINE_EXEMPT_KINDS and len(code_files(task)) <= 1


def done_problems(cwd: str, tid: str, task: dict, base: str | None, cfg: dict) -> tuple[list[str], dict]:
    """Script checks at task done besides the tests: line budget and Provides. Returns (errors, info)."""
    errs, info = [], {}
    lim = limits(cfg)
    files = code_files(task)
    n = changed_lines(cwd, base, files)
    info["lines_changed"] = n
    if n is None:
        info["budget_warning"] = "line budget not measured (needs git and the commit the task started from)"
    elif n > lim["lines"] and not line_exempt(task):
        tol = max(lim.get("lines_tolerance", 0), 0)
        if n * 100 > lim["lines"] * (100 + tol):
            errs.append(f"{tid} changed {n} lines in {', '.join(files)} (budget {lim['lines']}): the task is "
                        "too big to build accurately; split it (task split) instead of growing it")
        else:  # a line or two over is not worth a failed attempt; it is still on the record
            info["budget_warning"] = (f"{tid} changed {n} lines (budget {lim['lines']}, within the {tol}% "
                                      "tolerance); keep the next task smaller")
    miss = missing_provides(cwd, task)
    if miss:
        errs.append(f"{tid} promised Provides: {', '.join(miss)}, but its file does not define it "
                    "(later tasks build on it)")
    return errs, info


# ---------------------------------------------------------------- ladder
def ladder_state(entry: dict | None) -> dict:
    entry = entry or {}
    fails = entry.get("failures", 0)
    used_bon = entry.get("best_of_n_used", False)
    if entry.get("human"):
        step = "human"
    elif fails == 0:
        step = "build"
    elif fails == 1:
        step = "retry"
    elif not used_bon:
        step = "escalate"  # split it, or best-of-N
    else:
        step = "human"
    nxt = {"build": "build it", "retry": "task retry <T>: one more attempt with the failure in the pack",
           "escalate": "task split <T> --from <file> (the architect splits it), or task bestofn <T> prepare",
           "human": "ask a person: task reset <T> --by <name> after they decide, or task fail <T>"}[step]
    return {"failures": fails, "step": step, "next": nxt}


# ---------------------------------------------------------------- context pack
def _read(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _ac_lines(proposal_text: str, ids: set) -> list[str]:
    out = []
    for line in proposal_text.splitlines():
        m = re.match(r"^\s*-\s*\*\*((?:AC|EC)-\d+)\*\*", line)
        if m and m.group(1) in ids:
            out.append(line.strip())
    return out


def _snippet(text: str, token: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"(?<![\w$])" + re.escape(token) + r"(?![\w$])", line):
            a, b = max(0, i - SNIPPET_RADIUS), min(len(lines), i + SNIPPET_RADIUS + 1)
            return "\n".join(lines[a:b])
    return ""


def _fence(path: str) -> str:
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    return {"cs": "csharp", "ts": "ts", "tsx": "tsx", "js": "js", "py": "python", "sql": "sql"}.get(ext, ext)


def build_pack(cwd: str, run: dict, tid: str, tasks: dict, rows: list[dict], lessons: str, attempts: list[dict],
               cfg: dict, test_map: dict | None = None) -> str:
    """Everything one developer needs for one task, and nothing else."""
    cd = os.path.join(cwd, run["change_dir"])
    t = tasks[tid]
    lim = limits(cfg)
    proposal = _read(os.path.join(cd, "proposal.md"))
    mine = [r for r in rows if r["id"] in set((test_map or {}).get(tid, []))] if test_map and tid in test_map \
        else [r for r in rows if r["task"] == tid]
    ec_ids = {e for r in mine for e in r["ecs"]}
    st = ladder_state((run.get("ladder") or {}).get(tid))
    out = [f"# Task pack: {tid} — {t['title']}",
           "<!-- generated by factory.py; regenerate with `task pack`, never edit -->", "",
           f"**Kind:** {t['kind']} · **Budget:** {max(len(code_files(t)), lim['files'])} non-test file(s), at most "
           f"{lim['lines']} changed lines"
           + (" (exempt: setup/migration)" if line_exempt(t) else "")
           + f" · **Ladder:** {st['step']} (failed attempts: {st['failures']})", ""]
    out += ["## Your file", "Touch only this file (and the with-task tests below). Anything else is out of scope: "
            "stop and report it.", ""]
    for f in code_files(t) or t["files"]:
        p = os.path.join(cwd, f)
        if os.path.isfile(p):
            body = _read(p).splitlines()
            out.append(f"`{f}` — exists, {len(body)} lines" + (f" (first {PACK_FILE_LINES} shown)"
                                                               if len(body) > PACK_FILE_LINES else ""))
            out += [f"```{_fence(f)}", *body[:PACK_FILE_LINES], "```", ""]
        else:
            out += [f"`{f}` — new file", ""]
    acs = sorted(t["acs"] | {a for r in mine for a in r["acs"]}, key=lambda x: int(x[3:]))
    out += ["## Acceptance criteria", *(_ac_lines(proposal, set(acs)) or [f"- {a}" for a in acs] or ["- (none: a setup task)"]), ""]
    if ec_ids:
        out += ["## Edge cases", *_ac_lines(proposal, ec_ids), ""]
    out += ["## Tests that must pass", "Red tests are frozen: never edit them. If one looks wrong, stop and report it.",
            "", "| id | level | phase | Given / when / then | file |", "| --- | --- | --- | --- | --- |"]
    out += [f"| {r['id']} | {r['level']} | {r['phase']} | {r['gwt']} | `{r['file']}` |" for r in mine] or \
        ["| - | - | - | no mapped test: the final green gate proves this task through its ACs | - |"]
    out.append("")
    if t["provides"] or t["uses"]:
        out.append("## Contracts")
        if t["provides"]:
            out.append("**Provides** (your file must define these when you finish; later tasks call them exactly so):")
            out += [f"- `{p}`" for p in t["provides"]]
        if t["uses"]:
            out.append("")
            out.append("**Uses** (already built; call them, do not rebuild them):")
            owners = {checks.contract_key(p): (o, d) for o, d in tasks.items() for p in d["provides"]}
            for u in t["uses"]:
                k = checks.contract_key(u)
                if checks.is_existing(u):
                    out.append(f"- `{k}` (existing code)")
                    continue
                owner = owners.get(k)
                if not owner:
                    out.append(f"- `{k}`")
                    continue
                o, d = owner
                src = code_files(d)[0] if code_files(d) else ""
                out.append(f"- `{k}` — {o}, in `{src}`")
                snip = _snippet(_read(os.path.join(cwd, src)), checks.contract_tokens(k)[-1]) if src else ""
                if snip:
                    out += [f"```{_fence(src)}", snip, "```"]
        out.append("")
    if t["notes"]:
        out += ["## Notes from the architect", t["notes"], ""]
    ui = {a for a in acs if re.search(r"\*\*" + a + r"\*\*[^\n]*\[UI\]", proposal)}
    brief = _read(os.path.join(cd, "mockup", "brief.md"))
    if ui and brief:
        shown = (run.get("approval") or run.get("mockup_shown") or {}).get("version")
        if shown and not os.path.isfile(os.path.join(cd, "mockup", f"v{shown}.html")):
            shown = None  # 1.7: one live page; after approval it is frozen, so index.html is the approved version
        pts = [l.strip() for l in brief.splitlines()
               if re.match(r"^\s*(SCREEN|REVIEW-POINT|STATE)\s*:", l) and any(a in l for a in ui)]
        screens = {m for l in pts for m in re.findall(r"SCR-\d+", l)}
        pts += [l.strip() for l in brief.splitlines() if re.match(r"^\s*(SCREEN|STATE)\s*:", l)
                and any(s in l for s in screens) and l.strip() not in pts]
        out += ["## Screen to match", f"The approved mockup is `{run['change_dir']}/mockup/"
                f"{'v' + str(shown) + '.html' if shown else 'index.html'}`. Match its layout, labels and states; the "
                "E2E tests look for these labels.", "", *[f"- {l}" for l in pts], ""]
    rec = checks.section(_read(os.path.join(cd, "research.md")), "Recommend").strip()
    if rec:
        out += ["## Library notes (from research.md)", rec, ""]
    if lessons.strip():
        out += ["## Lessons a human approved", lessons.strip(), ""]
    if attempts:
        out += ["## Earlier attempts (do not repeat them)"]
        for a in attempts[-3:]:
            out.append(f"- attempt {a.get('n')} ({a.get('how', 'build')}): " + "; ".join(a.get("errors", [])[:6]))
        out.append("")
    out += ["## Done means", f"`factory.py task done {tid}` passes: the tests above pass, your file changed at most "
            f"{lim['lines']} lines, and every Provides is defined. Then one commit is made for this task."]
    return "\n".join(out) + "\n"


def pack_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- split
def parse_split(text: str) -> dict:
    return checks.parse_tasks(text)


def split_problems(parent_id: str, parent: dict, children: dict, existing: dict, parent_tests: list[str],
                   max_files: int) -> list[str]:
    errs = []
    if len(children) < 2:
        errs.append("a split needs at least two tasks")
    clash = sorted(set(children) & set(existing))
    if clash:
        errs.append(f"new task ids must be unused; {', '.join(clash)} already exist (use the next free numbers)")
    for cid, c in children.items():
        if len(code_files(c)) > max_files:
            errs.append(f"{cid} touches {len(code_files(c))} non-test files (max {max_files})")
        if not c["files"]:
            errs.append(f"{cid} has no Files: line")
        if c["kind"] and c["kind"] not in checks.KINDS:
            errs.append(f"{cid} has Kind: {c['kind']}")
        bad = sorted(c["acs"] - parent["acs"])
        if bad:
            errs.append(f"{cid} names {', '.join(bad)}, which {parent_id} does not deliver")
        bad_dep = [d for d in c["depends"] if d not in children and d not in existing]
        if bad_dep:
            errs.append(f"{cid} depends on unknown {', '.join(bad_dep)}")
        if parent_id in c["depends"]:
            errs.append(f"{cid} depends on {parent_id}, which it replaces")
    lost = sorted(parent["acs"] - set().union(*(c["acs"] for c in children.values())) if children else parent["acs"])
    if lost:
        errs.append(f"the split drops {', '.join(lost)}")
    if parent_tests:
        assigned = [t for c in children.values() for t in c["tests"]]
        missing = sorted(set(parent_tests) - set(assigned))
        extra = sorted(set(assigned) - set(parent_tests))
        if missing:
            errs.append(f"every test of {parent_id} goes to one new task (Tests: line); unassigned: {', '.join(missing)}")
        if extra:
            errs.append(f"Tests: names {', '.join(extra)}, which are not {parent_id}'s tests")
    lost_provides = {checks.contract_key(p) for p in parent["provides"]} - \
        {checks.contract_key(p) for c in children.values() for p in c["provides"]}
    if lost_provides:
        errs.append(f"the split drops Provides: {', '.join(sorted(lost_provides))} (later tasks use it)")
    return errs


def apply_split(tasks_text: str, parent_id: str, child_ids: list[str], child_text: str) -> str:
    """Mark the parent [-] (split) and insert the new tasks right after its block."""
    lines = tasks_text.split("\n")
    start = next(i for i, l in enumerate(lines) if checks.TASK_LINE.match(l) and checks.TASK_LINE.match(l).group(2) == parent_id)
    end = start + 1
    while end < len(lines) and (checks.DETAIL.match(lines[end]) or (lines[end].startswith("  ") and lines[end].strip())):
        end += 1
    lines[start] = re.sub(r"^(\s*-\s*\[).(\])", r"\g<1>-\g<2>", lines[start]) + f" (split into {', '.join(child_ids)})"
    new = [l for l in child_text.strip("\n").split("\n") if not re.match(r"^\s*#", l)]
    return "\n".join(lines[:end] + new + lines[end:])


# ---------------------------------------------------------------- smoke
def run_check(cwd: str, cmd: str, timeout: int = 600) -> dict:
    """The project's cheap check (typecheck or build) for a task with no tests: {exit, tail, seconds}. Uses the
    test runner's tree kill, so a hung compiler cannot outlive its timeout."""
    import test_results
    code, tail, secs = test_results._exec(cmd, cwd, dict(os.environ), timeout)
    return {"exit": code, "tail": tail, "seconds": secs}


def smoke(cwd: str, cfg: dict) -> dict:
    """Build/start the app and check it answers. cfg["smoke"] = {"cmd", "cwd", "timeout", "url", "ready_timeout"}.
    With a url the command is a server: started in the background, polled, then stopped."""
    sm = cfg.get("smoke") or {}
    if not sm.get("cmd"):
        return {"ok": False, "configured": False, "error": "no smoke command in .factory/config.json "
                                                            "(factory.py smoke-config --cmd ... [--url ...])"}
    wd = os.path.join(cwd, sm.get("cwd", "."))
    started = time.time()
    if not sm.get("url"):
        try:
            p = subprocess.run(sm["cmd"], shell=True, cwd=wd, capture_output=True, text=True,
                               timeout=int(sm.get("timeout", 600)), encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return {"ok": False, "configured": True, "error": "smoke command timed out"}
        ok = p.returncode == 0
        return {"ok": ok, "configured": True, "exit": p.returncode, "seconds": round(time.time() - started, 1),
                **({} if ok else {"error": (p.stdout + p.stderr)[-800:]})}
    proc = subprocess.Popen(sm["cmd"], shell=True, cwd=wd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = started + int(sm.get("ready_timeout", 120))
    last = ""
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                return {"ok": False, "configured": True, "error": f"the app exited with {proc.returncode} before "
                                                                  f"{sm['url']} answered"}
            try:
                with urllib.request.urlopen(sm["url"], timeout=5) as r:  # noqa: S310 (local health URL)
                    if 200 <= r.status < 400:
                        return {"ok": True, "configured": True, "status": r.status,
                                "seconds": round(time.time() - started, 1)}
                    last = f"HTTP {r.status}"
            except (urllib.error.URLError, OSError) as exc:
                last = str(exc)[:120]
            time.sleep(1)
        return {"ok": False, "configured": True, "error": f"{sm['url']} did not answer in time ({last})"}
    finally:
        _stop(proc)


def _stop(proc) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


# ---------------------------------------------------------------- best-of-N
def worktree_paths(cwd: str, tid: str, n: int = BEST_OF_N) -> list[str]:
    return [os.path.join(cwd, WORKTREE_DIR, f"{tid}-{i}") for i in range(1, n + 1)]


def _exclude_worktrees(cwd: str) -> None:
    rc, gitdir = git(cwd, "rev-parse", "--git-dir")
    if rc != 0:
        return
    ex = os.path.join(cwd, gitdir, "info", "exclude")
    os.makedirs(os.path.dirname(ex), exist_ok=True)
    body = _read(ex)
    if f"/{WORKTREE_DIR}/" not in body:
        with open(ex, "a", encoding="utf-8") as f:
            f.write(("\n" if body and not body.endswith("\n") else "") + f"/{WORKTREE_DIR}/\n")


def prepare_worktrees(cwd: str, tid: str, n: int = BEST_OF_N) -> tuple[list[str], str | None]:
    if not is_git(cwd):
        return [], "best-of-N needs git (each attempt gets its own worktree)"
    _exclude_worktrees(cwd)
    dirs = []
    for d in worktree_paths(cwd, tid, n):
        if os.path.isdir(d):
            git(cwd, "worktree", "remove", "--force", d)
            shutil.rmtree(d, ignore_errors=True)
        rc, out = git(cwd, "worktree", "add", "--detach", d, "HEAD", timeout=300)
        if rc != 0:
            return dirs, f"git worktree add failed: {out[:200]}"
        dirs.append(d)
    return dirs, None


def remove_worktrees(cwd: str, dirs: list[str]) -> None:
    for d in dirs:
        git(cwd, "worktree", "remove", "--force", d)
        shutil.rmtree(d, ignore_errors=True)
    git(cwd, "worktree", "prune")


def pick_candidate(cands: list[dict], scores: dict | None = None) -> dict | None:
    """Among candidates whose tests pass and that stay inside the budget, the highest critic score wins,
    then the smallest change."""
    ok = [c for c in cands if c["tests_ok"] and not c["problems"]]
    if not ok:
        return None
    return sorted(ok, key=lambda c: (-(scores or {}).get(c["n"], 0.0), c["lines"] if c["lines"] is not None else 10**6,
                                     c["n"]))[0]


def adopt(cwd: str, src_dir: str, files: list[str]) -> list[str]:
    """Copy the winning attempt's task files into the main working tree."""
    copied = []
    for f in files:
        src, dst = os.path.join(src_dir, f), os.path.join(cwd, f)
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            shutil.copyfile(src, dst)
            copied.append(f)
    return copied
