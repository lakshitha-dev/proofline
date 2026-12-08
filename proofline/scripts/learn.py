#!/usr/bin/env python3
"""Proofline learning log: what went wrong, why, how it was fixed, and the rule
that stops it happening again.

Two kinds of record, both append-only so every lesson can be traced back:

  incidents  something went wrong: a gate refused, a task failed its tests, the
             build looped back, a human asked for changes or reopened approved work.
             factory.py records these by itself (.factory/incidents.jsonl).
  lessons    the rule we take away from one or more incidents. A model may only
             PROPOSE a lesson; it becomes active when a human approves it
             (`learn approve L-3 --by <name>`). Active lessons are handed to the
             agents they apply to on every later dispatch, and each hand-off is logged.

Stores (single writer: factory.py; the guard denies everyone else):
  project  <repo>/.factory/learnings.jsonl  + .factory/LEARNINGS.md  (ids L-n)
  factory  <home>/learnings.jsonl           + <home>/LEARNINGS.md    (ids G-n)
           home = $PROOFLINE_HOME, else $FDE_FACTORY_HOME, else ~/.claude/proofline
           (or the pre-1.6 ~/.claude/fde-factory while only that one exists, with
           a warning); lessons here apply to every project.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re

import statelock

AGENTS = ["orchestrator", "intake-analyst", "researcher", "architect", "task-critic", "designer", "developer",
          "test-engineer", "reviewer", "release-docs", "ux-critic", "user-tester"]
INCIDENT_KINDS = ["refused", "task", "rework", "revision", "revision-loop", "reopen", "guard", "human", "other"]
SIMILAR = 0.5  # Jaccard similarity above which a new lesson looks like an old one
STOP = set("a an the to of in on for and or not no never always is are be by with it its this that "
           "when then than from as at do does did must should into before after any every each".split())


def now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _home_info() -> tuple[str, bool]:
    """(factory-wide store folder, True when it is the pre-1.6 folder kept as a fallback)."""
    env = os.environ.get("PROOFLINE_HOME") or os.environ.get("FDE_FACTORY_HOME")
    if env:
        return env, False
    base = os.path.join(os.path.expanduser("~"), ".claude")
    new, old = os.path.join(base, "proofline"), os.path.join(base, "fde-factory")
    if not os.path.isdir(new) and os.path.isdir(old):
        return old, True  # fail open, loud: the human-approved lessons must not vanish on upgrade
    return new, False


def factory_home() -> str:
    return _home_info()[0]


def legacy_home_warning() -> str | None:
    """One line when the factory-wide lessons still live in the pre-1.6 folder."""
    home, legacy = _home_info()
    if not legacy:
        return None
    new = os.path.join(os.path.dirname(home), "proofline")
    return (f"factory-wide lessons are read from the old folder {home}; move it to {new} "
            "(or set PROOFLINE_HOME) so Proofline finds it by its new name")


def store_dir(cwd: str, scope: str) -> str:
    return os.path.join(cwd, ".factory") if scope == "project" else factory_home()


def _read_jsonl(path: str) -> list[dict]:
    out = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def _append(path: str, rec: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- incidents
def incidents_path(cwd: str) -> str:
    return os.path.join(cwd, ".factory", "incidents.jsonl")


def incidents(cwd: str) -> list[dict]:
    """Fold the incident log: records, plus `again` (the same refusal repeated in the
    same run: counted, not a new incident) and `resolved` (closed by the script itself,
    e.g. an authoring gate that later passed)."""
    out: dict[str, dict] = {}
    for e in _read_jsonl(incidents_path(cwd)):
        ev = e.get("event")
        if ev is None and e.get("id"):
            out[e["id"]] = {**e, "count": 1}
        elif ev == "again" and e.get("id") in out:
            out[e["id"]]["count"] += 1
            out[e["id"]]["last"] = e.get("ts")
        elif ev == "resolved" and e.get("id") in out:
            out[e["id"]]["resolved"] = {k: e.get(k) for k in ("ts", "by", "reason")}
    return list(out.values())


def record_incident(cwd: str, run: dict | None, kind: str, ref: str, message: str,
                    klass: str = "process", collapse: bool = True) -> dict | None:
    """Never raises: a failure to log must not hide the original error.
    klass: 'authoring' (a document was not ready yet; it closes itself when the same gate
    passes) or 'process' (a real mistake: needs a lesson, a repeat or a human dismissal).
    The same refusal again in the same run is counted on the open incident, not logged anew."""
    try:
        if not os.path.isdir(os.path.join(cwd, ".factory")):
            return None
        rid = (run or {}).get("id")
        kind = kind if kind in INCIDENT_KINDS else "other"
        with statelock.lock(os.path.join(cwd, ".factory")):
            done = resolved_incidents(cwd)
            known = incidents(cwd)
            for i in known if collapse else []:
                if i.get("run") == rid and i["kind"] == kind and i["ref"] == ref and i["id"] not in done:
                    _append(incidents_path(cwd), {"event": "again", "id": i["id"], "ts": now(),
                                                  "message": (message or "")[:500]})
                    return {**i, "count": i["count"] + 1}
            rec = {"id": f"I-{len(known) + 1}", "ts": now(), "run": rid, "state": (run or {}).get("state"),
                   "kind": kind, "class": klass, "ref": ref, "message": (message or "")[:1500]}
            _append(incidents_path(cwd), rec)
            return rec
    except Exception:
        return None


def resolve_authoring(cwd: str, run_id: str, ref: str) -> list[str]:
    """A gate passed: close its earlier authoring refusals in this run (drafts, not mistakes)."""
    closed = []
    try:
        with statelock.lock(os.path.join(cwd, ".factory")):
            done = resolved_incidents(cwd)
            for i in incidents(cwd):
                if i.get("run") == run_id and i.get("class") == "authoring" and i["ref"] == ref \
                        and i["id"] not in done:
                    _append(incidents_path(cwd), {"event": "resolved", "id": i["id"], "ts": now(),
                                                  "by": "factory.py", "reason": f"{ref} passed later"})
                    closed.append(i["id"])
    except Exception:
        pass
    return closed


# ---------------------------------------------------------------- lessons
def lessons_path(cwd: str, scope: str) -> str:
    return os.path.join(store_dir(cwd, scope), "learnings.jsonl")


def fold(events: list[dict], scope: str) -> dict:
    """Replay the event log into {lesson id: lesson} plus dismissed incidents."""
    lessons: dict[str, dict] = {}
    dismissed: dict[str, dict] = {}
    for e in events:
        ev, lid = e.get("event"), e.get("id")
        if ev == "proposed":
            lessons[lid] = {**{k: e.get(k) for k in ("id", "run", "project", "incidents", "what", "cause", "fix",
                                                     "rule", "applies_to", "tags", "evidence", "ts", "by")},
                            "scope": scope, "status": "proposed", "repeats": [], "applied": [], "history": [e]}
        elif ev == "dismissed":
            dismissed[e.get("incident")] = e
        elif lid in lessons:
            L = lessons[lid]
            L["history"].append(e)
            if ev == "approved":
                L["status"], L["approved_by"], L["approved_at"] = "approved", e.get("by"), e.get("ts")
                if e.get("rule"):
                    L["rule"] = e["rule"]
            elif ev == "rejected":
                L["status"] = "rejected"
            elif ev == "retired":
                L["status"] = "retired"
            elif ev == "repeat":
                L["repeats"].append({k: e.get(k) for k in ("incident", "run", "ts")})
            elif ev == "applied":
                L["applied"].append({k: e.get(k) for k in ("run", "agent", "ts")})
            elif ev == "enforced":
                L["enforced_by"] = e.get("check")
                if e.get("lint"):
                    L["lint"] = e["lint"]
    return {"lessons": lessons, "dismissed": dismissed}


def load(cwd: str, scope: str) -> dict:
    return fold(_read_jsonl(lessons_path(cwd, scope)), scope)


def all_lessons(cwd: str) -> dict[str, dict]:
    out = {}
    for scope in ("project", "factory"):
        out.update(load(cwd, scope)["lessons"])
    return out


def lint_rule_problem(pattern: str, files: str, message: str) -> str | None:
    """Why a lesson's lint cannot be stored, or None. The message must say how to fix it, not only what is wrong."""
    try:
        re.compile(pattern)
    except re.error as exc:
        return f"--pattern is not a valid regular expression: {exc}"
    if not files or not files.strip():
        return "--files needs a glob of the files the lint reads, e.g. 'src/**/*.ts'"
    if not message or len(message.split()) < 4:
        return "--message must tell the developer how to fix it (4 words or more)"
    return None


