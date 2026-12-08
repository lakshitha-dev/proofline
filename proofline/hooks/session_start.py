#!/usr/bin/env python3
"""Proofline session start: re-inject the current run so a resumed or
compacted session knows where the factory stopped. Silent outside
factory-enabled projects."""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mark_hooks_seen(cwd: str) -> None:
    """Leave <store>/hooks-seen.json so `factory.py doctor` knows the plugin's hooks run (any project).
    Never fails the session: an unwritable store just means doctor reports the hooks as not seen."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import learn
        home = learn.factory_home()
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "hooks-seen.json"), "w", encoding="utf-8") as f:
            json.dump({"ts": datetime.datetime.now().isoformat(timespec="seconds"), "plugin_root": ROOT,
                       "cwd": cwd}, f)
    except Exception:
        pass


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    cwd = data.get("cwd") or os.getcwd()
    mark_hooks_seen(cwd)
    fdir = os.path.join(cwd, ".factory")
    try:
        with open(os.path.join(fdir, "current_run"), "r", encoding="utf-8") as f:
            run_id = f.read().strip()
        with open(os.path.join(fdir, "runs", run_id, "run.json"), "r", encoding="utf-8") as f:
            run = json.load(f)
    except (OSError, ValueError):
        sys.exit(0)
    if run.get("state") in ("done", "abandoned"):
        sys.exit(0)
    ctx = (
        f"Proofline: run {run_id} is in state '{run.get('state')}' "
        f"(lane {run.get('lane')}, size {run.get('size')}, title: {run.get('title')!r}). "
        f"Next allowed states: {', '.join(run.get('next', []))}. "
        "Resume with /proofline:factory status, and record every state change through "
        "scripts/factory.py; never edit .factory/ directly."
    )
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import learn
        items = learn.open_items(cwd)
        active = sum(1 for L in learn.all_lessons(cwd).values() if L["status"] == "approved")
        if active or items["incidents"] or items["pending"]:
            ctx += (f" Learning loop: {active} approved lessons (hand them to agents with factory.py learn rules "
                    f"--for <agent>); {len(items['incidents'])} incidents without a lesson; "
                    f"{len(items['pending'])} lessons waiting for the human to approve or reject.")
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
    sys.exit(0)


if __name__ == "__main__":
    main()
