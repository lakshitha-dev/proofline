"""Clarify: one numbered decision record per run, ported from SpecClaw's bf-clarify.

Three question families share one record (.factory/runs/<run>/clarify.json) and one answer path:

  SQ-NNN  the standard bank (skills/factory/references/clarify-bank.md). Ids are fixed by the bank, not
          per project. Type, Blocking, Scope, Options and Proposed default come from the bank file
          verbatim; the analyst only judges applicability and writes the Finding / Why it matters.
          Once a bank question is in the record (or marked not applicable) it is never re-judged.
          A project-scope question a named person decided is reused by every later run.
  CQ-NNN  questions the intake-analyst extracted from this requirement. Allocated here, in draft
          order, de-duplicated by title. Permanent: a re-draft never renumbers.
  PQ-NNN  questions an agent raised instead of guessing (researcher, architect, designer: triggers
          T1-T7 in clarify-triggers.md). Every open PQ blocks mockup approval: a behaviour question
          nobody decided means nobody agreed to it, whoever signed the screens off.

A model judges; this script decides. It owns every status, the ids, the counts and the three rendered
documents (clarifications.md, decisions.md, options-pack.md). Answers come only from `factory.py
clarify answer ... --by <person>`, a human gate. No agent writes an answer, and nothing records a
decision as made by "the client", a company or an agent.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(HERE)
BANK_PATH = os.path.join(PLUGIN_ROOT, "skills", "factory", "references", "clarify-bank.md")

TYPES = ["DECISION", "DATA", "SCOPE", "DEFECT", "GAP", "CONFLICT"]
TRIGGERS = {
    "T1": "a control, field or format the ACs and the intake do not define",
    "T2": "two sources contradict each other (intake, research, existing code, docs)",
    "T3": "a rule with more than one plausible reading and nothing that settles it",
    "T4": "the request asks for something that looks like a defect or a contradiction",
    "T5": "a capability nothing in the stack or the research provides",
    "T6": "an order, default value or message users will see that nobody specified",
    "T7": "the mockup or design changes or adds behaviour the ACs do not state",
}
FAMILY = {"SQ": "standard", "CQ": "extracted", "PQ": "raised"}
FAMILY_LABEL = {"standard": "Standard bank", "extracted": "Extracted from the requirement",
                "raised": "Raised by an agent instead of guessing"}
NO_DEFAULT = re.compile(r"^\s*unknown\b", re.IGNORECASE)
ID_RE = re.compile(r"^(SQ|CQ|PQ)-\d{3}$")


class ClarifyError(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


def today() -> str:
    return _dt.date.today().isoformat()


# ---------------------------------------------------------------- bank
def parse_bank(path: str = BANK_PATH) -> dict:
    """{'version': int, 'questions': {SQ-NNN: {...}}}. Tombstones ('withdrawn') are skipped."""
    with open(path, "r", encoding="utf-8") as f:
        text = re.sub(r"<!--.*?-->", "", f.read(), flags=re.DOTALL)
    m = re.search(r"\*\*Bank version:\*\*\s*(\d+)", text)
    bank = {"version": int(m.group(1)) if m else 0, "questions": {}}
    for block in re.split(r"(?m)^## ", text)[1:]:
        head, _, body = block.partition("\n")
        hm = re.match(r"(SQ-\d{3})\s*[—–-]+\s*(.+)", head.strip())
        if not hm or "withdrawn" in hm.group(2).lower():
            continue
        q = {"title": hm.group(2).strip(), "options": []}
        in_opts = False
        for line in body.splitlines():
            fm = re.match(r"^-\s*\*\*(Type|Blocking|Scope|Question|Options|Proposed default|Applicability):\*\*\s*(.*)$",
                          line.strip())
            if fm:
                key, val = fm.group(1).lower().replace(" ", "_"), fm.group(2).strip()
                in_opts = key == "options"
                if key == "blocking":
                    q["blocking"] = val.lower().startswith("yes")
                elif key == "proposed_default":
                    q["default"] = val
                elif key != "options":
                    q[key] = val
                continue
            om = re.match(r"^\s+\d+\.\s+(.*)$", line)
            if in_opts and om:
                q["options"].append(om.group(1).strip())
        bank["questions"][hm.group(1)] = q
    return bank


# ---------------------------------------------------------------- storage
def store_path(cwd: str, run: dict) -> str:
    return os.path.join(cwd, ".factory", "runs", run["id"], "clarify.json")


def decisions_path(cwd: str) -> str:
    return os.path.join(cwd, ".factory", "decisions.json")


def doc_dir(cwd: str, run: dict) -> str:
    """Rendered documents live with the spec (full pipeline) or in the run folder (simple)."""
    if run.get("change_dir"):
        return os.path.join(cwd, run["change_dir"])
    return os.path.join(cwd, ".factory", "runs", run["id"])


def _read_json(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path: str, text: str) -> None:
    import statelock
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    statelock.replace_with_retry(tmp, path)


def load(cwd: str, run: dict) -> dict:
    rec = _read_json(store_path(cwd, run), None)
    return rec if isinstance(rec, dict) else {"bank_version": None, "questions": {}}


def basis(rec: dict) -> dict:
    """What an approval rests on: each question's status and answer, hashed. A later answer change or a newly
    raised question makes the approval stale (factory.py compares this with approval["basis"])."""
    import hashlib
    return {q: hashlib.sha256(json.dumps([v.get("status"), v.get("answer")]).encode()).hexdigest()[:16]
            for q, v in rec["questions"].items()}


def exists(cwd: str, run: dict) -> bool:
    return bool(load(cwd, run)["questions"])


def save(cwd: str, run: dict, rec: dict) -> None:
    _write(store_path(cwd, run), json.dumps(rec, indent=2) + "\n")
    render(cwd, run, rec)


# ---------------------------------------------------------------- helpers
def _norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def _next_id(rec: dict, prefix: str) -> str:
    nums = [int(k[3:]) for k in rec["questions"] if k.startswith(prefix + "-")]
    return f"{prefix}-{(max(nums) if nums else 0) + 1:03d}"


def default_text(q: dict) -> str:
    """'3.' or '1, because ...' -> the option's own words first, so a reader never has to count."""
    d = (q.get("default") or "").strip()
    m = re.match(r"(\d+)(?!\d)", d)
    opts = q.get("options") or []
    if m and 1 <= int(m.group(1)) <= len(opts):
        rest = d[m.end():].strip(" .,;:-")
        return opts[int(m.group(1)) - 1].rstrip(".") + (f" ({rest})" if rest else "")
    return d