def _glob_match(rel: str, pattern: str) -> bool:
    import fnmatch
    rel = rel.replace("\\", "/")
    for g in [x.strip() for x in pattern.split(",") if x.strip()]:
        if fnmatch.fnmatch(rel, g) or (g.startswith("**/") and fnmatch.fnmatch(rel, g[3:])):
            return True
        if "/**/" in g and fnmatch.fnmatch(rel, g.replace("/**/", "/")):
            return True
    return False


def lint(cwd: str, paths: list[str]) -> list[str]:
    """Lessons turned into checks: each approved lesson with a lint scans the files its glob names.
    One line per hit: where, which lesson, how to fix it."""
    rules = [L for L in all_lessons(cwd).values() if L.get("status") == "approved" and L.get("lint")]
    out = []
    for rel in paths:
        rel = rel.replace("\\", "/")
        full = rel if os.path.isabs(rel) else os.path.join(cwd, rel)
        mine = [L for L in rules if _glob_match(rel, L["lint"]["files"])]
        if not mine or not os.path.isfile(full):
            continue
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        for L in mine:
            rx = re.compile(L["lint"]["pattern"])
            for n, line in enumerate(lines, 1):
                if rx.search(line):
                    out.append(f"{rel}:{n}: {L['id']} {L['lint']['message']}")
                    break
    return out


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9._-]+", (text or "").lower()) if w not in STOP}


