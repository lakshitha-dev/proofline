#!/usr/bin/env python3
"""Proofline tracker nudge: PostToolUse hook.

The open tracker page updates only when the orchestrator republishes .factory/tracker.html to the project's
artifact. factory.py and the agent hooks regenerate the file; this hook reminds the orchestrator to publish it,
once per change: after any tool call, if the page is newer than the last reminder, it adds one line of context.
The last reminded change is kept in .factory/tmp/tracker-nudge.json.

Silent outside factory projects and until the tracker has a link (`factory.py tracker --url U --slug S`).
Never breaks a session: any error exits 0 with no output.
"""
import json
import os
import sys

STATE = os.path.join("tmp", "tracker-nudge.json")


def main() -> None:
    try:
        data = json.load(sys.stdin)
        cwd = data.get("cwd") or os.getcwd()
        fdir = os.path.join(cwd, ".factory")
        page = os.path.join(fdir, "tracker.html")
        if not os.path.isfile(page):
            sys.exit(0)
        with open(os.path.join(fdir, "config.json"), "r", encoding="utf-8") as f:
            slug = (json.load(f) or {}).get("tracker_slug")
        if not slug:
            sys.exit(0)
        mtime = os.path.getmtime(page)
        state = os.path.join(fdir, STATE)
        try:
            with open(state, "r", encoding="utf-8") as f:
                seen = float((json.load(f) or {}).get("mtime") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            seen = 0.0
        if mtime <= seen:
            sys.exit(0)
        os.makedirs(os.path.dirname(state), exist_ok=True)
        with open(state, "w", encoding="utf-8") as f:
            json.dump({"mtime": mtime}, f)
        text = (f"Proofline tracker changed: republish it now so the open page updates - publish_files with "
                f"slug {slug}, base_version from your last publish (or get_artifact), files "
                f"[{{as: index.html, path: {page}}}]. One call; no other output needed.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
    except SystemExit:
        raise
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