def _sort_key(q: dict):
    t = q.get("type", "DATA")
    return (0 if q.get("blocking") else 1, TYPES.index(t) if t in TYPES else 99, q["id"])


def _text(v, field, errors, where, minlen=1):
    if not isinstance(v, str) or len(v.strip()) < minlen:
        errors.append(f"{where}: {field} is missing" + (f" (at least {minlen} characters)" if minlen > 1 else ""))
        return ""
    return v.strip()


def _validate_question(item: dict, where: str, errors: list, raised=False) -> dict:
    q = {"title": _text(item.get("title"), "title", errors, where, 8)}
    t = str(item.get("type", "DECISION" if raised else "")).upper()
    if t not in TYPES:
        errors.append(f"{where}: type must be one of {', '.join(TYPES)}")
    q["type"] = t
    b = item.get("blocking", True if raised else None)
    if not isinstance(b, bool):
        errors.append(f"{where}: blocking must be true or false")
    q["blocking"] = bool(b)
    opts = item.get("options") or []
    if isinstance(opts, str):
        opts = [o.strip() for o in opts.split("|") if o.strip()]
    if not isinstance(opts, list) or (len(opts) < 2 and t != "DATA"):
        errors.append(f"{where}: give at least 2 options (a DATA question may have none)")
        opts = []
    q["options"] = [str(o).strip() for o in opts if str(o).strip()]
    q["default"] = _text(item.get("default"), "default (a proposed default with a one-line reason; "
                                              "'unknown — needs a human answer' is allowed)", errors, where)
    q["finding"] = _text(item.get("finding") or item.get("evidence"), "finding (what was found and why it is "
                                                                       "uncertain)", errors, where, 8)
    q["why"] = (item.get("why") or "").strip()
    q["source"] = (item.get("source") or "").strip()
    return q


