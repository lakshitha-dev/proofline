#!/usr/bin/env python3
"""Proofline / locators - read the page-level locators of the red browser tests and judge how many
elements each one matches in the approved mockup, before the tests are frozen.

A Playwright action on a locator that matches two elements stops with a strict-mode error. In a red test
that defect cannot show (nothing is built yet); it shows at the end of the build, when the test is frozen
and only a person can reopen it. The approved mockup already holds every screen and state the tests will
meet, so the count can be taken there.

    extract(text, path)                      test file text -> one record per page.getBy...() call
    request(records, brief)                  what locators.mjs is asked to count
    judge(records, counts, rows, brief)      records + counts + test plan rows -> the result

This module only reads and judges. locators.mjs does the counting with the project's own Playwright and
factory.py writes the result (specs/<run>/locator-check.json). Arguments travel as data: no text from a
test file is ever evaluated. Standard library only.

Known gaps (stated, not hidden): only calls on a variable named `page` are read (page objects and helper
classes are not); a locator stored in a variable, chained, or built from a variable is reported as not
checked, never guessed; the mockup's sample data may differ from what a test seeds, so a refusal can be
waived on the line with `// locator-ok: <reason>`, which the evidence pack lists.
"""
from __future__ import annotations

import re

METHODS = ("getByRole", "getByLabel", "getByText", "getByPlaceholder", "getByTestId", "getByTitle", "getByAltText")
CALL = re.compile(r"(?<![\w.$])page\s*\.\s*(" + "|".join(METHODS) + r")\s*\(")
TITLE = re.compile(r"(?<![\w.$])(?:test|it)(?:\s*\.\s*(?:only|skip|fixme|fail|slow))?\s*\(")
TEST_ID = re.compile(r"(?<![A-Za-z0-9])(E2E|VIS)[-_ ]0*(\d+)(?![0-9])", re.IGNORECASE)
WAIVER = re.compile(r"locator-ok\s*:\s*(.*)$", re.IGNORECASE)
SCREEN = re.compile(r"\bSCR-\d+\b", re.IGNORECASE)

# what follows the call decides whether Playwright needs exactly one element
CHAINED = {"first", "last", "nth", "filter", "locator", "and", "or", "frameLocator", "contentFrame", "describe",
           *METHODS}
MANY = {"all", "count", "allTextContents", "allInnerTexts", "evaluateAll"}
STRICT = {"click", "dblclick", "fill", "check", "uncheck", "setChecked", "press", "pressSequentially", "type",
          "hover", "focus", "blur", "tap", "clear", "selectOption", "selectText", "setInputFiles", "dragTo",
          "textContent", "innerText", "innerHTML", "inputValue", "getAttribute", "isVisible", "isEnabled",
          "isDisabled", "isChecked", "isEditable", "boundingBox", "screenshot", "scrollIntoViewIfNeeded",
          "dispatchEvent", "evaluate", "waitFor", "ariaSnapshot"}
ABSENT = {"isHidden"}
# matchers that take a list and then accept many elements; with a variable the reader cannot tell
LIST_MATCHERS = {"toHaveText", "toContainText", "toHaveClass", "toContainClass", "toHaveValues"}
GONE = re.compile(r"visible\s*:\s*false|attached\s*:\s*false|state\s*:\s*['\"`](?:detached|hidden)")
MAX_SPAN = 4000  # a locator call longer than this is not followed (and an unclosed bracket costs no more)
MAX_CALLS = 2000  # per file; a file with more is read up to here
MAX_FILE = 2_000_000
_REGEX_BEFORE = set("(,=:[!&|?{};+-*%<>~^")


class NotLiteral(Exception):
    pass


# ---------------------------------------------------------------- a small reader for test source
def _skip_string(s: str, i: int) -> int:
    """`i` is at a quote; return the index after the closing quote (or the end of the text)."""
    q, j = s[i], i + 1
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == q or (q != "`" and s[j] == "\n"):
            return j + 1
        j += 1
    return len(s)


def _skip_regex(s: str, i: int) -> int:
    """`i` is at the opening slash of a regular expression literal; return the index after its flags."""
    j, in_class = i + 1, False
    while j < len(s) and s[j] != "\n":
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "[":
            in_class = True
        elif c == "]":
            in_class = False
        elif c == "/" and not in_class:
            j += 1
            while j < len(s) and (s[j].isalpha()):
                j += 1
            return j
        j += 1
    return i + 1  # not a regular expression after all (a division): step over the slash


def _regex_here(s: str, i: int) -> bool:
    j = i - 1
    while j >= 0 and s[j] in " \t\r\n":
        j -= 1
    return j < 0 or s[j] in _REGEX_BEFORE or s[max(0, j - 5):j + 1].endswith(("return", "typeof"))


