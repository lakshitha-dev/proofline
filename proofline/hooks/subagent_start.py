#!/usr/bin/env python3
"""Proofline SubagentStart: hand every factory agent its approved lessons.

Before this hook, lessons reached an agent only if the orchestrator remembered to
run `factory.py learn rules --for <agent>` and paste the result (audit D4). Now
the harness adds them itself as additionalContext the moment the agent starts,
and logs the hand-off (`applied`) so LEARNINGS.md shows which runs used which
lesson. The SKILL instruction stays as a fallback.

It also marks the agent as running for the Proofline Tracker: one `start` row in
.factory/runs/<id>/agents.jsonl (a hook log, like the ledger), then the tracker page is regenerated so the
open page shows "running now".

Inert outside factory projects; lessons go only to Proofline's own agents.
Never breaks a session: any error exits 0 with no output.
"""
import datetime as _dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = "proofline:"


def current_run(cwd: str) -> str | None:
    try:
        with open(os.path.join(cwd, ".factory", "current_run"), "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def track_start(cwd: str, data: dict) -> None:
    """Log the start for the tracker and regenerate the page. Errors are swallowed: the old page stays."""
    try:
        run_id = current_run(cwd)
        if run_id and data.get("agent_id") and os.path.isdir(os.path.join(cwd, ".factory", "runs", run_id)):
            rec = {"ts": _dt.datetime.now().isoformat(timespec="seconds"), "event": "start",
                   "agent": data.get("agent_type") or "subagent", "agent_id": data.get("agent_id"),
                   "session": data.get("session_id")}
            with open(os.path.join(cwd, ".factory", "runs", run_id, "agents.jsonl"), "a", encoding="utf-8",
                      newline="\n") as f:
                f.write(json.dumps(rec) + "\n")
        import tracker
        tracker.write(cwd)
    except Exception:
        pass


def main() -> None:
    try:
        data = json.load(sys.stdin)
        cwd = data.get("cwd") or os.getcwd()
        agent = data.get("agent_type") or ""
        if not os.path.isdir(os.path.join(cwd, ".factory")):
            sys.exit(0)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
        track_start(cwd, data)
        if not agent.startswith(PREFIX):
            sys.exit(0)
        name = agent[len(PREFIX):]
        import learn
        if name not in learn.AGENTS:
            sys.exit(0)
        lessons = learn.rules_for(cwd, name)
        if not lessons:
            sys.exit(0)
        run_id = current_run(cwd)
        if run_id:
            for L in lessons:
                if not any(x["run"] == run_id and x["agent"] == name for x in L["applied"]):
                    learn.append_event(cwd, L["scope"], {"event": "applied", "id": L["id"], "run": run_id,
                                                         "agent": name, "via": "SubagentStart"})
        text = learn.format_rules(lessons, name)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": text}}))
    except SystemExit:
        raise
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