def similarity(a: dict, b: dict) -> float:
    wa = _words(a.get("rule", "")) | set(a.get("tags") or [])
    wb = _words(b.get("rule", "")) | set(b.get("tags") or [])
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def resolved_incidents(cwd: str) -> set[str]:
    """Incidents that already have a lesson (any status, either scope), a repeat, or a dismissal."""
    done = {i["id"] for i in incidents(cwd) if i.get("resolved")}
    for scope in ("project", "factory"):
        st = load(cwd, scope)
        done |= set(st["dismissed"])
        for L in st["lessons"].values():
            if L.get("project") in (None, os.path.abspath(cwd)):
                done |= set(L.get("incidents") or [])
                done |= {r["incident"] for r in L["repeats"]}
    return done


def open_items(cwd: str, run_id: str | None = None) -> dict:
    """What still needs a decision: incidents with no lesson, lessons awaiting a human."""
    res = resolved_incidents(cwd)
    inc = [i for i in incidents(cwd) if i["id"] not in res and (run_id is None or i.get("run") == run_id)]
    pending = [L for L in all_lessons(cwd).values() if L["status"] == "proposed"
               and (run_id is None or L.get("run") == run_id)]
    return {"incidents": inc, "pending": pending}


def rules_for(cwd: str, agent: str) -> list[dict]:
    out = []
    for L in all_lessons(cwd).values():
        if L["status"] != "approved":
            continue
        to = L.get("applies_to") or []
        if "all" in to or agent in to or agent == "all":
            out.append(L)
    return sorted(out, key=lambda L: (-len(L["repeats"]), L["id"]))