# ---------------------------------------------------------------- draft (analyst output -> record)
def draft(cwd: str, run: dict, data: dict, bank: dict | None = None) -> dict:
    """Merge the intake-analyst's clarify block into the record. All or nothing: any error refuses the
    whole draft. Returns a summary."""
    bank = bank or parse_bank()
    rec = load(cwd, run)
    rec["bank_version"] = bank["version"]
    qs = rec["questions"]
    errors, added, carried, na = [], [], [], []
    if not isinstance(data, dict):
        raise ClarifyError(["the draft must be a JSON object with 'bank' and 'questions'"])
    project = _read_json(decisions_path(cwd), {})
    for sid, bq in bank["questions"].items():  # project decisions carry over without asking again
        if sid not in qs and bq.get("scope") == "project" and sid in project:
            d = project[sid]
            qs[sid] = {**_bank_fields(sid, bq), "status": "decided", "answer": d["answer"], "decided_by": d["by"],
                       "date": d["date"], "carried_from": d.get("run"), "finding": d.get("finding", ""),
                       "source": f"decided in run {d.get('run')} by {d['by']} on {d['date']}"}
            carried.append(sid)
    for i, v in enumerate(data.get("bank") or []):
        where = f"bank[{i}]"
        sid = str((v or {}).get("id", "")).upper()
        if sid not in bank["questions"]:
            errors.append(f"{where}: {sid or '(no id)'} is not in the standard bank")
            continue
        if sid in qs:
            continue  # never re-judged once rendered or marked not applicable
        applies = v.get("applies")
        if not isinstance(applies, bool):
            errors.append(f"{where} {sid}: applies must be true or false")
            continue
        if applies:
            finding = _text(v.get("finding"), "finding (this requirement's facts)", errors, f"{where} {sid}", 8)
            qs[sid] = {**_bank_fields(sid, bank["questions"][sid]), "status": "open", "finding": finding,
                       "why": (v.get("why") or "").strip(), "source": f"Standard bank v{bank['version']}"}
            added.append(sid)
        else:
            reason = _text(v.get("reason"), "reason it does not apply", errors, f"{where} {sid}", 8)
            qs[sid] = {**_bank_fields(sid, bank["questions"][sid]), "status": "not-applicable", "na_reason": reason,
                       "source": f"Standard bank v{bank['version']}"}
            na.append(sid)
    seen = {_norm(q["title"]): k for k, q in qs.items() if k.startswith("CQ-")}
    for i, item in enumerate(data.get("questions") or []):
        where = f"questions[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be an object")
            continue
        q = _validate_question(item, where, errors)
        key = _norm(q["title"])
        if key in seen:
            continue  # same question as before: keeps its id
        cid = _next_id(rec, "CQ")
        qs[cid] = {"id": cid, "family": "extracted", "scope": "run", "status": "open", "question": q["title"], **q}
        seen[key] = cid
        added.append(cid)
    missing = [s for s in bank["questions"] if s not in qs]
    if missing:
        errors.append("judge every standard question (applies true with a finding, or false with a reason): "
                      + ", ".join(missing))
    if errors:
        raise ClarifyError(errors)
    save(cwd, run, rec)
    return {"added": added, "carried": carried, "not_applicable": na, **summary(rec)}


