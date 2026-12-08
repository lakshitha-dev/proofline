#!/usr/bin/env python3
"""The Proofline Tracker: one live page per project, from setup to the last run.

  tracker_data(cwd)  the whole project as one JSON model (schema 1): setup, totals, standalone work, what needs
                     the person, and per run its phases (time and cost), agents, running agents, waves,
                     quality, traceability, journal, gates, guard decisions, questions and lessons
  write(cwd)         fills templates/tracker/index.html with the model and writes .factory/tracker.html only
                     when something changed; returns {path, changed}

Read-only over .factory/ and specs/. The page is a generated view: factory.py and the agent hooks call write();
nothing else writes it. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(HERE), "templates", "tracker", "index.html")
PLACEHOLDER = "/*__TRACKER_DATA__*/"
PAGE = "tracker.html"
SCHEMA = 1
JOURNAL_LIMIT = 500
PREFIX = "proofline:"
RUNNING_FOR = _dt.timedelta(hours=4)   # a start with no stop after this long is a lost session, not running

# (key, name, the state whose arrival ends the phase, is a human gate)
PHASES = [("setup", "Setup", None, False), ("before", "Before the run", None, False),
          ("intake", "Intake", "intake", False), ("clarify", "Clarify", "clarified", False),
          ("research", "Research", "researched", False),
          ("proposal", "Proposal + mockup (gate 1)", "mock_approved", True),
          ("tasks", "Atomic tasks", "tasks_ready", False), ("tests", "Tests first", "tests_red", False),
          ("build", "Build", "verifying", False), ("verify", "Verify", "review", False),
          ("review", "Review + UI sign-off", "pr_ready", False), ("handoff", "Hand-off", "done", True)]
WORKING = {"intake": "clarify", "clarified": "research", "researched": "proposal", "proposed": "proposal",
           "mock_approved": "tasks", "tasks_ready": "tests", "tests_red": "build", "building": "build",
           "verifying": "verify", "review": "review", "pr_ready": "handoff"}
SIMPLE_KEYS = ("setup", "before", "intake", "build", "verify", "review", "handoff")
ORDER = [p[0] for p in PHASES]


def _jsonl(path: str) -> list[dict]:
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    out.append(rec)
    except OSError:
        pass
    return out


def _json(path: str, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _t(ts) -> _dt.datetime | None:
    try:
        return _dt.datetime.fromisoformat(str(ts)).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


def _secs(a, b) -> int | None:
    ta, tb = _t(a), _t(b)
    return max(int((tb - ta).total_seconds()), 0) if ta and tb else None


def _agent(name) -> str:
    name = str(name or "?")
    return name[len(PREFIX):] if name.startswith(PREFIX) else name


def _model(models: dict) -> str:
    names = sorted(models or {}, key=lambda m: -int((models[m] or {}).get("output_tokens") or 0))
    return ", ".join(n.replace("claude-", "") for n in names) or "?"


# ---------------------------------------------------------------- ledger: cost events
def _row_usd(row: dict, prices: dict) -> float | None:
    import cost
    total, priced = 0.0, True
    for model, u in (row.get("models") or {}).items():
        c = cost.usd(model, u, prices)
        if c is None:
            priced = False
        else:
            total += c
    return total if priced else (total or None)


def cost_events(cwd: str, prices: dict) -> list[dict]:
    """Every ledger row as a cost event at its time. Main-session rows are cumulative snapshots, so each
    snapshot contributes only what was spent since the previous snapshot of the same session."""
    events, last = [], {}
    for r in _jsonl(os.path.join(cwd, ".factory", "ledger.jsonl")):
        if not r.get("cumulative") and not r.get("models") and not r.get("tool_calls"):
            continue  # a subagent whose transcript the hook could not read: nothing to show or price
        usd = _row_usd(r, prices)
        if r.get("cumulative"):
            key = r.get("session") or "?"
            prev = last.get(key, 0.0)
            last[key] = usd or prev
            usd = max((usd or prev) - prev, 0.0)
        events.append({**r, "usd": usd, "main": bool(r.get("cumulative"))})
    return events


# ---------------------------------------------------------------- phases
def _segments(run: dict) -> list[tuple[str, str, str | None]]:
    """(phase key, start, end) for every stretch of time the run spent working on a phase."""
    marks = [(h["ts"], h["state"]) for h in run.get("history") or [] if h.get("state") and h.get("ts")]
    out = []
    for i, (ts, state) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else None
        key = WORKING.get(state)
        if key:
            out.append((key, ts, end))
    return out


def _phase_of(ts, segs, intake_ts) -> str:
    t = _t(ts)
    if t is None or (intake_ts and t < _t(intake_ts)):
        return "before"
    for key, a, b in segs:
        if _t(a) <= t and (b is None or t < _t(b)):
            return key
    return segs[-1][0] if segs else "before"


SITTING_GAP = _dt.timedelta(hours=2)


def _before(events: list[dict], since, intake_ts) -> list[dict]:
    """The project-level work in the sitting that led to the run: events with no run, after `since`, before
    intake, with no gap over two hours between them and up to intake. Older work stays standalone."""
    if not intake_ts or not _t(intake_ts):
        return []
    pool = [e for e in events if e.get("run") is None and _t(e.get("ts")) and _t(e["ts"]) < _t(intake_ts)
            and (not since or not _t(since) or _t(e["ts"]) >= _t(since))]
    pool.sort(key=lambda e: _t(e["ts"]))
    out, edge = [], _t(intake_ts)
    for e in reversed(pool):
        if edge - _t(e["ts"]) > SITTING_GAP:
            break
        out.append(e)
        edge = _t(e["ts"])
    return out[::-1]


def phases(run: dict, events: list[dict], journal: list[dict], setup: dict, before_from) -> list[dict]:
    segs = _segments(run)
    intake_ts = next((h["ts"] for h in run.get("history") or [] if h.get("state") == "intake"), None)
    state = run.get("state")
    current = WORKING.get(state)
    reached = {h.get("state") for h in run.get("history") or []}
    keys = SIMPLE_KEYS if run.get("pipeline") == "simple" else ORDER
    rows = {k: {"key": k, "name": n, "gate": g, "status": "pending", "start": None, "seconds": None,
                "usd": 0.0, "agents": 0, "summary": ""} for k, n, _, g in PHASES if k in keys}
    for key, a, b in segs:
        row = rows.get(key)
        if not row:
            continue
        row["start"] = row["start"] or a
        if b:
            row["seconds"] = (row["seconds"] or 0) + (_secs(a, b) or 0)
    for k, _, end_state, _ in PHASES:
        if k not in rows:
            continue
        if k in ("setup", "before", "intake") or state == "done" or (end_state in reached and k != current):
            rows[k]["status"] = "done"
        if k == current and state not in ("parked", "abandoned", "done"):
            rows[k]["status"] = "active"
            rows[k]["seconds"] = None
    rows["setup"].update(start=setup.get("ts"), seconds=setup.get("seconds"), usd=setup.get("usd") or 0.0,
                         summary=setup.get("summary", ""))
    rows["intake"].update(start=intake_ts, seconds=0)
    before = _before(events, before_from, intake_ts)
    for e in events:
        if e.get("run") == run["id"]:
            key = _phase_of(e.get("ts"), segs, intake_ts)
        elif any(e is x for x in before):
            key = "before"
        else:
            continue
        row = rows.get(key) or rows.get("before")
        row["usd"] += e.get("usd") or 0.0
        if not e.get("main"):
            row["agents"] += 1
    if before:
        rows["before"].update(start=before[0]["ts"], seconds=_secs(before[0]["ts"], before[-1]["ts"]))
    for j in journal:
        key = _phase_of(j.get("ts"), segs, intake_ts)
        if j.get("kind") == "result" and key in rows:
            rows[key]["summary"] = j.get("text", "")
    out = [rows[k] for k in keys]
    for r in out:
        r["usd"] = round(r["usd"], 2)
    return out


# ---------------------------------------------------------------- agents
def agents(cwd: str, run: dict, events: list[dict], journal: list[dict]) -> tuple[list[dict], list[dict]]:
    starts = _jsonl(os.path.join(cwd, ".factory", "runs", run["id"], "agents.jsonl"))
    start_of = {s.get("agent_id"): s.get("ts") for s in starts if s.get("event") == "start"}
    rows = []
    for e in events:
        if e.get("run") != run["id"] or e.get("main"):
            continue
        models = e.get("models") or {}
        tin = sum(int(u.get("input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0)
                  + int(u.get("cache_creation_input_tokens") or 0) for u in models.values())
        rows.append({"ts": e.get("ts"), "agent": _agent(e.get("agent")), "agent_id": e.get("agent_id"),
                     "model": _model(models), "seconds": _secs(start_of.get(e.get("agent_id")), e.get("ts")),
                     "tools": int(e.get("tool_calls") or 0), "tok_in": tin,
                     "tok_out": sum(int(u.get("output_tokens") or 0) for u in models.values()),
                     "usd": None if e.get("usd") is None else round(e["usd"], 2), "task": "", "result": ""})
    for res in (j for j in journal if j.get("kind") == "result"):
        mine = [r for r in rows if r["agent"] == _agent(res.get("agent")) and not r["result"]]
        before = [r for r in mine if _t(r["ts"]) and _t(res.get("ts")) and _t(r["ts"]) <= _t(res["ts"])]
        pick = before[-1] if before else (mine[0] if mine else None)
        if pick:
            pick["task"], pick["result"] = res.get("task") or "", res.get("text") or ""
    done = {r.get("agent_id") for r in _jsonl(os.path.join(cwd, ".factory", "ledger.jsonl")) if r.get("agent_id")}
    now = _dt.datetime.now()
    running = [{"agent": _agent(s.get("agent")), "agent_id": s.get("agent_id"), "start": s.get("ts")}
               for s in starts if s.get("event") == "start" and s.get("agent_id") not in done
               and _t(s.get("ts")) and now - _t(s["ts"]) < RUNNING_FOR]
    return rows, running


# ---------------------------------------------------------------- the rest of a run
def waves(cwd: str, run: dict) -> list[list[dict]]:
    import checks
    import report
    if not run.get("change_dir"):
        return []
    tasks = checks.parse_tasks(report._read(os.path.join(cwd, run["change_dir"], "tasks.md")))["tasks"]
    ladder, commits = run.get("ladder") or {}, run.get("task_commits") or {}
    cp, deferred = run.get("checkpoint") or {}, run.get("deferred") or {}
    done_at = {h.get("task"): h.get("ts", "") for h in run.get("history") or [] if h.get("action") == "done"}

    def later(t):  # done, with browser tests that no passing checkpoint has run since
        return bool(tasks[t]["mark"] == "x" and deferred.get(t)
                    and not (cp.get("ok") and cp.get("ts", "") >= done_at.get(t, "")))
    return [[{"id": t, "title": tasks[t]["title"], "mark": tasks[t]["mark"],
              "fails": (ladder.get(t) or {}).get("failures", 0), "commit": (commits.get(t) or "")[:10],
              **({"deferred": deferred[t]} if later(t) else {})}
             for t in w if t in tasks] for w in run.get("waves") or []]


def checkpoint(run: dict) -> dict | None:
    cp = run.get("checkpoint")
    if not cp:
        return None
    return {k: cp.get(k) for k in ("ok", "ts", "seconds", "slowest", "reopened", "error") if cp.get(k) is not None}


def human_gates(cwd: str) -> list[dict]:
    """Every human gate that passed: a permission-prompt record the script consumed (human_gate.py)."""
    recs = _jsonl(os.path.join(cwd, ".factory", "human-asks.jsonl"))
    asks = {r["id"]: r for r in recs if r.get("id")}
    out = []
    for r in recs:
        ask = asks.get(r.get("consumed"))
        if ask is None:
            continue
        try:
            ts = _dt.datetime.fromtimestamp(float(r.get("at"))).isoformat(timespec="seconds")
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        out.append({"gate": r.get("gate") or ask.get("gate"), "by": ask.get("by"), "ts": ts})
    return out


def _near(a, b, seconds=120) -> bool:
    return (_secs(a, b) or 0) <= seconds and (_secs(b, a) or 0) <= seconds


def gates(run: dict, journal: list[dict], passed: list[dict], since=None, until=None) -> list[dict]:
    """The run's passed human gates: the journal's gate entries, the consumed prompt records inside the run's
    time window, and person-authored state changes in the history; each gate once."""
    out = [{"gate": j["gate"], "by": j.get("by"), "ts": j.get("ts")} for j in journal if j.get("gate")]
    found = [g for g in passed if _t(g["ts"]) and (not since or _t(g["ts"]) >= _t(since))
             and (not until or _t(g["ts"]) < _t(until))]
    found += [{"gate": f"set:{h['state']}", "by": h["by"], "ts": h.get("ts")} for h in run.get("history") or []
              if h.get("state") and h.get("by") and h["by"] not in ("factory", "factory.py", "model-proposal")]
    for g in found:
        if not any(x["gate"] == g["gate"] and _near(x["ts"], g["ts"]) for x in out):
            out.append(g)
    return sorted(out, key=lambda g: str(g["ts"]))


def guard(audit: list[dict], since=None, until=None) -> dict:
    out: dict[str, dict] = {}
    for a in audit:
        if a.get("event") not in ("ask", "deny"):
            continue
        t = _t(a.get("ts"))
        if (since and t and t < _t(since)) or (until and t and t >= _t(until)):
            continue
        role = _agent(a.get("agent_type")) if a.get("agent_type") else "orchestrator"
        row = out.setdefault(role, {"asked": 0, "denied": 0})
        row["asked" if a["event"] == "ask" else "denied"] += 1
    return out


def questions(cwd: str, run: dict) -> tuple[dict, list[str]]:
    import clarify
    try:
        if not clarify.exists(cwd, run):
            return {"raised": 0, "blocking": 0, "decided": 0, "open": 0}, []
        rec = clarify.load(cwd, run)
        s = clarify.summary(rec)
        blocking = sum(1 for q in rec["questions"].values() if q.get("blocking") or q.get("family") == "raised")
        return {"raised": s["total"], "blocking": blocking, "decided": s["decided"], "open": s["open"]}, \
            s["open_blocking"]
    except Exception:
        return {"raised": 0, "blocking": 0, "decided": 0, "open": 0}, []


def needs_you(run: dict, open_blocking: list[str], open_items: dict) -> list[dict]:
    rid, state, out = run["id"], run.get("state"), []
    if open_blocking:
        out.append({"kind": "question", "run": rid, "text": f"Answer {len(open_blocking)} blocking question(s): "
                    + ", ".join(open_blocking[:6]), "command": f'F clarify answer {open_blocking[0]}="…" --by "<you>"'})
    if state == "proposed":
        out.append({"kind": "gate", "run": rid, "text": "Approve the mockup, or ask for changes screen by screen",
                    "command": 'F set mock_approved --by "<you>"'})
    unsigned = [s for s in run.get("screens") or {} if s not in (run.get("ui_review") or {})]
    if state in ("verifying", "review") and unsigned:
        out.append({"kind": "gate", "run": rid, "text": "Sign the built screens: " + ", ".join(unsigned),
                    "command": f'F ui-review sign {unsigned[0]} --by "<you>"'})
    if state == "pr_ready":
        out.append({"kind": "gate", "run": rid, "text": "Open the pull request, then close the run",
                    "command": 'F set done --by "<you>"'})
    for L in open_items.get("pending") or []:
        out.append({"kind": "lesson", "run": rid, "text": f"Decide on lesson {L['id']}: {L.get('rule') or ''}",
                    "command": f'F learn approve {L["id"]} --by "<you>"'})
    for i in open_items.get("incidents") or []:
        out.append({"kind": "incident", "run": rid, "text": f"{i['id']} has no lesson: {i.get('ref')}",
                    "command": f'F learn dismiss {i["id"]} --reason "…" --by "<you>"'})
    return out


def _journal(cwd: str, run_id: str | None) -> tuple[list[dict], int]:
    path = os.path.join(cwd, ".factory", *(("runs", run_id) if run_id else ()), "journal.jsonl")
    rows = _jsonl(path)
    return rows[-JOURNAL_LIMIT:][::-1], max(len(rows) - JOURNAL_LIMIT, 0)


def run_model(cwd: str, run: dict, events: list[dict], audit: list[dict], passed: list[dict], setup: dict,
              before_from, until, current: bool) -> dict:
    import learn
    import report
    journal, omitted = _journal(cwd, run["id"])
    chron = journal[::-1]
    ag, running = agents(cwd, run, events, chron)
    q, open_blocking = questions(cwd, run)
    try:
        items = learn.open_items(cwd, run["id"])
        lessons = [{"id": L["id"], "rule": L.get("rule"), "status": L["status"], "repeats": len(L["repeats"])}
                   for L in learn.all_lessons(cwd).values()]
    except Exception:
        items, lessons = {"incidents": [], "pending": []}, []
    m = report.run_metrics(cwd, run)
    ph = phases(run, events, chron, setup, before_from)
    start = next((h.get("ts") for h in run.get("history") or []), None)
    g = gates(run, chron, passed, start, until)
    gd = guard(audit, start, until)
    usd = round(sum(p["usd"] for p in ph), 2)
    return {
        "id": run["id"], "title": run.get("title", run["id"]), "lane": run.get("lane"), "size": run.get("size"),
        "pipeline": run.get("pipeline"), "state": run.get("state"), "current": current,
        "approver": (run.get("approval") or {}).get("by"), "next": run.get("next") or [],
        "kpis": {"phases_done": sum(1 for p in ph if p["status"] == "done"), "phases": len(ph),
                 "agent_runs": len(ag), "usd": usd, "gates": len(g),
                 "denied": sum(v["denied"] for v in gd.values()),
                 "questions": f"{q['decided']}/{q['raised']}" if q["raised"] else "-"},
        "phases": ph, "agents": ag, "running": running, "waves": waves(cwd, run), "checkpoint": checkpoint(run),
        "quality": {k: m.get(k) for k in ("tasks", "first_try", "escalations", "rework_loops", "coverage",
                                          "mutation", "a11y_blocking", "fidelity", "user_test_p0_p1", "usd_per_ac")},
        "mockup": report.mockup_summary(cwd, run) if run.get("change_dir") else None,
        "trace": [{"ac": r["ac"], "text": r["text"], "tasks": [t["id"] for t in r["tasks"]],
                   "tests": [{"id": t["id"], "status": t["status"]} for t in r["tests"]],
                   "screens": r["screens"], "proven": r["proven"]} for r in report.trace(cwd, run)],
        "journal": journal, "journal_omitted": omitted, "gates": g, "guard": gd, "questions": q,
        "lessons": lessons, "needs_you": needs_you(run, open_blocking, items),
    }


# ---------------------------------------------------------------- project
def _runs(cwd: str) -> list[dict]:
    root = os.path.join(cwd, ".factory", "runs")
    out = []
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        r = _json(os.path.join(root, name, "run.json"))
        if isinstance(r, dict) and r.get("id"):
            out.append(r)
    return out


def _setup(cwd: str, cfg: dict, events: list[dict], first_intake) -> dict:
    doc = _json(os.path.join(cwd, ".factory", "doctor.json"), {}) or {}
    ts = cfg.get("created") or doc.get("ts")
    if not ts:
        stamps = [e.get("ts") for e in events if e.get("ts")]
        ts = min(stamps) if stamps else None
    end = doc.get("ts") or ts
    usd = sum(e.get("usd") or 0.0 for e in events if e.get("run") is None and _t(e.get("ts")) and _t(end)
              and _t(e["ts"]) <= _t(end) + _dt.timedelta(minutes=5)
              and (not first_intake or _t(e["ts"]) < _t(first_intake)))
    items = doc.get("items") or []
    ok = [i for i in items if i.get("status") == "ok"]
    req = [i for i in items if i.get("required")]
    opt = [i for i in items if not i.get("required")]
    missing = [{"item": i.get("name"), "blocks": i.get("needed_by") or "", "fix": i.get("fix") or ""}
               for i in opt if i not in ok]
    counts = {"required_ok": sum(1 for i in req if i in ok), "required": len(req),
              "optional_ok": sum(1 for i in opt if i in ok), "optional": len(opt), "missing": missing}
    summary = (f"Doctor: {counts['required_ok']} of {len(req)} required ok, {counts['optional_ok']} of "
               f"{len(opt)} optional ok") if items else ""
    until = (_t(end) + _dt.timedelta(minutes=5)).isoformat(timespec="seconds") if _t(end) else None
    return {"ts": ts, "until": until, "doctor_ts": doc.get("ts"), "seconds": _secs(ts, end) if doc.get("ts") else None, "usd": round(usd, 2),
            "summary": summary, "doctor": counts if items else None}


def tracker_data(cwd: str) -> dict:
    import cost
    cfg = _json(os.path.join(cwd, ".factory", "config.json"), {}) or {}
    try:
        prices = cost.load_prices()
    except (OSError, ValueError):
        prices = {"models": {}, "cache_write_5m_multiplier": 1.25, "cache_write_1h_multiplier": 2.0}
    events = cost_events(cwd, prices)
    audit = _jsonl(os.path.join(cwd, ".factory", "audit.jsonl.1")) + \
        _jsonl(os.path.join(cwd, ".factory", "audit.jsonl"))
    runs = _runs(cwd)
    passed = human_gates(cwd)
    try:
        with open(os.path.join(cwd, ".factory", "current_run"), "r", encoding="utf-8") as f:
            current = f.read().strip()
    except OSError:
        current = ""
    starts = [next((h.get("ts") for h in r.get("history") or [] if h.get("state") == "intake"), None) for r in runs]
    setup = _setup(cwd, cfg, events, starts[0] if starts else None)
    models, prev_end = [], setup.get("until") or setup.get("ts")
    for i, r in enumerate(runs):
        until = starts[i + 1] if i + 1 < len(starts) else None
        # setup is the project's, counted once: in the first run
        mine = setup if i == 0 else {**setup, "usd": 0.0, "seconds": None, "summary": "Set up before the first run"}
        models.append(run_model(cwd, r, events, audit, passed, mine, prev_end, until, r["id"] == current))
        prev_end = starts[i] or prev_end
    pjournal, _ = _journal(cwd, None)
    unpriced = sorted({m for e in events if e.get("usd") is None for m in (e.get("models") or {})})
    standalone = [{"ts": e.get("ts"), "agent": _agent(e.get("agent")), "usd": round(e.get("usd") or 0.0, 2)}
                  for e in events if e.get("run") is None and not e.get("main")]
    activity = sorted([dict(j, run=m["id"]) for m in models for j in m["journal"][:10]] +
                      [dict(j, run=None) for j in pjournal[:10]], key=lambda j: str(j.get("ts")), reverse=True)[:10]
    lessons = models[-1]["lessons"] if models else []
    return {
        "schema": SCHEMA, "generated": _dt.datetime.now().isoformat(timespec="seconds"),
        "project": {
            "name": os.path.basename(os.path.abspath(cwd)), "approver": ", ".join(cfg.get("approvers") or []),
            "tracker_url": cfg.get("tracker_url"), "setup": setup,
            "totals": {"usd": round(sum(e.get("usd") or 0.0 for e in events), 2),
                       "agent_runs": sum(1 for e in events if not e.get("main")),
                       "gates": sum(len(m["gates"]) for m in models),
                       "guard": {"asked": sum(1 for a in audit if a.get("event") == "ask"),
                                 "denied": sum(1 for a in audit if a.get("event") == "deny")},
                       "lessons": {"approved": sum(1 for L in lessons if L["status"] == "approved"),
                                   "pending": sum(1 for L in lessons if L["status"] == "proposed")},
                       "runs": {"open": sum(1 for r in runs if r.get("state") not in ("done", "abandoned")),
                                "done": sum(1 for r in runs if r.get("state") == "done")},
                       "unpriced": unpriced},
            "standalone": standalone + [dict(j) for j in pjournal[:20]],
            "needs_you": [n for m in models for n in m["needs_you"]],
            "activity": activity,
        },
        "runs": models,
    }


# ---------------------------------------------------------------- the page
GENERATED = re.compile(r'"generated":\s*"[^"]*"')


def render(data: dict, template: str | None = None) -> str:
    if template is None:
        with open(TEMPLATE, "r", encoding="utf-8") as f:
            template = f.read()
    blob = json.dumps(data, separators=(",", ":"), default=str).replace("<", "\\u003c")
    return template.replace(PLACEHOLDER, blob, 1)


def write(cwd: str) -> dict:
    """Write .factory/tracker.html if the model changed (ignoring the generated stamp)."""
    path = os.path.join(cwd, ".factory", PAGE)
    page = render(tracker_data(cwd))
    try:
        with open(path, "r", encoding="utf-8") as f:
            old = f.read()
    except OSError:
        old = None
    if old is not None and GENERATED.sub("", old) == GENERATED.sub("", page):
        return {"path": ".factory/" + PAGE, "changed": False}
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    os.replace(tmp, path)
    return {"path": ".factory/" + PAGE, "changed": True}


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    print(json.dumps(tracker_data(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()), indent=2, default=str))
