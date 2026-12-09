#!/usr/bin/env python3
"""Who may pass a human gate, and through which channel.

A `--by <name>` string alone proves nothing: any model can type a name. So a
human gate needs three things:

  1. a name that is a person (not a model word) and, when the project lists
     `approvers` in .factory/config.json, a name on that list;
  2. when the command runs inside Claude Code (CLAUDECODE is set in every tool
     shell), a record that the guard routed this exact gate and name to a
     permission prompt (`.factory/human-asks.jsonl`, written by hooks/guard.py,
     rule R8). The guard answers "ask" for the main session, so the person sees
     the command and clicks; subagents are denied outright, and under `claude -p`
     an "ask" is a denial. A command that hides itself from the guard (built from
     string pieces, run through another interpreter) leaves no record, so the
     script refuses it;
  3. outside Claude Code (your own terminal, CI) the name and allow-list apply.

Known gaps (stated, not hidden): an agent that both evades the guard's parsing
AND clears CLAUDECODE from its environment is not stopped here; the frozen-file
hashes, the audit log and OS isolation (WSL2 or a devcontainer sandbox) are the
backstops. See docs/audit-2026-12-02.md.

Shared by scripts/factory.py and hooks/guard.py. Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import time
import uuid

ASK_FILE = "human-asks.jsonl"
ASK_TTL_SECONDS = 15 * 60
HUMAN_STATES = ("mock_approved", "approved", "done", "abandoned")
LEARN_HUMAN = ("approve", "reject", "retire", "dismiss", "enforce")
CLARIFY_HUMAN = ("answer", "withdraw")  # a decision is recorded against a named person
MOCKUP_HUMAN = ("reject", "change", "deviation", "reconfirm")  # what a person asks of, or agrees to on, the mockup
MOCKUP_HUMAN_WITH_BY = ("accept-built", "conflict")  # a person's decision only when --by is given
TASK_HUMAN = ("reset", "rollback")  # a person decides after the escalation ladder, or undoes a task
NOT_HUMAN_WORDS = {"claude", "opus", "sonnet", "haiku", "fable", "gpt", "chatgpt", "gemini", "copilot", "llm",
                   "model", "assistant", "agent", "subagent", "bot", "ai", "factory", "orchestrator", "system",
                   "automation", "auto", "script", "ci", "anthropic", "openai"}
_SEP = {"&&", "||", ";", "|", "&"}
_PYTHON = re.compile(r"(?:py|python[0-9.]*w?)(?:\.exe)?")


def in_claude_code() -> bool:
    return bool(os.environ.get("CLAUDECODE"))


def name_problem(by: str | None, approvers: list[str] | None = None) -> str | None:
    """None when `by` names an acceptable person, else the reason it does not."""
    if not by or not by.strip():
        return "pass --by <the person who approved>"
    words = set(re.findall(r"[a-z0-9]+", by.lower()))
    bad = sorted(words & NOT_HUMAN_WORDS)
    if bad:
        return f"--by {by!r} names a model or a tool ({', '.join(bad)}), not a person"
    if approvers:
        if by.strip().casefold() not in {a.strip().casefold() for a in approvers}:
            return f"--by {by!r} is not on this project's approver list (.factory/config.json approvers)"
    return None


# ---------------------------------------------------------------- command parsing (guard side)
def _tokens(cmd: str) -> list[str] | None:
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return None


def parse_ops(cmd: str) -> list[dict]:
    """Find factory.py invocations that pass a human gate or feed the gates their evidence.
    Returns [{gate, by, results}] (gate None when the call is not a human gate)."""
    if "factory.py" not in cmd and "factory .py" not in cmd:
        return []
    toks = _tokens(cmd)
    if toks is None:  # unparseable: be conservative and treat it as an unknown human gate
        return [{"gate": "unknown", "by": None, "results": "--results" in cmd}]
    out = []
    for i, t in enumerate(toks):
        if not t.replace("\\", "/").rstrip("\"'").endswith("factory.py"):
            continue
        # only an interpreter running the script counts; prose that mentions factory.py (a commit
        # message, a heredoc, an echo) is not a call. A call the guard cannot see leaves no record,
        # and factory.py then refuses the gate itself.
        j = i - 1
        while j >= 0 and toks[j].startswith("-"):  # interpreter flags: py -3, python -u
            j -= 1
        prev = toks[j].replace("\\", "/").rsplit("/", 1)[-1].lower() if j >= 0 else ""
        if not _PYTHON.fullmatch(prev):
            continue
        args = []
        for a in toks[i + 1:]:
            if a in _SEP:
                break
            args.append(a)
        out.append(_classify(args))
    return out


def _flag(args: list[str], name: str) -> str | None:
    for j, a in enumerate(args):
        if a == name and j + 1 < len(args):
            return args[j + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


def _classify(args: list[str]) -> dict:
    pos, skip = [], False
    for j, a in enumerate(args):
        if skip:
            skip = False
            continue
        if a.startswith("--"):
            skip = "=" not in a and a not in ("--ack-flags", "--ack-late-entry", "--json", "--distinct", "--show", "--harden",
                                               "--change", "--not-ok", "--open", "--keep", "--fix")
            continue
        pos.append(a)
    op = pos[0] if pos else ""
    gate = None
    if op == "set" and any(s in pos[1:3] for s in HUMAN_STATES):
        gate = "set:" + next(s for s in pos[1:3] if s in HUMAN_STATES)
    elif op == "learn" and len(pos) > 1 and pos[1] in LEARN_HUMAN:
        gate = "learn:" + pos[1]
    elif op == "reopen":
        gate = "reopen"
    elif op == "clarify" and len(pos) > 1 and pos[1] in CLARIFY_HUMAN:
        gate = "clarify:" + pos[1]
    elif op == "ui-review" and len(pos) > 1 and pos[1] == "sign":
        gate = "ui-review:sign"
    elif op == "task" and len(pos) > 1 and pos[1] in TASK_HUMAN:
        gate = "task:" + pos[1]
    elif op == "mockup" and len(pos) > 1 and pos[1] in MOCKUP_HUMAN:
        gate = "mockup:" + pos[1]
    elif op == "mockup" and len(pos) > 1 and pos[1] in MOCKUP_HUMAN_WITH_BY and _flag(args, "--by"):
        gate = "mockup:" + ("keep" if pos[1] == "conflict" else pos[1])
    elif op == "pipeline" and _flag(args, "--by"):
        gate = "pipeline"
    elif op == "guard-config" and (_flag(args, "--scope-mode") or _flag(args, "--orchestrator-mode")):
        gate = "guard-config"
    elif op == "init" and _flag(args, "--approver"):
        gate = "init:approver"
    if "--ack-flags" in args:
        gate = gate or "ack-flags"
    if "--ack-late-entry" in args:  # a person accepts a plan that proves itself late
        gate = gate or "ack-late-entry"
    return {"gate": gate, "by": _flag(args, "--by") or _flag(args, "--approver"), "cwd": _flag(args, "--cwd"),
            "results": "--results" in args or any(a.startswith("--results=") for a in args)}


# ---------------------------------------------------------------- records
def _path(cwd: str) -> str:
    return os.path.join(cwd, ".factory", ASK_FILE)


def record_ask(cwd: str, gate: str, by: str | None, session: str | None) -> None:
    """Guard side: this gate and name were shown to the person in a permission prompt."""
    if not os.path.isdir(os.path.join(cwd, ".factory")):
        return
    rec = {"id": uuid.uuid4().hex[:12], "at": time.time(), "gate": gate, "by": (by or "").strip(),
           "session": session}
    with open(_path(cwd), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec) + "\n")


def _read(cwd: str) -> list[dict]:
    try:
        with open(_path(cwd), "r", encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        return []


def consume(cwd: str, gate: str, by: str) -> bool:
    """Script side: take one fresh, unused prompt record for this gate and name."""
    recs = _read(cwd)
    used = {r.get("consumed") for r in recs if r.get("consumed")}
    now = time.time()
    for r in reversed(recs):
        if r.get("consumed") or r.get("id") in used:
            continue
        if now - r.get("at", 0) > ASK_TTL_SECONDS:
            continue
        if r.get("gate") in (gate, "unknown") and r.get("by", "").casefold() == (by or "").strip().casefold():
            with open(_path(cwd), "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps({"consumed": r["id"], "at": now, "gate": gate}) + "\n")
            return True
    return False


def check(cwd: str, gate: str, by: str | None, approvers: list[str] | None) -> str | None:
    """None when the human gate may pass, else why not."""
    p = name_problem(by, approvers)
    if p:
        return p
    if in_claude_code() and not consume(cwd, gate, by or ""):
        return (f"{gate} is a human gate and this command did not reach the person through Claude Code's "
                "permission prompt (the guard saw no such command). Run it as a plain factory.py command so the "
                "prompt appears, or run it yourself in your own terminal")
    return None