def _bank_fields(sid: str, bq: dict) -> dict:
    return {"id": sid, "family": "standard", "title": bq["title"], "type": bq.get("type", "DECISION").upper(),
            "blocking": bool(bq.get("blocking")), "scope": bq.get("scope", "run"), "question": bq.get("question", ""),
            "options": list(bq.get("options", [])), "default": bq.get("default", ""),
            "applicability": bq.get("applicability", "")}


# ---------------------------------------------------------------- raise (ask, don't guess)
def raise_questions(cwd: str, run: dict, items: list[dict]) -> list[str]:
    rec = load(cwd, run)
    errors, new = [], []
    for i, item in enumerate(items):
        where = f"question {i + 1}"
        q = _validate_question(item, where, errors, raised=True)
        trig = str(item.get("trigger", "")).upper()
        if trig not in TRIGGERS:
            errors.append(f"{where}: trigger must be one of {', '.join(TRIGGERS)} (see clarify-triggers.md)")
        src = _text(item.get("source") or item.get("raised_by"), "source (the agent that raised it)", errors, where)
        blocks = item.get("blocks") or []
        if isinstance(blocks, str):
            blocks = [b.strip() for b in re.split(r"[,\s]+", blocks) if b.strip()]
        if not blocks:
            errors.append(f"{where}: blocks must name every id it holds up (AC-n, FR-n, SCR-n)")
        new.append({**q, "trigger": trig, "raised_by": src, "blocks": blocks,
                    "candidates": (item.get("candidates") or "").strip() if isinstance(item.get("candidates"), str)
                    else "; ".join(map(str, item.get("candidates") or []))})
    if errors:
        raise ClarifyError(errors)
    ids = []
    existing = {_norm(q["title"]): k for k, q in rec["questions"].items() if k.startswith("PQ-")}
    for q in new:
        if _norm(q["title"]) in existing:
            ids.append(existing[_norm(q["title"])])
            continue
        pid = _next_id(rec, "PQ")
        rec["questions"][pid] = {"id": pid, "family": "raised", "scope": "run", "status": "open",
                                 "question": q["title"], **q}
        existing[_norm(q["title"])] = pid
        ids.append(pid)
    save(cwd, run, rec)
    return ids


# ---------------------------------------------------------------- answers (human gate in factory.py)
def parse_pairs(pairs: list[str]) -> list[tuple[str, str]]:
    out = []
    for p in pairs:
        qid, sep, val = p.partition("=")
        qid = qid.strip().upper()
        if not sep or not ID_RE.match(qid) or not val.strip():
            raise ClarifyError([f"'{p}': write each answer as ID=answer, e.g. SQ-001=\"Two roles: employee, "
                                "manager\" or CQ-002=default"])
        out.append((qid, val.strip()))
    return out


def answer(cwd: str, run: dict, pairs: list[tuple[str, str]], by: str, change: bool = False) -> list[str]:
    rec = load(cwd, run)
    qs, errors = rec["questions"], []
    for qid, val in pairs:
        q = qs.get(qid)
        if not q:
            errors.append(f"{qid} is not in this run's record")
        elif q["status"] == "not-applicable":
            errors.append(f"{qid} was judged not applicable ({q.get('na_reason')})")
        elif q["status"] == "withdrawn":
            errors.append(f"{qid} was withdrawn")
        elif q["status"] == "decided" and not change:
            errors.append(f"{qid} is already decided by {q.get('decided_by')} on {q.get('date')}; pass --change to "
                          "record a new decision")
        elif val.lower() == "default" and NO_DEFAULT.match(q.get("default", "")):
            errors.append(f"{qid} has no proposed default ({q.get('default')}); give the actual answer")
    if errors:
        raise ClarifyError(errors)
    project = _read_json(decisions_path(cwd), {})
    for qid, val in pairs:
        q = qs[qid]
        text = f"Proposed default accepted: {default_text(q)}" if val.lower() == "default" else val
        if q["status"] == "decided":
            q.setdefault("history", []).append({k: q.get(k) for k in ("answer", "decided_by", "date")})
        q.update({"status": "decided", "answer": text, "decided_by": by, "date": today(), "carried_from": None})
        if q.get("scope") == "project" and q["family"] == "standard":
            project[qid] = {"answer": text, "by": by, "date": q["date"], "run": run["id"], "title": q["title"],
                            "finding": q.get("finding", "")}
    _write(decisions_path(cwd), json.dumps(project, indent=2) + "\n")
    save(cwd, run, rec)
    return [p[0] for p in pairs]


