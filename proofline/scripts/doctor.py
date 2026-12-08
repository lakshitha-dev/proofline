#!/usr/bin/env python3
"""Proofline doctor: what this machine has, what it lacks, which phase needs it, and the exact fix.

Required items decide the exit code of `factory.py doctor` (0 when all are ok). Optional items name
the phases that need them, so a person can still use every other phase without them.
`which` and `run` are passed in, so tests can fake a PATH and tool versions.
Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

MIN_PYTHON = (3, 10)
MIN_NODE = 22

BROWSER_NAMES = ("msedge", "microsoft-edge", "microsoft-edge-stable", "google-chrome", "google-chrome-stable",
                 "chrome", "chromium", "chromium-browser")
BROWSER_PATHS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def _run(cmd: list[str]) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return ""


def _version(text: str) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(g) for g in m.groups() if g is not None) if m else None


def _item(name, required, status, needed_by, fix, found=None, version=None) -> dict:
    return {"name": name, "required": required, "status": status, "found": found,
            "version": ".".join(map(str, version)) if version else None, "needed_by": needed_by,
            "fix": fix if status != "ok" else ""}


def check_python(which, run) -> dict:
    needed = ["every hook (guard, ledger, lessons)", "factory.py"]
    path = which("python")
    if not path:
        if which("python3"):
            fix = ("the hooks call `python`, but only `python3` is on PATH. Add an alias: on macOS or Linux "
                   "`sudo ln -s \"$(command -v python3)\" /usr/local/bin/python` (or install python-is-python3 on "
                   "Debian/Ubuntu), then restart Claude Code")
        else:
            fix = ("install Python 3.10 or later (python.org; on Windows tick \"Add python.exe to PATH\"), "
                   "then restart Claude Code")
        return _item("python", True, "missing", needed, fix)
    v = _version(run([path, "--version"]))
    if not v or v[:2] < MIN_PYTHON:
        return _item("python", True, "old", needed, "install Python 3.10 or later and put it first on PATH",
                     path, v)
    return _item("python", True, "ok", needed, "", path, v)


def check_git(which, run) -> dict:
    needed = ["build (one commit per task on factory/<slug>)", "review", "ship"]
    path = which("git")
    if not path:
        return _item("git", True, "missing", needed, "install Git (git-scm.com) and restart Claude Code")
    return _item("git", True, "ok", needed, "", path, _version(run([path, "--version"])))


def check_hooks(home: str) -> dict:
    needed = ["the guard, the cost ledger and lessons handed to agents"]
    marker = os.path.join(home, "hooks-seen.json")
    try:
        with open(marker, encoding="utf-8") as f:
            seen = json.load(f)
    except (OSError, ValueError):
        return _item("plugin hooks", True, "missing", needed,
                     "the plugin's hooks have not run yet: check /plugin shows proofline enabled, then restart "
                     "Claude Code once (the SessionStart hook leaves a marker in " + home + ")")
    return _item("plugin hooks", True, "ok", needed, "", f"last session start {seen.get('ts', '?')}")


def check_gh(which, run) -> dict:
    needed = ["intake from #issue", "ship (pull request)"]
    path = which("gh")
    if not path:
        return _item("gh", False, "missing", needed, "install the GitHub CLI (cli.github.com), then `gh auth login`")
    return _item("gh", False, "ok", needed, "", path, _version(run([path, "--version"])))


def check_node(which, run) -> dict:
    needed = ["propose (mockup inspector)", "verify (ui-check, fidelity)"]
    path = which("node")
    if not path:
        return _item("node", False, "missing", needed, f"install Node.js {MIN_NODE} LTS or later (nodejs.org)")
    v = _version(run([path, "--version"]))
    if not v or v[0] < MIN_NODE:
        return _item("node", False, "old", needed, f"install Node.js {MIN_NODE} LTS or later", path, v)
    return _item("node", False, "ok", needed, "", path, v)


def check_browser(which, env, isfile=os.path.isfile) -> dict:
    needed = ["propose (mockup inspector)", "verify (ui-check, fidelity)"]
    if env.get("CHROME_PATH") and isfile(env["CHROME_PATH"]):
        return _item("browser", False, "ok", needed, "", env["CHROME_PATH"])
    for name in BROWSER_NAMES:
        path = which(name)
        if path:
            return _item("browser", False, "ok", needed, "", path)
    for path in BROWSER_PATHS:
        if isfile(path):
            return _item("browser", False, "ok", needed, "", path)
    return _item("browser", False, "missing", needed,
                 "install Microsoft Edge, Google Chrome or Chromium, or set CHROME_PATH to its executable")


def check_jq(which) -> dict:
    needed = ["code-change lane through SpecClaw"]
    path = which("jq")
    if not path:
        return _item("jq", False, "missing", needed, "install jq (jqlang.org/download; `winget install jqlang.jq`)")
    return _item("jq", False, "ok", needed, "", path)


def check_specclaw(which, home_dir: str, isdir=os.path.isdir) -> dict:
    needed = ["code-change lane through SpecClaw"]
    path = which("specclaw-init")
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home_dir, ".claude")
    cache = os.path.join(config, "plugins", "cache")
    found = path or next((os.path.join(cache, d, "specclaw") for d in (os.listdir(cache) if isdir(cache) else [])
                          if isdir(os.path.join(cache, d, "specclaw"))), None)
    if not found:
        return _item("specclaw", False, "missing", needed,
                     "in Claude Code: `/plugin marketplace add chan4lk/specclaw`, then `/plugin install specclaw@chan4lk`")
    return _item("specclaw", False, "ok", needed, "", found)


def check_inspector(inspector: str | None) -> dict:
    needed = ["propose (mockup inspector)", "verify (ui-check)"]
    if not inspector:
        return _item("design-taste inspector", False, "missing", needed,
                     "reinstall the plugin (it bundles skills/design-taste-frontend), or `factory.py ui-config "
                     "--inspector <path to inspect.mjs>`")
    return _item("design-taste inspector", False, "ok", needed, "", inspector)


def check_mcp() -> dict:
    return _item("Context7 MCP", False, "check", ["research"],
                 "a script cannot see MCP servers: run /mcp in Claude Code and connect Context7 "
                 "(the researcher uses web search alone without it)")


def check_quality_tools() -> dict:
    return _item("quality gate tools", False, "check", ["verify (coverage, mutation, accessibility, Lighthouse)"],
                 "per project: Task 0 of a full run adds Stryker or mutmut, @axe-core/playwright and @lhci/cli as "
                 "dev dependencies, once the person approves the tasks")


def check_test_lock(home: str) -> dict:
    """A live machine-wide test-run lock (test_results.machine_lock): who holds it and since when."""
    try:
        import test_results
        state, info, _ = test_results.lock_state(home)
    except Exception:  # a broken lock file must not break doctor
        state, info = "free", None
    if state != "live":
        return _item("test run lock", False, "ok", ["build (task done, checkpoint)"], "", found="free")
    who = f"{(info or {}).get('project', '?')} since {(info or {}).get('ts', '?')}"
    return _item("test run lock", False, "check", ["build (task done, checkpoint)"],
                 f"another test run is active ({who}, pid {(info or {}).get('pid', '?')}); this project's runs wait "
                 "for it. It ends by itself; a dead or expired one is taken over",
                 found=f"test run active: {who}")


def checks(home: str, inspector: str | None, which=shutil.which, run=_run, env=None,
           home_dir: str | None = None) -> list[dict]:
    env = os.environ if env is None else env
    home_dir = home_dir or os.path.expanduser("~")
    return [check_python(which, run), check_git(which, run), check_hooks(home),
            check_gh(which, run), check_node(which, run), check_browser(which, env), check_jq(which),
            check_specclaw(which, home_dir), check_inspector(inspector), check_mcp(), check_quality_tools(),
            check_test_lock(home)]


def ready(items: list[dict]) -> bool:
    return all(i["status"] == "ok" for i in items if i["required"])


def table(items: list[dict]) -> str:
    mark = {"ok": "ok", "missing": "MISSING", "old": "TOO OLD", "check": "check"}
    lines = ["Proofline doctor", ""]
    for group, req in (("Required", True), ("Optional (only the phases named need it)", False)):
        lines.append(group)
        for i in (x for x in items if x["required"] == req):
            what = i["version"] or i["found"] or ""
            lines.append(f"  [{mark.get(i['status'], i['status'])}] {i['name']}" + (f"  ({what})" if what else ""))
            lines.append(f"        needed by: {', '.join(i['needed_by'])}")
            if i["fix"]:
                lines.append(f"        fix: {i['fix']}")
        lines.append("")
    lines.append("Ready: every required item is ok." if ready(items)
                 else "Not ready: fix the required items above, then run doctor again.")
    return "\n".join(lines)