def format_rules(lessons: list[dict], agent: str) -> str:
    if not lessons:
        return ""
    lines = [f"Lessons from earlier runs for {agent} (approved by a human after a real mistake; "
             "follow each one as a rule; if one conflicts with your task, stop and report the conflict):"]
    for L in lessons:
        rep = f" (broken {len(L['repeats'])}x before: take extra care)" if L["repeats"] else ""
        lines.append(f"- {L['id']}: {L['rule']}{rep}")
    return "\n".join(lines)


# ---------------------------------------------------------------- render
def _cell(s) -> str:
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")


def render(cwd: str, scope: str) -> str:
    st = load(cwd, scope)
    L = st["lessons"]
    title = "Factory-wide lessons" if scope == "factory" else "Lessons learned in this project"
    out = [f"# {title}", "",
           "Generated by `factory.py learn` from `learnings.jsonl`; do not edit by hand. "
           "A lesson is active only after a human approves it.", ""]
    active = [x for x in L.values() if x["status"] == "approved"]
    out += ["## Active", ""]
    if active:
        out += ["| Id | Rule | Applies to | Approved | From | Broken again | Handed to agents | Enforced by |",
                "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for x in active:
            src = f"run {x.get('run') or '-'}; {', '.join(x.get('incidents') or []) or '-'}"
            out.append(f"| {x['id']} | {_cell(x['rule'])} | {_cell(', '.join(x.get('applies_to') or []))} | "
                       f"{_cell(x.get('approved_by'))} {_cell((x.get('approved_at') or '')[:10])} | {_cell(src)} | "
                       f"{len(x['repeats'])} | {len({a['run'] for a in x['applied']})} runs | "
                       f"{_cell(x.get('enforced_by') or 'prompt only')} |")
    else:
        out.append("None yet.")
    out += ["", "## Waiting for a human", ""]
    pend = [x for x in L.values() if x["status"] == "proposed"]
    out += [f"- **{x['id']}** {_cell(x['rule'])} (proposed {x['ts'][:10]}, run {x.get('run')})" for x in pend] or ["None."]
    out += ["", "## Trail", ""]
    for x in L.values():
        out += [f"### {x['id']}: {x['rule']}", "",
                f"- Status: {x['status']}",
                f"- What went wrong: {x.get('what')}",
                f"- Root cause: {x.get('cause')}",
                f"- Fix applied: {x.get('fix')}",
                f"- Incidents: {', '.join(x.get('incidents') or []) or '-'} (run {x.get('run') or '-'})",
                f"- Evidence: {', '.join(x.get('evidence') or []) or '-'}"]
        for e in x["history"][1:]:
            who = e.get("by") or e.get("agent") or ""
            what = e.get("reason") or e.get("incident") or e.get("check") or e.get("run") or ""
            out.append(f"- {e.get('ts', '')[:16]} {e['event']} {who} {what}".rstrip())
        out.append("")
    if scope == "project":
        dis = st["dismissed"]
        if dis:
            out += ["## Incidents closed without a lesson", ""]
            out += [f"- {i}: {_cell(d.get('reason'))} ({d.get('by')})" for i, d in dis.items()]
    path = os.path.join(store_dir(cwd, scope), "LEARNINGS.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out).rstrip() + "\n")
    return path


def next_id(cwd: str, scope: str) -> str:
    prefix = "G" if scope == "factory" else "L"
    return f"{prefix}-{len(load(cwd, scope)['lessons']) + 1}"


def append_event(cwd: str, scope: str, rec: dict) -> None:
    rec.setdefault("ts", now())
    with statelock.lock(store_dir(cwd, scope)):
        _append(lessons_path(cwd, scope), rec)
        render(cwd, scope)


def propose_event(cwd: str, scope: str, rec: dict) -> str:
    """Allocate the next id and append the proposal under one lock, so two proposals never share an id."""
    with statelock.lock(store_dir(cwd, scope)):
        rec["id"] = next_id(cwd, scope)
        rec.setdefault("ts", now())
        _append(lessons_path(cwd, scope), rec)
        render(cwd, scope)
    return rec["id"]


def scope_of(lesson_id: str) -> str:
    return "factory" if lesson_id.upper().startswith("G-") else "project"