def withdraw(cwd: str, run: dict, ids: list[str], reason: str, by: str) -> list[str]:
    rec = load(cwd, run)
    errors = [f"{i} is not open" for i in ids if rec["questions"].get(i, {}).get("status") != "open"]
    if not reason or len(reason.strip()) < 8:
        errors.append("withdrawing needs --reason (a short sentence)")
    if errors:
        raise ClarifyError(errors)
    for i in ids:
        rec["questions"][i].update({"status": "withdrawn", "na_reason": reason.strip(), "decided_by": by,
                                    "date": today()})
    save(cwd, run, rec)
    return ids


# ---------------------------------------------------------------- status and gates
def _live(rec: dict) -> list[dict]:
    return [q for q in rec["questions"].values() if q["status"] in ("open", "decided")]


def summary(rec: dict) -> dict:
    qs = list(rec["questions"].values())
    open_q = [q for q in qs if q["status"] == "open"]
    return {
        "total": len(qs),
        "by_family": {f: sum(1 for q in qs if q["family"] == f) for f in FAMILY.values()},
        "open": len(open_q),
        "open_blocking": sorted(q["id"] for q in open_q if q["blocking"] or q["family"] == "raised"),
        "provisional": sorted(q["id"] for q in open_q if not (q["blocking"] or q["family"] == "raised")),
        "decided": sum(1 for q in qs if q["status"] == "decided"),
        "not_applicable": sum(1 for q in qs if q["status"] in ("not-applicable", "withdrawn")),
    }


def _names(rec, ids):
    return ", ".join(f"{i} ({rec['questions'][i]['title']})" for i in ids)


def clarified_errors(rec: dict, bank: dict | None = None) -> list[str]:
    if not rec["questions"]:
        return ["no clarify record yet: save the intake-analyst's clarify block and run clarify draft --from <file>"]
    bank = bank or parse_bank()
    errs = []
    missing = [s for s in bank["questions"] if s not in rec["questions"]]
    if missing:
        errs.append("standard questions not judged yet: " + ", ".join(missing))
    s = summary(rec)
    if s["open_blocking"]:
        errs.append("blocking questions are still open: " + _names(rec, s["open_blocking"]) +
                    ". Ask the human, then clarify answer ID=... --by <their name>")
    return errs


def approval_errors(rec: dict) -> list[str]:
    """Mockup approval: an open blocking or agent-raised question outranks a human approval."""
    s = summary(rec)
    if not s["open_blocking"]:
        return []
    return ["the mockup cannot be approved while these questions are open (an undecided behaviour question "
            "means nobody agreed to it yet): " + _names(rec, s["open_blocking"]) +
            ". Ask the human, then clarify answer ... --by <their name>, then show the mockup again"]


def proposal_errors(rec: dict, proposal_text: str) -> list[str]:
    """Every live question is carried into the proposal: decisions recorded, open ones labelled."""
    errs = []
    for q in sorted(_live(rec), key=lambda q: q["id"]):
        if not re.search(r"\b" + re.escape(q["id"]) + r"\b", proposal_text):
            what = "record decision" if q["status"] == "decided" else "list open question"
            errs.append(f"proposal does not {what} {q['id']} ({q['title']}) under 'Decisions and answers' / "
                        "'Open questions'")
    return errs


