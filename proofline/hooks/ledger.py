#!/usr/bin/env python3
"""Proofline ledger: SubagentStop / Stop hook.

Appends one line per finished agent (or main-session stop) to
.factory/ledger.jsonl with the real agent name, model(s) and token usage
read from the transcript. scripts/cost.py turns the ledger into a cost
report. Only runs inside factory-enabled projects (.factory/ exists).
Then it regenerates the Proofline Tracker page, so the agent's tokens and cost
show on the open page; a tracker error leaves the old page.

Never blocks: always exits 0 with no decision output.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import sys

USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def summarise(transcript_path: str) -> dict:
    """Sum usage per model, de-duplicating streamed lines that share a message id."""
    seen: set[str] = set()
    per_model: dict[str, dict] = {}
    tool_calls = 0
    if not transcript_path or not os.path.exists(transcript_path):
        return {"models": per_model, "tool_calls": 0, "messages": 0}
    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") if isinstance(rec, dict) else None
            if not isinstance(msg, dict) or msg.get("role") != "assistant":
                continue
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_calls += 1
            mid = msg.get("id") or rec.get("uuid")
            usage = msg.get("usage")
            if not usage or mid in seen:
                continue
            seen.add(mid)
            model = msg.get("model") or "unknown"
            m = per_model.setdefault(model, {k: 0 for k in USAGE_KEYS} | {"cache_write_1h_tokens": 0})
            for k in USAGE_KEYS:
                m[k] += int(usage.get(k) or 0)
            cc = usage.get("cache_creation") or {}
            m["cache_write_1h_tokens"] += int(cc.get("ephemeral_1h_input_tokens") or 0)
    return {"models": per_model, "tool_calls": tool_calls, "messages": len(seen)}


def current_run(cwd: str) -> str | None:
    try:
        with open(os.path.join(cwd, ".factory", "current_run"), "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    try:
        cwd = data.get("cwd") or os.getcwd()
        fdir = os.path.join(cwd, ".factory")
        if not os.path.isdir(fdir):
            sys.exit(0)
        event = data.get("hook_event_name") or ("SubagentStop" if data.get("agent_id") else "Stop")
        if event == "SubagentStop":
            agent = data.get("agent_type") or "subagent"
            transcript = data.get("agent_transcript_path") or data.get("transcript_path")
        else:
            agent = "main"
            transcript = data.get("transcript_path")
        rec = {
            "ts": _dt.datetime.now().isoformat(timespec="seconds"),
            "event": event,
            "run": current_run(cwd),
            "session": data.get("session_id"),
            "agent": agent,
            "agent_id": data.get("agent_id"),
            # main-session records are cumulative snapshots; cost.py keeps the last per session
            "cumulative": event != "SubagentStop",
        }
        rec.update(summarise(transcript))
        with open(os.path.join(fdir, "ledger.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        sys.exit(0)
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        import tracker
        tracker.write(cwd)
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