def mask(text: str) -> tuple[str, str, dict[int, str]]:
    """(masked, code, waivers). `masked` is the text with comments blanked; `code` also has the inside of every
    string blanked, so a call quoted in a string is not taken for a call. Same length and line breaks."""
    out, waivers, i, n = list(text), {}, 0, len(text)
    code = None
    inner = []
    while i < n:
        c = text[i]
        if c in "'\"`":
            j = _skip_string(text, i)
            inner.append((i + 1, j - 1))
            i = j
        elif c == "/" and text[i + 1:i + 2] == "/":
            j = text.find("\n", i)
            j = n if j == -1 else j
            m = WAIVER.search(text[i:j])
            if m:  # at the end of a line it waives that line; on a line of its own, the line below
                alone = not text[text.rfind("\n", 0, i) + 1:i].strip()
                waivers[text.count("\n", 0, i) + (2 if alone else 1)] = m.group(1).strip() or "no reason given"
            for k in range(i, j):
                out[k] = " "
            i = j
        elif c == "/" and text[i + 1:i + 2] == "*":
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c == "/" and _regex_here(text, i):
            i = _skip_regex(text, i)
        else:
            i += 1
    code = list(out)
    for a, b in inner:
        for k in range(a, b):
            if code[k] != "\n":
                code[k] = " "
    return "".join(out), "".join(code), waivers


def close_of(s: str, i: int) -> int:
    """`i` is at an opening bracket; return the index of its partner, or -1."""
    depth, j, stop = 0, i, min(len(s), i + MAX_SPAN)
    while j < stop:
        c = s[j]
        if c in "'\"`":
            j = _skip_string(s, j)
            continue
        if c == "/" and _regex_here(s, j):
            j = _skip_regex(s, j)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


_ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _unquote(lit: str) -> str:
    q, body, out, i = lit[0], lit[1:-1], [], 0
    if q == "`" and "${" in body:
        raise NotLiteral("a template with ${}")
    while i < len(body):
        c = body[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        e = body[i + 1:i + 2]
        if e == "u" and re.match(r"[0-9a-fA-F]{4}", body[i + 2:i + 6] or ""):
            out.append(chr(int(body[i + 2:i + 6], 16)))
            i += 6
        elif e == "x" and re.match(r"[0-9a-fA-F]{2}", body[i + 2:i + 4] or ""):
            out.append(chr(int(body[i + 2:i + 4], 16)))
            i += 4
        elif e == "\n":
            i += 2
        else:
            out.append(_ESC.get(e, e))
            i += 2
    return "".join(out)


def _value(s: str, i: int) -> tuple[object, int]:
    """Read one literal at `i` (after spaces); return (value, index after it). Raises NotLiteral."""
    while i < len(s) and s[i] in " \t\r\n":
        i += 1
    if i >= len(s):
        raise NotLiteral("nothing to read")
    c = s[i]
    if c in "'\"`":
        j = _skip_string(s, i)
        return _unquote(s[i:j]), j
    if c == "/":
        j = _skip_regex(s, i)
        if j == i + 1:
            raise NotLiteral("not a regular expression")
        body = s[i:j]
        k = body.rindex("/")
        return {"$re": [body[1:k], body[k + 1:]]}, j
    m = re.match(r"-?\d+(?:\.\d+)?(?![\w.])", s[i:])
    if m:
        t = m.group(0)
        return (float(t) if "." in t else int(t)), i + len(t)
    m = re.match(r"(true|false)(?![\w$])", s[i:])
    if m:
        return m.group(1) == "true", i + len(m.group(1))
    if c == "{":
        obj, i = {}, i + 1
        while True:
            while i < len(s) and s[i] in " \t\r\n,":
                i += 1
            if i < len(s) and s[i] == "}":
                return obj, i + 1
            if i < len(s) and s[i] in "'\"":
                j = _skip_string(s, i)
                key, i = _unquote(s[i:j]), j
            else:
                m = re.match(r"[A-Za-z_$][\w$]*", s[i:])
                if not m:
                    raise NotLiteral("an object this reader cannot follow")
                key, i = m.group(0), i + len(m.group(0))
            while i < len(s) and s[i] in " \t\r\n":
                i += 1
            if s[i:i + 1] != ":":
                raise NotLiteral("a shorthand or computed property")
            obj[key], i = _value(s, i + 1)
    raise NotLiteral("a variable or a call")


def read_args(src: str) -> list:
    """The text between the brackets of a call -> its arguments as data. Raises NotLiteral."""
    args, i = [], 0
    while True:
        while i < len(src) and src[i] in " \t\r\n":
            i += 1
        if i >= len(src):
            return args
        v, i = _value(src, i)
        args.append(v)
        while i < len(src) and src[i] in " \t\r\n":
            i += 1
        if i >= len(src):
            return args
        if src[i] != ",":
            raise NotLiteral("an expression")
        i += 1


def _ids(title: str) -> list[str]:
    out = []
    for m in TEST_ID.finditer(title):
        tid = f"{m.group(1).upper()}-{int(m.group(2))}"
        if tid not in out:
            out.append(tid)
    return out


def _tests(masked: str, code: str) -> list[tuple[int, int, list[str]]]:
    """(start, end, ids) of every test(...) call."""
    out = []
    for m in TITLE.finditer(code):
        open_ = m.end() - 1
        end = _test_end(masked, open_)
        if end == -1:
            continue
        j = open_ + 1
        while j < end and masked[j] in " \t\r\n":
            j += 1
        title = masked[j:_skip_string(masked, j)] if masked[j] in "'\"`" else ""
        out.append((open_, end, _ids(title)))
    return out


def _test_end(masked: str, open_: int) -> int:
    """The closing bracket of a test(...) call; tests are long, so follow them further than a locator call."""
    depth, j = 0, open_
    while j < len(masked):
        c = masked[j]
        if c in "'\"`":
            j = _skip_string(masked, j)
            continue
        if c == "/" and _regex_here(masked, j):
            j = _skip_regex(masked, j)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def _use(masked: str, start: int, end: int) -> tuple[str, str | None]:
    """How the call at [start, end] is used: ('strict', None) or ('unchecked', reason)."""
    after = masked[end + 1:end + 400]
    m = re.match(r"\s*\.\s*([A-Za-z_$][\w$]*)\s*\(", after)
    if m:
        name = m.group(1)
        if name in CHAINED:
            return "unchecked", "chained"
        if name in MANY:
            return "unchecked", "many allowed"
        if name in ABSENT:
            return "unchecked", "expects absence"
        if name in STRICT:
            if GONE.search(after[m.end():m.end() + 80].split(")")[0]):
                return "unchecked", "expects absence"
            return "strict", None
        return "unchecked", "unknown use"
    before = masked[max(0, start - 60):start].rstrip()
    if re.search(r"(?<![\w$])expect(?:\s*\.\s*soft)?\s*\($", before):
        m = re.match(r"\s*(?:,\s*(?:'[^'\n]*'|\"[^\"\n]*\"|`[^`]*`)?\s*,?\s*)?\)\s*\.\s*(not\s*\.\s*)?"
                     r"([A-Za-z_$][\w$]*)\s*\(\s*(.?)", after, re.DOTALL)
        if not m:
            return "unchecked", "unknown use"
        if m.group(1) or m.group(2) == "toBeHidden" or GONE.search(after[m.end() - 1:m.end() + 80].split(")")[0]):
            return "unchecked", "expects absence"
        if m.group(2) == "toHaveCount" or m.group(3) == "[":
            return "unchecked", "many allowed"
        if m.group(2) in LIST_MATCHERS and m.group(3) not in "'\"`/":
            return "unchecked", "many allowed"  # a variable may hold a list
        if m.group(2).startswith("to"):
            return "strict", None
        return "unchecked", "unknown use"
    return "unchecked", "assigned"


def extract(text: str, path: str = "") -> list[dict]:
    """One record per page.getBy...() call in a browser test file. Never raises."""
    if len(text) > MAX_FILE:
        return []
    try:
        masked, code, waivers = mask(text)
        tests = _tests(masked, code)
    except Exception:  # an odd file is reported as holding nothing to check, never as a crash
        return []
    out = []
    for n, m in enumerate(CALL.finditer(code)):
        if n >= MAX_CALLS:
            break
        open_ = m.end() - 1
        end = close_of(masked, open_)
        if end == -1:
            continue
        line = masked.count("\n", 0, m.start()) + 1
        ids: list[str] = []
        for a, b, t in tests:
            if a < m.start() < b:
                ids = t  # the innermost test wins: later entries start later
        rec = {"file": path, "line": line, "method": m.group(1), "tests": ids,
               "source": re.sub(r"\s+", " ", text[m.start():end + 1])[:160], "args": None}
        try:
            rec["args"] = read_args(text[open_ + 1:end])
            use, why = _use(masked, m.start(), end)
        except NotLiteral:
            use, why = "unchecked", "not literal"
        except Exception:
            use, why = "unchecked", "not literal"
        # a wrapped call: the waiver may sit on any line of the statement, or on the line above it
        stmt = max(masked.rfind(ch, 0, m.start()) for ch in ";{}") + 1
        while stmt < m.start() and masked[stmt] in " \t\r\n":
            stmt += 1
        first = masked.count("\n", 0, stmt) + 1
        tail = re.match(r"(?:\s*,?\s*\))?\s*\.\s*[A-Za-z_$]", masked[end + 1:end + 200])
        last = masked.count("\n", 0, end + 1 + (tail.end() if tail else 0)) + 1
        waiver = next((waivers[k] for k in range(first, last + 1) if k in waivers), None)
        if waiver and use == "strict":
            use, why = "unchecked", "waived"
            rec["waiver"] = waiver
        rec["use"] = use
        if why:
            rec["why"] = why
        out.append(rec)
    return out


# ---------------------------------------------------------------- what the browser is asked, and the verdict
def states_of(brief: dict) -> list[dict]:
    """Every place in the mockup a test can stand: each state with an anchor, and each screen's own anchor."""
    out, seen = [], set()
    for st in brief.get("states", []):
        if st.get("anchor") and st["screen"] in brief.get("screens", {}):
            key = f"{st['screen']}/{st['state']}"
            if key not in seen:
                seen.add(key)
                out.append({"key": key, "screen": st["screen"], "anchor": st["anchor"]})
    used = {(s["screen"], s["anchor"]) for s in out}
    for sid in brief.get("order", []):
        anchor = brief["screens"][sid].get("anchor")
        if anchor and (sid, anchor) not in used:
            out.append({"key": sid, "screen": sid, "anchor": anchor})
    return out


def request(records: list[dict], brief: dict) -> dict:
    return {"states": states_of(brief),
            "locators": [{"n": i, "method": r["method"], "args": r["args"]}
                         for i, r in enumerate(records) if r["use"] == "strict"]}


def judge(records: list[dict], counts: dict, rows: list[dict], brief: dict) -> dict:
    """counts: {"<record index>": {"SCR-1/default": 2, ...}} from locators.mjs (or {"error": "..."})."""
    named: dict[str, set] = {}
    for r in rows:
        key = (_ids(r["id"]) or [r["id"]])[0]  # E2E-01 in the plan is E2E-1 in a title
        named.setdefault(key, set()).update(s.upper() for s in SCREEN.findall(r.get("gwt", "")))
    screen_of = {s["key"]: s["screen"] for s in states_of(brief)}
    res = {"ambiguous": [], "ambiguous_elsewhere": [], "not_found": [], "unchecked": {}, "waived": []}
    checked = 0
    for i, rec in enumerate(records):
        where = {"file": rec["file"], "line": rec["line"], "locator": rec["source"], "tests": rec["tests"]}
        if rec["use"] != "strict":
            if rec.get("why") == "waived":
                res["waived"].append({**where, "reason": rec.get("waiver", "")})
            else:
                res["unchecked"][rec.get("why", "unknown use")] = res["unchecked"].get(rec.get("why", "unknown use"), 0) + 1
            continue
        c = counts.get(str(i))
        if not isinstance(c, dict) or "error" in c:
            res["unchecked"]["could not be counted"] = res["unchecked"].get("could not be counted", 0) + 1
            continue
        checked += 1
        screens = set().union(*(named.get(t, set()) for t in rec["tests"])) if rec["tests"] else set()
        many = {k: v for k, v in c.items() if isinstance(v, int) and v > 1}
        mine = {k: v for k, v in many.items() if screen_of.get(k, k.split("/")[0]) in screens}
        if mine:
            res["ambiguous"].append({**where, "states": mine})
        elif many:
            res["ambiguous_elsewhere"].append({**where, "states": many})
        elif not any(isinstance(v, int) and v > 0 for v in c.values()):
            res["not_found"].append(where)
    res["totals"] = {"checked": checked, "ambiguous": len(res["ambiguous"]),
                     "ambiguous_elsewhere": len(res["ambiguous_elsewhere"]), "not_found": len(res["not_found"]),
                     "unchecked": sum(res["unchecked"].values()), "waived": len(res["waived"])}
    return res


def message(e: dict) -> str:
    """The refusal line for one ambiguous locator."""
    worst = sorted(e["states"].items(), key=lambda kv: (-kv[1], kv[0]))
    where = ", ".join(f"{n} elements in {k}" for k, n in worst[:3])
    test = f" ({', '.join(e['tests'])})" if e["tests"] else ""
    return (f"{e['file']}:{e['line']}{test} {e['locator']} matches {where} of the approved mockup; Playwright "
            "stops on a locator that matches more than one element")


FIX = ("Narrow each one while the tests can still be edited: scope it to its region, add exact: true or a role, "
       "or use .first() when any match will do. If the test's own data makes it unique, say so on the line: "
       "// locator-ok: <reason>")


def summary_line(totals: dict) -> str:
    return (f"{totals['checked']} checked, {totals['ambiguous']} ambiguous, {totals['not_found']} not found in the "
            f"mockup, {totals['unchecked']} not checked, {totals['waived']} waived")