# ---------------------------------------------------------------- rendering (bash-owned in SpecClaw; here)
GEN = "_Generated by factory.py from the run's clarify record. Never edit by hand: the next command rewrites it._"


def _q_block(q: dict) -> list[str]:
    status = {"open": "OPEN", "decided": "DECIDED", "not-applicable": "NOT APPLICABLE",
              "withdrawn": "WITHDRAWN"}[q["status"]]
    blocking = "yes" if q["blocking"] or q["family"] == "raised" else "no"
    out = [f"### {q['id']} — {q['title']}", "",
           f"- **Status:** {status}",
           f"- **Type:** {q['type']} · **Blocking:** {blocking} · **Scope:** {q.get('scope', 'run')}"]
    if q["family"] == "raised":
        out.append(f"- **Raised by:** {q.get('raised_by')} · **Trigger:** {q.get('trigger')} — "
                   f"{TRIGGERS.get(q.get('trigger'), '')}")
        out.append(f"- **Blocks:** {', '.join(q.get('blocks', []))}")
    if q.get("question") and q["question"] != q["title"]:
        out.append(f"- **Question:** {q['question']}")
    if q.get("source"):
        out.append(f"- **Source:** {q['source']}")
    if q.get("finding"):
        out.append(f"- **Finding:** {q['finding']}")
    if q.get("why"):
        out.append(f"- **Why it matters:** {q['why']}")
    if q.get("candidates"):
        out.append(f"- **Candidates considered:** {q['candidates']}")
    if q.get("options"):
        out.append("- **Options:**")
        out += [f"  {n}. {o}" for n, o in enumerate(q["options"], 1)]
    out.append(f"- **Proposed default:** {q.get('default', '')}")
    if q["status"] in ("decided",):
        out.append(f"- **Answer:** {q['answer']}")
        out.append(f"- **Decided by:** {q['decided_by']} · **Date:** {q['date']}")
    elif q["status"] in ("not-applicable", "withdrawn"):
        out.append(f"- **Reason:** {q.get('na_reason', '')}")
    else:
        out.append("- **Answer:** _open_")
    return out + [""]


