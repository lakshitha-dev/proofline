#!/usr/bin/env python3
"""Deterministic checks behind the factory's gates. A model writes the documents;
these functions decide whether they are good enough to move on.

  checks.py research  <research.md>
  checks.py proposal  <proposal.md> [--mockup-report <report.json>] [--mockup <index.html>]
  checks.py tasks     <tasks.md> --proposal <proposal.md> [--max-files 1]
  checks.py critique  <task-critique.md> --tasks <tasks.md>
  checks.py testplan  <testplan.md> --proposal <proposal.md> --tasks <tasks.md>

Each prints {"ok": bool, "errors": [...], ...} as JSON and exits 0 when ok, 1 otherwise.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ID = r"(?:FR|NFR|AC|EC)-\d+"
TEST_GLOBS = re.compile(
    r"(^|/)(tests?|e2e|__tests__)/|(\.|_)(test|spec)s?\.[a-z]+$|(^|/)test_[^/]+\.py$|Tests?(/|\.cs$)",
    re.IGNORECASE,
)


def read(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def section(text: str, name: str) -> str:
    """Body of a `## name` section (case-insensitive prefix match), '' if missing."""
    m = re.search(r"(?im)^##\s+" + re.escape(name) + r"[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.DOTALL)
    return m.group(1) if m else ""


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


# ---------------------------------------------------------------- research
def check_research(path: str) -> dict:
    errors = []
    if not os.path.isfile(path):
        return {"ok": False, "errors": [f"missing {path}"]}
    t = strip_comments(read(path))
    urls = set(re.findall(r"https?://[^\s)\]>]+", t))
    if len(urls) < 2:
        errors.append(f"needs at least 2 cited source URLs, found {len(urls)}")
    rec = section(t, "Recommend")
    if not rec.strip():
        errors.append("missing a '## Recommendations' section")
    else:
        lines = [l for l in rec.splitlines() if l.strip().startswith(("-", "|")) and not set(l.strip()) <= set("|-: ")]
        rows = [l for l in lines if not re.match(r"^\|\s*(library|package|component|item)\b", l.strip(), re.I)]
        unversioned = [l.strip()[:80] for l in rows if not re.search(r"\b\d+(\.\d+)+\b|\bn/a\b|\bno library\b", l, re.I)]
        if not rows:
            errors.append("Recommendations section lists nothing")
        for u in unversioned:
            errors.append(f"recommendation without a version: {u}")
    return {"ok": not errors, "errors": errors, "sources": len(urls)}


# ---------------------------------------------------------------- proposal
def parse_proposal(text: str) -> dict:
    t = strip_comments(text)
    frs = re.findall(r"\*\*(FR-\d+)\*\*", section(t, "Functional requirements"))
    nfrs = re.findall(r"\*\*(NFR-\d+)\*\*", section(t, "Non-functional requirements"))
    acs = {}
    for line in section(t, "Acceptance criteria").splitlines():
        m = re.match(r"^\s*[-*]\s*\*\*(AC-\d+)\*\*\s*(.*)$", line)
        if not m:
            continue
        rest = m.group(2)
        refs = re.findall(r"(?:N?FR-\d+)", rest.split("Given")[0] if "Given" in rest else rest[:60])
        acs.setdefault(m.group(1), []).append({
            "refs": refs, "ui": bool(re.search(r"\[UI\]", rest, re.I)), "rule": bool(re.search(r"\[RULE\]", rest, re.I)),
            "gwt": bool(re.search(r"\bgiven\b.+\bwhen\b.+\bthen\b", rest, re.I)), "text": rest.strip(),
        })
    ecs = {}
    for line in section(t, "Edge cases").splitlines():
        m = re.match(r"^\s*[-*]\s*\*\*(EC-\d+)\*\*\s*(.*)$", line)
        if m:
            ecs.setdefault(m.group(1), []).append(re.findall(r"AC-\d+", m.group(2)))
    return {"frs": frs, "nfrs": nfrs, "acs": acs, "ecs": ecs}


REQUIRED_SECTIONS = ["Problem", "Outcome", "Functional requirements", "Acceptance criteria", "Edge cases",
                     "Screens", "Out of scope", "Risks"]


def check_proposal(path: str, mockup: str | None = None, report: str | None = None) -> dict:
    errors = []
    if not os.path.isfile(path):
        return {"ok": False, "errors": [f"missing {path}"]}
    text = read(path)
    for s in REQUIRED_SECTIONS:
        if not section(strip_comments(text), s).strip():
            errors.append(f"section '{s}' is missing or empty")
    p = parse_proposal(text)
    if not p["frs"]:
        errors.append("no functional requirements (**FR-n**)")
    if len(set(p["frs"])) != len(p["frs"]):
        errors.append("duplicate FR ids")
    if not p["acs"]:
        errors.append("no acceptance criteria (**AC-n**)")
    covered = set()
    for ac, entries in p["acs"].items():
        if len(entries) > 1:
            errors.append(f"{ac} is defined more than once")
        e = entries[0]
        if not e["gwt"]:
            errors.append(f"{ac} is not written as Given / when / then")
        if not e["refs"]:
            errors.append(f"{ac} does not reference an FR, e.g. '(FR-1)'")
        for r in e["refs"]:
            if r not in p["frs"] and r not in p["nfrs"]:
                errors.append(f"{ac} references unknown {r}")
            covered.add(r)
    for fr in p["frs"]:
        if fr not in covered:
            errors.append(f"{fr} has no acceptance criterion")
    for ec, refs in p["ecs"].items():
        if not refs[0]:
            errors.append(f"{ec} does not name the AC it stresses")
        for r in refs[0]:
            if r not in p["acs"]:
                errors.append(f"{ec} references unknown {r}")
    if mockup is not None:
        if not os.path.isfile(mockup):
            errors.append(f"mockup missing: {mockup}")
    if report is not None:
        if not os.path.isfile(report):
            errors.append(f"mockup inspector report missing: {report} (run inspect.mjs --json)")
        else:
            try:
                rep = json.loads(read(report))
                fails = [f for f in rep.get("findings", []) if f.get("level") == "FAIL"]
                if fails:
                    errors.append(f"mockup inspector has {len(fails)} FAIL finding(s): "
                                  + ", ".join(sorted({f.get('id', '?') for f in fails})))
            except ValueError:
                errors.append("mockup inspector report is not valid JSON")
    return {"ok": not errors, "errors": errors, "frs": len(p["frs"]), "acs": len(p["acs"]),
            "ui_acs": sorted(a for a, e in p["acs"].items() if e[0]["ui"]), "ecs": len(p["ecs"])}


# ---------------------------------------------------------------- mockup brief (SpecClaw prototype-brief)
DIRECTIVE = re.compile(r"^\s*(SCREEN|REVIEW-POINT|PROVISIONAL|STATE):\s*(.+?)\s*$")
REQUIRED_STATES = ("empty", "loading", "error")  # every screen shows them, or waives one with a reason
STATE_NAME = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
KEYBOARD = re.compile(r"\bkeyboard\b|\bTab\b|\bEsc(?:ape)?\b|\bShift\+Tab\b|\bfocus\b", re.I)
VAGUE = re.compile(r"\b(looks?|feels?)\s+(good|right|fine|correct|nice|clean)\b|\blayout is\s+(correct|ok|fine|good)\b|"
                   r"\bmatches the (design|mockup)\b|\buses the\b.*\bcomponent\b|\bis (correct|ok|fine)\s*$", re.I)


def parse_brief(text: str) -> dict:
    """Machine directives (the only part a script reads):
         SCREEN: SCR-n | <title> | #<anchor in index.html> | AC-1,AC-2
         REVIEW-POINT: SCR-n | AC-n | <one statement a person confirms by looking at the screen>
         PROVISIONAL: SCR-n | PQ-001
         STATE: SCR-n | <state> | #<anchor in index.html>          (or: | n/a | <why the screen has none>)
    """
    out = {"screens": {}, "order": [], "review_points": [], "provisional": [], "states": [], "bad": [], "dups": []}
    for n, line in enumerate(strip_comments(text).splitlines(), 1):
        m = DIRECTIVE.match(line.strip("`"))
        if not m:
            continue
        kind, parts = m.group(1), [p.strip() for p in m.group(2).split("|")]
        if kind == "SCREEN" and len(parts) == 4:
            sid = parts[0].upper()
            if sid in out["screens"]:
                out["dups"].append(sid)
            out["screens"][sid] = {"title": parts[1], "anchor": parts[2],
                                   "acs": re.findall(r"(?:AC|EC)-\d+", parts[3])}
            out["order"].append(sid)
        elif kind == "REVIEW-POINT" and len(parts) >= 3:
            out["review_points"].append({"screen": parts[0].upper(), "ref": parts[1].upper(),
                                         "text": "|".join(parts[2:]).strip()})
        elif kind == "PROVISIONAL" and len(parts) == 2:
            out["provisional"].append({"screen": parts[0].upper(), "question": parts[1].upper()})
        elif kind == "STATE" and len(parts) >= 3:
            waived = parts[2].lower() in ("n/a", "na", "none", "-")
            out["states"].append({"screen": parts[0].upper(), "state": parts[1].lower(),
                                  "anchor": None if waived else parts[2],
                                  "waiver": "|".join(parts[3:]).strip() if waived else None})
        else:
            out["bad"].append(f"line {n}: {line.strip()[:80]}")
    return out


def check_brief(path: str, proposal: str, mockup: str | None = None, question_ids=None) -> dict:
    """The mockup brief names every screen, where it is in the mockup, the ACs it shows, and the review
    points a person signs off. An approval binds to these ids; the UI review after the build reuses them."""
    errors = []
    p = parse_proposal(read(proposal)) if os.path.isfile(proposal) else {"acs": {}}
    ui_acs = sorted(a for a, e in p["acs"].items() if e[0]["ui"])
    if not os.path.isfile(path):
        if ui_acs:
            errors.append("mockup brief missing: mockup/brief.md (the proposal has screen ACs: "
                          f"{', '.join(ui_acs)}; the designer writes it with the mockup)")
        return {"ok": not errors, "errors": errors, "screens": {}, "review_points": [], "provisional": [],
                "states": []}
    b = parse_brief(read(path))
    html = read(mockup) if mockup and os.path.isfile(mockup) else ""
    anchors = set(re.findall(r"""\bid\s*=\s*["']([^"']+)["']""", html))
    prop_text = strip_comments(read(proposal)) if os.path.isfile(proposal) else ""
    screens_sec = section(prop_text, "Screens")
    known_refs = set(p["acs"]) | set(re.findall(r"\*\*(EC-\d+)\*\*", prop_text))
    for bad in b["bad"]:
        errors.append(f"brief directive not understood ({bad}); see the grammar in the designer's instructions")
    for d in sorted(set(b["dups"])):
        errors.append(f"{d} is declared twice")
    if ui_acs and not b["screens"]:
        errors.append("brief declares no SCREEN lines")
    for sid, s in b["screens"].items():
        if not re.fullmatch(r"SCR-\d+", sid):
            errors.append(f"screen id {sid} must look like SCR-1")
        if not s["anchor"].startswith("#") or (html and s["anchor"][1:] not in anchors):
            errors.append(f"{sid} anchor {s['anchor']} is not an id=\"…\" in mockup/index.html")
        for a in s["acs"]:
            if a not in known_refs:
                errors.append(f"{sid} names unknown {a}")
        if not re.search(r"\b" + re.escape(sid) + r"\b", screens_sec):
            errors.append(f"{sid} is not in the proposal's Screens section")
        if not any(r["screen"] == sid for r in b["review_points"]):
            errors.append(f"{sid} has no REVIEW-POINT (one statement per thing a person checks on the screen)")
        declared = {st["state"] for st in b["states"] if st["screen"] == sid}
        for need in REQUIRED_STATES:
            if need not in declared:
                errors.append(f"{sid} does not show its {need} state: add STATE: {sid} | {need} | #<anchor>, or "
                              f"STATE: {sid} | {need} | n/a | <why this screen has none>")
    for st in b["states"]:
        if st["screen"] not in b["screens"]:
            errors.append(f"STATE names unknown screen {st['screen']}")
        if not STATE_NAME.match(st["state"]):
            errors.append(f"state name '{st['state']}' must be a short lowercase word (empty, loading, error, "
                          "disabled, long-text, ...)")
        if st["anchor"] is not None and (not st["anchor"].startswith("#") or (html and st["anchor"][1:] not in anchors)):
            errors.append(f"{st['screen']} {st['state']} state anchor {st['anchor']} is not an id=\"…\" in "
                          "mockup/index.html")
        if st["anchor"] is None and len((st["waiver"] or "").split()) < 3:
            errors.append(f"{st['screen']} waives its {st['state']} state without a reason (n/a | <why>)")
    keys = [(st["screen"], st["state"]) for st in b["states"]]
    for dup in sorted({k for k in keys if keys.count(k) > 1}):
        errors.append(f"{dup[0]} declares its {dup[1]} state twice")
    shown = {a for s in b["screens"].values() for a in s["acs"]}
    for a in ui_acs:
        if a not in shown:
            errors.append(f"{a} is marked [UI] but no SCREEN shows it")
    for r in b["review_points"]:
        if r["screen"] not in b["screens"]:
            errors.append(f"review point for unknown screen {r['screen']}")
        if r["ref"] not in known_refs:
            errors.append(f"review point '{r['text'][:40]}' must name the AC or EC it protects, not {r['ref']}")
        if len(r["text"].split()) < 5 or VAGUE.search(r["text"]):
            errors.append(f"review point '{r['text'][:60]}' is not checkable; write what a person sees "
                          "(e.g. 'A submitted request shows as Pending at the top of My requests')")
    for pv in b["provisional"]:
        if pv["screen"] not in b["screens"]:
            errors.append(f"PROVISIONAL names unknown screen {pv['screen']}")
        if question_ids is not None and pv["question"] not in question_ids:
            errors.append(f"PROVISIONAL cites {pv['question']}, which is not in the clarify record "
                          "(raise it first: factory.py clarify raise)")
    return {"ok": not errors, "errors": errors,
            "screens": {k: b["screens"][k] for k in b["order"] if k in b["screens"]},
            "review_points": b["review_points"], "provisional": b["provisional"],
            "states": [st for st in b["states"] if st["anchor"]]}


# ---------------------------------------------------------------- tasks
TASK_LINE =re.compile(r"^\s*-\s*\[(.)\]\s*`?(T\d+)`?\s*[—–-]+\s*(.*)$")
DETAIL = re.compile(r"^\s+-\s*(Files|Depends|Estimate|Kind|AC|Notes|Provides|Uses|Tests):\s*(.*)$", re.IGNORECASE)


def parse_tasks(text: str) -> dict:
    tasks: dict[str, dict] = {}
    order: list[str] = []
    cur = None
    for line in text.splitlines():
        m = TASK_LINE.match(line)
        if m:
            cur = m.group(2)
            if cur in tasks:
                tasks[cur]["dup"] = True
                continue
            tasks[cur] = {"mark": m.group(1), "title": m.group(3).strip(), "files": [], "depends": [],
                          "estimate": None, "kind": None, "acs": set(re.findall(r"AC-\d+", m.group(3))),
                          "provides": [], "uses": [], "tests": [], "notes": ""}
            order.append(cur)
            continue
        d = DETAIL.match(line)
        if d and cur:
            key, val = d.group(1).lower(), d.group(2).strip()
            if key == "files":
                tasks[cur]["files"] = [re.sub(r"\s*\(.*\)$", "", f.strip().strip("`")) for f in re.split(r"[,;]", val) if f.strip()]
            elif key == "depends":
                tasks[cur]["depends"] = re.findall(r"T\d+", val)
            elif key == "estimate":
                tasks[cur]["estimate"] = val.lower().split()[0] if val else None
            elif key == "kind":
                tasks[cur]["kind"] = val.lower().split()[0] if val else None
            elif key == "ac":
                tasks[cur]["acs"] |= set(re.findall(r"AC-\d+", val))
            elif key in ("provides", "uses"):
                tasks[cur][key] += split_contracts(val)
            elif key == "tests":
                tasks[cur]["tests"] = re.findall(r"(?:UT|IT|API|E2E|VIS|PBT)-\d+", val)
            elif key == "notes":
                tasks[cur]["notes"] = val
    return {"tasks": tasks, "order": order}


def split_contracts(val: str) -> list[str]:
    """`Provides: LeaveRequest.Create(employee, days); POST /leave` -> two items. Commas inside a
    parameter list belong to the item, so split on ';' and on commas outside brackets."""
    out, depth, cur = [], 0, ""
    for ch in val:
        if ch in "([{<":
            depth += 1
        elif ch in ")]}>":
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [c.strip().strip("`").strip() for c in out if c.strip().strip("`").strip()]


EXISTING = re.compile(r"^\s*existing\s*:\s*|\s*\(existing\)\s*$", re.IGNORECASE)


def contract_key(item: str) -> str:
    """The comparable part of a contract: `LeaveRequest.Create(employee, days)` -> `LeaveRequest.Create`;
    `POST /leave/{id}/approve` stays as it is; `type LeaveRequest` -> `LeaveRequest`."""
    k = EXISTING.sub("", item).strip()
    k = re.sub(r"\(.*\)\s*(?:->|:).*$|\(.*\)$", "", k).strip()
    k = re.sub(r"^(?:type|interface|class|record|enum|component|function|fn|def|table|event)\s+", "", k, flags=re.I)
    m = re.match(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+(\S+)", k, re.I)
    if m:
        return f"{m.group(1).upper()} {m.group(2)}"
    return re.sub(r"\s+", " ", k)


def contract_tokens(item: str) -> list[str]:
    """What must appear in the file that provides it: the last identifier, or every fixed segment of a
    route (`POST /leave/{id}/approve` -> leave, approve)."""
    k = contract_key(item)
    if " /" in k:
        segs = [x for x in k.split(" ", 1)[1].split("/") if x and not re.match(r"^[{:<\[*]", x)]
        return segs or ["/"]
    parts = re.findall(r"[A-Za-z_$][\w$]*", k)
    return [parts[-1]] if parts else [k]


def is_existing(item: str) -> bool:
    return bool(EXISTING.search(item))


def is_test_file(path: str) -> bool:
    return bool(TEST_GLOBS.search(path.replace("\\", "/")))


SETUP_KINDS = {"config", "setup", "scaffold"}
NO_TEST_KINDS = SETUP_KINDS | {"docs"}  # the only tasks that may be done without a mapped test
# every task says what kind of change it is; code kinds must say what they provide to later tasks
KINDS = SETUP_KINDS | {"docs", "migration", "domain", "api", "ui", "integration", "impl", "fix"}  # fix: task add --fix
CONTRACT_KINDS = {"domain", "api", "ui", "integration", "impl"}
LINE_EXEMPT_KINDS = SETUP_KINDS | {"migration"}  # scaffolds and tool-made migrations are long by nature
# tolerance: percent over that only warns; entry_by_third: 1 checks that the path exists early (0: off);
# setup_files: how many non-test files one config/setup/scaffold/docs task may list (it has no tests to blur)
DEFAULT_LIMITS = {"files": 1, "lines": 60, "lines_tolerance": 10, "entry_by_third": 1, "setup_files": 4}
ROUTE = re.compile(r"^\s*(?:existing\s*:\s*)?(GET|POST|PUT|PATCH|DELETE)\s+/", re.IGNORECASE)
ENTRY_MIN_WAVES = 4  # shorter plans have no "late"


def ancestors(tasks: dict, tid: str) -> set:
    seen, todo = set(), list(tasks.get(tid, {}).get("depends", []))
    while todo:
        d = todo.pop()
        if d in seen or d not in tasks:
            continue
        seen.add(d)
        todo += tasks[d]["depends"]
    return seen


def route_items(task: dict) -> list[str]:
    """The Provides items that are routes (`POST /leave`)."""
    return [x for x in task.get("provides", []) if ROUTE.match(x)]


def _live(tasks: dict) -> dict:
    return {k: v for k, v in tasks.items() if v.get("mark") != "-"}


def reaches_route(tasks: dict, tid: str) -> bool:
    """The task, or a task it depends on, provides a route or uses one that already exists."""
    for t in [tid, *ancestors(tasks, tid)]:
        d = tasks.get(t) or {}
        if route_items(d) or any(is_existing(u) and ROUTE.match(u) for u in d.get("uses", [])):
            return True
    return False


def reaches_ui(tasks: dict, tid: str) -> bool:
    """The task, or a task it depends on, is a ui task."""
    return any((tasks.get(t) or {}).get("kind") == "ui" for t in [tid, *ancestors(tasks, tid)])


def late_entry(tasks: dict, w: list[list[str]]) -> list[str]:
    """Path first: the first route and the first screen exist within the first third of the waves, so API and
    browser tests can pass at the task that builds each behaviour, not at the end."""
    n = len(w)
    if n < ENTRY_MIN_WAVES:
        return []
    limit = -(-n // 3)
    out = []
    for label, hit in (("route", lambda t: bool(route_items(tasks[t])) and tasks[t].get("kind") in CONTRACT_KINDS),
                       ("screen", lambda t: tasks[t].get("kind") == "ui")):
        first = next(((i + 1, t) for i, wave in enumerate(w) for t in wave if hit(t)), None)
        if first and first[0] > limit:
            what = (f"route ({contract_key(route_items(tasks[first[1]])[0])}, {first[1]})" if label == "route"
                    else f"screen ({first[1]}, Kind: ui)")
            fix = ("a small api task that registers the route with a typed placeholder answer" if label == "route"
                   else "a small ui task that mounts the screen shell")
            out.append(f"the first {what} is in wave {first[0]} of {n}; make the path exist by wave {limit}: "
                       f"{fix}, so later tasks fill in one behaviour each and their tests can pass when they are "
                       "built")
    return out


def waves(tasks: dict) -> tuple[list[list[str]], list[str]]:
    """Topological levels; returns (waves, cycle_members)."""
    level: dict[str, int] = {}
    remaining = set(tasks)
    out: list[list[str]] = []
    while remaining:
        ready = sorted((t for t in remaining if all(d in level or d not in tasks for d in tasks[t]["depends"])),
                       key=lambda x: int(x[1:]))
        if not ready:
            return out, sorted(remaining, key=lambda x: int(x[1:]))
        for t in ready:
            level[t] = len(out)
        out.append(ready)
        remaining -= set(ready)
    return out, []


def check_tasks(path: str, proposal: str | None = None, max_files: int = DEFAULT_LIMITS["files"],
                entry_check: bool = False, setup_files: int = DEFAULT_LIMITS["setup_files"]) -> dict:
    errors = []
    setup_files = max(setup_files, max_files)
    alone = []  # one-file setup tasks: several of them may be one task
    if not os.path.isfile(path):
        return {"ok": False, "errors": [f"missing {path}"]}
    pt = parse_tasks(read(path))
    # a task marked [-] was split during the build; the tasks that replaced it carry its work
    tasks = {k: v for k, v in pt["tasks"].items() if v["mark"] != "-"}
    pt["order"] = [k for k in pt["order"] if k in tasks]
    if not tasks:
        return {"ok": False, "errors": ["no tasks found (format: - [ ] `T1` — title (AC-1))"]}
    for tid in pt["order"]:
        t = tasks[tid]
        if t.get("dup"):
            errors.append(f"{tid} is defined twice")
        if not t["files"]:
            errors.append(f"{tid} has no Files: line")
        code_files = [f for f in t["files"] if not is_test_file(f)]
        if (t["kind"] or "") in NO_TEST_KINDS:  # no tests depend on its size, so it may hold a few files
            if len(code_files) > setup_files:
                errors.append(f"{tid} touches {len(code_files)} non-test files (max {setup_files} for a Kind: "
                              f"{t['kind']} task): split it")
            elif len(code_files) == 1:
                alone.append(tid)
        elif len(code_files) > max_files:
            errors.append(f"{tid} touches {len(code_files)} non-test files (max {max_files}): split it into "
                          f"one task per file, joined by Provides/Uses")
        if t["estimate"] is not None and t["estimate"] != "small":
            errors.append(f"{tid} must be Estimate: small (an atomic task), got {t['estimate']}")
        if not t["kind"]:
            errors.append(f"{tid} has no Kind: line ({'/'.join(sorted(KINDS))})")
        elif t["kind"] not in KINDS:
            errors.append(f"{tid} has Kind: {t['kind']}; use one of {'/'.join(sorted(KINDS))}")
        elif t["kind"] in CONTRACT_KINDS and not t["provides"]:
            errors.append(f"{tid} is Kind: {t['kind']} but has no Provides: line (the function, route, type or "
                          "component it leaves for later tasks, e.g. Provides: LeaveRequest.Create(employee, days))")
        if not t["acs"] and (t["kind"] or "") not in SETUP_KINDS:
            errors.append(f"{tid} names no AC (only Kind: config/setup tasks may)")
        for d in t["depends"]:
            if d not in tasks:
                errors.append(f"{tid} depends on unknown {d}")
            if d == tid:
                errors.append(f"{tid} depends on itself")
    providers: dict[str, str] = {}
    for tid in pt["order"]:
        for item in tasks[tid]["provides"]:
            k = contract_key(item)
            if k in providers and providers[k] != tid:
                errors.append(f"{k} is provided by both {providers[k]} and {tid}: one owner per contract")
            providers.setdefault(k, tid)
    for tid in pt["order"]:
        before = ancestors(tasks, tid)
        for item in tasks[tid]["uses"]:
            if is_existing(item):
                continue
            k = contract_key(item)
            owner = providers.get(k)
            if not owner:
                errors.append(f"{tid} uses {k}, which no task provides (mark code that already exists as "
                              f"'existing: {k}')")
            elif owner == tid:
                errors.append(f"{tid} uses {k}, which it provides itself")
            elif owner not in before:
                errors.append(f"{tid} uses {k} from {owner} but does not depend on it: add Depends: {owner}")
    w, cycle = waves(tasks)
    if cycle:
        errors.append(f"dependency cycle among {', '.join(cycle)}")
    for i, wave in enumerate(w):
        seen: dict[str, str] = {}
        for tid in wave:
            for f in tasks[tid]["files"]:
                if f in seen:
                    errors.append(f"{tid} and {seen[f]} are in wave {i + 1} and both touch {f}: add a Depends")
                seen[f] = tid
    uncovered = []
    if proposal:
        acs = set(parse_proposal(read(proposal))["acs"])
        task_acs = set().union(*(t["acs"] for t in tasks.values()))
        uncovered = sorted(acs - task_acs, key=lambda x: int(x[3:]))
        for a in uncovered:
            errors.append(f"{a} is not covered by any task")
        for a in sorted(task_acs - acs):
            errors.append(f"a task names {a}, which is not in the proposal")
    late = late_entry(tasks, w) if entry_check and not cycle else []
    warnings = []
    if len(alone) >= 3 and setup_files > 1:
        warnings.append(f"{', '.join(alone)} are one-file setup tasks; each is a full task cycle for a line or two. "
                        f"Combine those that belong together (a setup task may list up to {setup_files} files)")
    # late entry is its own list: a person may accept it (set tasks_ready --ack-late-entry), never the errors
    return {"ok": not errors and not late, "errors": errors, "late_entry": late, "warnings": warnings,
            "tasks": len(tasks), "waves": w}


# ---------------------------------------------------------------- task critique (plan critic)
FINDING = re.compile(r"^\s*(?:[-*]|\|)\s*\**\s*(P[0-2])\b(.*)$", re.IGNORECASE | re.MULTILINE)
RESOLVED = re.compile(r"\b(?:resolved|fixed|withdrawn|addressed)\b", re.IGNORECASE)


def open_findings(text: str, levels=("P0",)) -> list[str]:
    """Findings at `levels` that are not marked resolved: `- **P0** T3 touches ...`."""
    out = []
    for m in FINDING.finditer(strip_comments(text)):
        if m.group(1).upper() in levels and not RESOLVED.search(m.group(2)):
            out.append(f"{m.group(1).upper()} {m.group(2).strip().lstrip('*').strip()[:120]}")
    return out


def check_critique(path: str, tasks: str, check_age: bool = False) -> dict:
    """The plan critic read every task and left no P0 open; with check_age (the gate), it is newer than tasks.md."""
    if not os.path.isfile(path):
        return {"ok": False, "errors": [f"missing {os.path.basename(path)}: the task-critic reviews tasks.md "
                                        "before tasks are ready"]}
    errors = []
    text = read(path)
    ids = parse_tasks(read(tasks))["tasks"] if os.path.isfile(tasks) else {}
    named = set(re.findall(r"\bT\d+\b", text))
    missing = sorted(set(ids) - named, key=lambda x: int(x[1:]))
    if missing:
        errors.append("the critique does not cover " + ", ".join(missing) + " (name every task it checked)")
    if not re.search(r"(?im)^\s*\**verdict:?\**\s*:?", text):
        errors.append("the critique has no Verdict: line")
    p0 = open_findings(text)
    for f in p0:
        errors.append(f"open finding {f}")
    if check_age and os.path.isfile(tasks) and os.path.getmtime(tasks) > os.path.getmtime(path) + 1:
        errors.append("tasks.md changed after task-critique.md was written: run the task-critic again")
    return {"ok": not errors, "errors": errors, "p0": len(p0),
            "p1": len(open_findings(text, ("P1",)))}


# ---------------------------------------------------------------- testplan
LEVELS = {"unit", "integration", "api", "e2e", "visual", "property"}
AUTH_401 = re.compile(r"\b401\b|not signed in|unauthenticated|without (?:a )?(?:sign-?in|token|session)|anonymous", re.I)
AUTH_403 = re.compile(r"\b403\b|forbidden|not allowed|without (?:the )?(?:permission|role)|wrong role|another role", re.I)
TENANT = re.compile(r"\b(?:other|another|second|different) (?:tenant|firm|organi[sz]ation|client)\b|cross-tenant|tenant isolation", re.I)
PHASES = {"red", "with-task"}


def task_order(tid: str):
    m = re.match(r"^T(\d+)$", tid)
    return (int(m.group(1)), tid) if m else (10 ** 9, tid)


def parse_testplan(text: str) -> list[dict]:
    rows = []
    for line in strip_comments(text).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not re.match(r"^(UT|IT|API|E2E|VIS|PBT)-\d+$", cells[0]):
            continue
        rows.append({"id": cells[0], "level": cells[1].lower(), "phase": cells[2].lower(),
                     "acs": re.findall(r"AC-\d+", cells[3]), "ecs": re.findall(r"EC-\d+", cells[3]),
                     "task": cells[4], "gwt": cells[5], "file": cells[6].strip("`")})
    return rows


def checks_key(item: str) -> str:
    return contract_key(item)


def check_testplan(path: str, proposal: str, tasks: str | None = None, brief: str | None = None,
                   map_check: bool = True) -> dict:
    errors = []
    if not os.path.isfile(path):
        return {"ok": False, "errors": [f"missing {path}"]}
    rows = parse_testplan(read(path))
    if not rows:
        return {"ok": False, "errors": ["no test rows (| UT-1 | unit | red | AC-1 | T1 | Given... | file |)"]}
    p = parse_proposal(read(proposal))
    task_ids = set(parse_tasks(read(tasks))["tasks"]) if tasks and os.path.isfile(tasks) else None
    ids = [r["id"] for r in rows]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"test id {dup} is used twice")
    for r in rows:
        if r["level"] not in LEVELS:
            errors.append(f"{r['id']} has unknown level {r['level']}")
        if r["phase"] not in PHASES:
            errors.append(f"{r['id']} has phase {r['phase']}; use red or with-task")
        if not r["acs"] and not r["ecs"]:
            errors.append(f"{r['id']} names no AC or EC")
        for a in r["acs"]:
            if a not in p["acs"]:
                errors.append(f"{r['id']} references unknown {a}")
        if not re.search(r"\bgiven\b.+\bwhen\b.+\bthen\b", r["gwt"], re.I):
            errors.append(f"{r['id']} is not written as Given / when / then")
        if not r["file"] or r["file"] in ("-", "..."):
            errors.append(f"{r['id']} names no file")
        if task_ids is not None and r["task"] not in task_ids and r["task"] not in ("-", ""):
            errors.append(f"{r['id']} names unknown task {r['task']}")
    for ac, e in p["acs"].items():
        red = [r for r in rows if ac in r["acs"] and r["phase"] == "red"]
        if not red:
            errors.append(f"{ac} has no red-phase test")
        if e[0]["ui"] and not any(r["level"] in ("e2e", "visual") for r in rows if ac in r["acs"]):
            errors.append(f"{ac} is a [UI] criterion but has no e2e or visual test")
        if e[0]["rule"] and not any(r["level"] == "property" for r in rows if ac in r["acs"]):
            errors.append(f"{ac} is a [RULE] criterion (a calculation, validation or parser) but has no property "
                          "test (PBT-n, level property: fast-check, Hypothesis or FsCheck)")
    for ec in p["ecs"]:
        if not any(ec in r["ecs"] for r in rows):
            errors.append(f"{ec} has no test (put {ec} in the AC column of a row)")
    if tasks and os.path.isfile(tasks):  # every endpoint is tested signed out, with the wrong role, other tenant
        tenanted = bool(re.search(r"\btenant", read(proposal), re.I))
        for tid, t in parse_tasks(read(tasks))["tasks"].items():
            routes = [x for x in route_items(t) if not re.search(r"\(public\)", x, re.I)]
            if t["kind"] != "api" or not routes or t["mark"] == "-":
                continue
            mine = [r for r in rows if r["task"] == tid]
            for label, rx in (("401 (not signed in)", AUTH_401), ("403 (wrong role)", AUTH_403)) + \
                    ((("other-tenant isolation", TENANT),) if tenanted else ()):
                if not any(rx.search(r["gwt"]) for r in mine):
                    errors.append(f"{tid} provides {', '.join(checks_key(x) for x in routes)} but no test of {tid} "
                                  f"checks {label}; mark a deliberately open endpoint '(public)' in Provides")
    if tasks and os.path.isfile(tasks):  # every task proves itself with at least one test
        for tid, t in parse_tasks(read(tasks))["tasks"].items():
            if (t["kind"] or "") in NO_TEST_KINDS or t["mark"] == "-":
                continue
            if not any(r["task"] == tid for r in rows):
                errors.append(f"{tid} has no test in the plan (only Kind: {'/'.join(sorted(NO_TEST_KINDS))} "
                              "tasks may have none)")
    if brief and os.path.isfile(brief):  # every screen state is tested, and every screen by keyboard
        b = parse_brief(read(brief))
        ui_rows = [r for r in rows if r["level"] in ("e2e", "visual")]
        for st in b["states"]:
            if st["anchor"] is None or st["screen"] not in b["screens"]:
                continue
            tag = f"{st['screen']}/{st['state']}"
            if not any(re.search(r"\b" + re.escape(tag) + r"\b", r["gwt"], re.I) for r in ui_rows):
                errors.append(f"{tag} has no e2e or visual test (name '{tag}' in the Given / when / then)")
        for sid in b["screens"]:
            if not any(r["level"] == "e2e" and re.search(r"\b" + re.escape(sid) + r"\b", r["gwt"], re.I)
                       and KEYBOARD.search(r["gwt"]) for r in rows):
                errors.append(f"{sid} has no keyboard test: an e2e row naming {sid} that walks it by keyboard "
                              "(Tab order, visible focus, Enter/Space, Escape closes overlays)")
    warnings = []
    if map_check and tasks and os.path.isfile(tasks):  # a test is mapped to a task where it can pass
        live = _live(parse_tasks(read(tasks))["tasks"])
        order = sorted(live, key=task_order)
        has_route = any(route_items(t) for t in live.values())
        has_ui = any(t["kind"] == "ui" for t in live.values())

        def would_do(tid, ok):
            after = [t for t in order if ok(live, t) and tid in ancestors(live, t)]
            pick = after or [t for t in order if ok(live, t)]
            return pick[0] if pick else None

        for r in rows:
            tid = r["task"]
            if tid not in live:
                continue
            if r["level"] == "api" and has_route and not reaches_route(live, tid):
                errors.append(f"{r['id']} is an api test mapped to {tid}, which provides no route and depends on "
                              f"none, so it cannot pass when {tid} is done: map it to a task that can reach the "
                              f"route (e.g. {would_do(tid, reaches_route)})")
            elif r["level"] in ("e2e", "visual") and has_ui and not reaches_ui(live, tid):
                errors.append(f"{r['id']} is a browser test mapped to {tid}, which is not a ui task and depends on "
                              f"none, so it cannot pass when {tid} is done: map it to a task that can reach the "
                              f"screen (e.g. {would_do(tid, reaches_ui)})")
        late_rows = [r for r in rows if r["level"] in ("api", "e2e", "visual") and r["task"] in live]
        held: dict[str, int] = {}
        for r in late_rows:
            held[r["task"]] = held.get(r["task"], 0) + 1
        for tid, n in sorted(held.items(), key=lambda x: task_order(x[0])):
            if n >= 10 and n * 2 > len(late_rows):
                warnings.append(f"{tid} holds {n} of the {len(late_rows)} api and browser tests: everything is "
                                "joined in one task, so a defect in any of them shows only there. Split the "
                                "behaviours across tasks behind an early path")
    shared = {}  # a with-task file freezes when its first task is done: a second task could never add to it
    for r in rows:
        if r["phase"] == "with-task" and r["file"] and r["task"] not in ("-", ""):
            shared.setdefault(r["file"], set()).add(r["task"])
    for path_, owners in sorted(shared.items()):
        if len(owners) > 1:
            errors.append(f"{path_} holds with-task tests of {', '.join(sorted(owners, key=task_order))}: the file is "
                          "frozen when the first of them is done, so give each task its own with-task test file")
    red_files = sorted({r["file"] for r in rows if r["phase"] == "red"})
    for r in rows:
        if r["level"] == "property" and not r["id"].startswith("PBT-"):
            errors.append(f"{r['id']} is a property test: give it a PBT-n id")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "tests": len(rows),
            "red": [r["id"] for r in rows if r["phase"] == "red"], "red_files": red_files,
            "levels": sorted({r["level"] for r in rows})}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="checks.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("research"); s.add_argument("path")
    s = sub.add_parser("proposal"); s.add_argument("path"); s.add_argument("--mockup"); s.add_argument("--mockup-report")
    s = sub.add_parser("brief"); s.add_argument("path"); s.add_argument("--proposal", required=True); s.add_argument("--mockup")
    s = sub.add_parser("tasks"); s.add_argument("path"); s.add_argument("--proposal"); s.add_argument("--max-files", type=int, default=DEFAULT_LIMITS["files"])
    s.add_argument("--setup-files", type=int, default=DEFAULT_LIMITS["setup_files"])
    s.add_argument("--no-entry-check", action="store_true", help="skip the path-first check (first route and "
                   "screen within the first third of the waves)")
    s = sub.add_parser("critique"); s.add_argument("path"); s.add_argument("--tasks", required=True)
    s = sub.add_parser("testplan"); s.add_argument("path"); s.add_argument("--proposal", required=True); s.add_argument("--tasks")
    s.add_argument("--brief", help="mockup/brief.md: every STATE and screen needs its test")
    a = ap.parse_args(argv)
    if a.cmd == "research":
        r = check_research(a.path)
    elif a.cmd == "proposal":
        r = check_proposal(a.path, a.mockup, a.mockup_report)
    elif a.cmd == "brief":
        r = check_brief(a.path, a.proposal, a.mockup)
    elif a.cmd == "tasks":
        r = check_tasks(a.path, a.proposal, a.max_files, not a.no_entry_check, a.setup_files)
    elif a.cmd == "critique":
        r = check_critique(a.path, a.tasks)
    else:
        r = check_testplan(a.path, a.proposal, a.tasks, a.brief)
    print(json.dumps(r, indent=2, default=list))
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