def render(cwd: str, run: dict, rec: dict) -> dict:
    d = doc_dir(cwd, run)
    title = run.get("title", run["id"])
    s = summary(rec)
    qs = sorted(rec["questions"].values(), key=_sort_key)
    head = [f"**Run:** {run['id']} · **Bank:** v{rec.get('bank_version')} · **Updated:** {today()}", "", GEN, ""]
    counts = (f"{s['total']} questions ({s['by_family']['standard']} standard, {s['by_family']['extracted']} "
              f"extracted, {s['by_family']['raised']} raised) · {s['open']} open, of which "
              f"{len(s['open_blocking'])} block progress · {s['decided']} decided · {s['not_applicable']} not applicable")
    # clarifications.md
    lines = [f"# Clarifications: {title}", "", *head, "## Summary", "", counts, ""]
    for fam, label in (("standard", "Standard questions"), ("extracted", "Questions from this requirement"),
                       ("raised", "Questions raised instead of guessing")):
        group = [q for q in qs if q["family"] == fam and q["status"] in ("open", "decided")]
        if group:
            lines += [f"## {label}", ""]
            for q in group:
                lines += _q_block(q)
    gone = [q for q in qs if q["status"] in ("not-applicable", "withdrawn")]
    if gone:
        lines += ["## Not applicable", ""]
        lines += [f"- **{q['id']}** {q['title']} — {q.get('na_reason', '')}" for q in sorted(gone, key=lambda q: q["id"])]
        lines.append("")
    lines += ["## How a question gets answered", "",
              "Tell the person running the factory your choice. It is recorded with your name through a "
              "permission prompt only you can accept: `factory.py clarify answer <ID>=\"<answer>\" --by "
              "\"<your name>\"` (or `<ID>=default` to accept the proposed default). Nobody else records it for you.", ""]
    _write(os.path.join(d, "clarifications.md"), "\n".join(lines))
    # decisions.md
    dec = [q for q in sorted(rec["questions"].values(), key=lambda q: q["id"]) if q["status"] == "decided"]
    opn = [q for q in qs if q["status"] == "open"]
    lines = [f"# Decisions: {title}", "", *head, "## Decisions", ""]
    for q in dec:
        carried = f" (carried from run {q['carried_from']})" if q.get("carried_from") else ""
        lines += [f"### {q['id']} — {q['title']}", "", f"- **Family:** {FAMILY_LABEL[q['family']]}",
                  f"- **Answer:** {q['answer']}", f"- **Decided by:** {q['decided_by']} · **Date:** {q['date']}{carried}", ""]
    if not dec:
        lines += ["_None yet._", ""]
    lines += ["## Outstanding", ""]
    for q in opn:
        tag = "blocks progress" if (q["blocking"] or q["family"] == "raised") else \
            f"provisional default in use: {default_text(q)}"
        lines.append(f"- **{q['id']}** {q['title']} — {tag}")
    if not opn:
        lines.append("_Nothing outstanding._")
    _write(os.path.join(d, "decisions.md"), "\n".join(lines) + "\n")
    # options-pack.md: the client-readable decision paper (blocking questions only)
    pend = [q for q in qs if q["status"] == "open" and (q["blocking"] or q["family"] == "raised")]
    lines = [f"# Decisions we need from you: {title}", "", f"**Updated:** {today()}", "",
             f"{len(pend)} decision(s) pending · {s['decided']} already decided · {s['not_applicable']} not applicable",
             "", GEN, "",
             "## How to use this page", "",
             "1. Read each pending question: what we found, why it matters, the options and what we recommend.",
             "2. A recommendation is advice, not a decision. Choosing against it is normal and needs no reason.",
             "3. Tell us your choice. It is recorded with **your name and today's date**, never as \"the client\" "
             "or a company, and never by an AI agent.", "",
             "## Pending decisions", ""]
    for q in pend:
        lines += [f"### {q['id']} — {q['title']}", ""]
        if q.get("question") and q["question"] != q["title"]:
            lines += [q["question"], ""]
        if q.get("finding"):
            lines += [f"**What we found:** {q['finding']}", ""]
        if q.get("why"):
            lines += [f"**Why it matters:** {q['why']}", ""]
        if q.get("options"):
            lines += [f"{n}. {o}" for n, o in enumerate(q["options"], 1)] + [""]
        lines += [f"**Recommended:** {default_text(q)}", "", "**Your decision:** ⬜ pending", ""]
    if not pend:
        lines += ["Nothing is waiting for you.", ""]
    lines += ["## Already decided", ""]
    lines += [f"- **{q['id']}** {q['title']}: {q['answer']} — {q['decided_by']}, {q['date']}" for q in dec] or ["_None yet._"]
    lines += ["", "## Not applicable", ""]
    lines += [f"- **{q['id']}** {q['title']} — {q.get('na_reason', '')}" for q in gone] or ["_None._"]
    nb = len(s["provisional"])
    lines += ["", "---", "", f"_{nb} smaller question(s) are not shown here: the team proceeds on the labelled "
                             "default and you can change any of them in the proposal review._" if nb else ""]
    _write(os.path.join(d, "options-pack.md"), "\n".join(lines) + "\n")
    return {"clarifications": os.path.join(d, "clarifications.md"), "decisions": os.path.join(d, "decisions.md"),
            "options_pack": os.path.join(d, "options-pack.md")}


def show(rec: dict, only_open: bool = False) -> list[dict]:
    keys = ("id", "title", "type", "blocking", "status", "question", "finding", "options", "default", "answer",
            "decided_by", "date", "raised_by", "blocks")
    return [{k: q.get(k) for k in keys if q.get(k) not in (None, "", [])}
            for q in sorted(rec["questions"].values(), key=_sort_key) if not only_open or q["status"] == "open"]
