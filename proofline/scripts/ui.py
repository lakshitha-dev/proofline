#!/usr/bin/env python3
"""UI evidence the factory judges: design tokens (W3C DTCG), raw values that bypass the tokens, microcopy,
axe accessibility results, Lighthouse reports, the inspector's report on the built app, and the fidelity of a
built screen to its approved mockup. The browsers and tools run as project commands (or fidelity.mjs); this
module only reads their output and decides.

  ui.py tokens    <tokens.json>
  ui.py rawlint   <files...> --tokens <tokens.json>
  ui.py copy      <files...>
  ui.py axe       <dir or files...>
  ui.py lighthouse <dir or files...>
  ui.py fidelity  <mockup-snapshot.json> <built-snapshot.json>
Standard library only.
"""
from __future__ import annotations

import argparse
import glob as _glob
import json
import os
import re
import sys

# ---------------------------------------------------------------- design tokens (DTCG 2025.10)
TOKEN_TYPES = {"color", "dimension", "fontFamily", "fontWeight", "duration", "cubicBezier", "number", "shadow",
               "typography", "border", "strokeStyle", "transition", "gradient"}
REQUIRED_TYPES = {"color": "colours", "dimension": "spacing and radius", "fontFamily": "type"}
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")


def _hex6(value: str) -> str:
    v = value.lower().lstrip("#")
    if len(v) in (3, 4):
        v = "".join(c * 2 for c in v)
    return "#" + (v[:6] if len(v) == 8 and v.endswith("ff") else v)


def _dim(value) -> str | None:
    """A dimension token's value as CSS text: '16px' from '16px' or {"value": 16, "unit": "px"}."""
    if isinstance(value, dict) and "value" in value:
        return f"{value['value']:g}{value.get('unit', 'px')}" if isinstance(value["value"], (int, float)) else None
    if isinstance(value, str) and re.fullmatch(r"-?\d+(?:\.\d+)?(?:px|rem|em)", value.strip()):
        return value.strip()
    return None


def _color(value) -> str | None:
    if isinstance(value, str) and HEX.fullmatch(value.strip()):
        return _hex6(value.strip())
    if isinstance(value, dict) and isinstance(value.get("hex"), str):
        return _hex6(value["hex"])
    return None


def load_tokens(path: str) -> dict:
    """{"errors": [...], "tokens": {"a.b.c": {"type": t, "value": v}}, "colors": set, "dims": set, "fonts": set}"""
    out = {"errors": [], "tokens": {}, "colors": set(), "dims": set(), "fonts": set()}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        out["errors"].append(f"design tokens missing: {path} (the designer writes them with the mockup)")
        return out
    except ValueError as exc:
        out["errors"].append(f"{os.path.basename(path)} is not valid JSON: {exc}")
        return out

    def walk(node, path_, inherited):
        if not isinstance(node, dict):
            return
        typ = node.get("$type", inherited)
        if "$value" in node:
            name = ".".join(path_)
            if typ not in TOKEN_TYPES:
                out["errors"].append(f"token {name} has no valid $type (got {typ!r}; set it on the token or its group)")
                return
            val = node["$value"]
            out["tokens"][name] = {"type": typ, "value": val}
            if isinstance(val, str) and val.startswith("{") and val.endswith("}"):
                return  # an alias: resolved below
            if typ == "color":
                c = _color(val)
                if c:
                    out["colors"].add(c)
                else:
                    out["errors"].append(f"token {name}: colour value {val!r} is not a hex colour")
            elif typ == "dimension":
                d = _dim(val)
                if d:
                    out["dims"].add(d)
                else:
                    out["errors"].append(f"token {name}: dimension value {val!r} needs a number and px or rem")
            elif typ == "fontFamily":
                fams = val if isinstance(val, list) else [val]
                out["fonts"] |= {str(x).strip().strip("'\"").lower() for x in fams}
            return
        for k, v in node.items():
            if not k.startswith("$"):
                walk(v, path_ + [k], typ)

    walk(data, [], None)
    for name, t in out["tokens"].items():
        v = t["value"]
        if isinstance(v, str) and v.startswith("{") and v.endswith("}") and v[1:-1] not in out["tokens"]:
            out["errors"].append(f"token {name} refers to {v}, which is not a token")
    have = {t["type"] for t in out["tokens"].values()}
    for typ, what in REQUIRED_TYPES.items():
        if typ not in have:
            out["errors"].append(f"tokens have no {typ} token ({what}); the mockup and the build take every "
                                 f"{what} value from the tokens")
    return out


# ---------------------------------------------------------------- raw values that bypass the tokens
STYLE_PROPS = r"(?:margin|padding|gap|row-gap|column-gap|font-size|border-radius|inset|top|right|bottom|left)" \
              r"(?:-(?:top|right|bottom|left|inline|block|start|end))*"
DECL = re.compile(r"(?<![\w-])(" + STYLE_PROPS + r")\s*:\s*([^;}\"'\n]+)", re.I)
PX = re.compile(r"(?<![\w.-])(-?\d+(?:\.\d+)?)(px|rem)\b")
FONT_DECL = re.compile(r"(?<![\w-])font-family\s*:\s*([^;}\n]+)", re.I)
TW_ARBITRARY = re.compile(r"\b(?:p|px|py|pt|pr|pb|pl|m|mx|my|mt|mr|mb|ml|gap|gap-x|gap-y|text|rounded|space-x|"
                          r"space-y|inset|top|left|right|bottom)-\[(-?\d+(?:\.\d+)?(?:px|rem))\]")
FREE = {"0", "0px", "1px", "-1px", "0rem"}
STYLE_FILES = (".css", ".scss", ".sass", ".less", ".html", ".htm", ".tsx", ".jsx", ".vue", ".svelte", ".astro",
               ".ts", ".js", ".cshtml", ".razor")
GENERIC_FONTS = {"inherit", "initial", "unset", "sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif",
                 "ui-serif", "ui-monospace", "cursive", "emoji", "math", "var"}


def _strip_noise(text: str) -> str:
    """Drop comments and SVG drawings (whose path data is full of numbers that are not styles)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"<svg\b.*?</svg>", "", text, flags=re.S | re.I)


LINK_ATTR = re.compile(r"""(?:href|to|id|for|xlink:href|aria-\w+|data-\w+|name)\s*=\s*\{?\s*["'`]?\s*$""", re.I)


def _hex_hits(text: str) -> list[str]:
    """Hex colours, but not fragment links or ids such as href="#add" or #face-card."""
    out = []
    for m in HEX.finditer(text):
        nxt = text[m.end():m.end() + 1]
        if nxt in ("-", "_") or LINK_ATTR.search(text[max(0, m.start() - 40):m.start()]):
            continue
        out.append(_hex6(m.group(0)))
    return out


def raw_values(paths: list[str], tokens: dict) -> list[str]:
    """Colours, spacing, radius, font sizes and fonts written as literals instead of tokens."""
    errors = []
    colors, dims, fonts = tokens["colors"], tokens["dims"], tokens["fonts"]
    for p in paths:
        if not p.lower().endswith(STYLE_FILES):
            continue
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                text = _strip_noise(f.read())
        except OSError:
            continue
        name = os.path.basename(p)
        bad_c = sorted(set(_hex_hits(text)) - colors)
        if bad_c:
            errors.append(f"{name}: colours {', '.join(bad_c[:6])} are not design tokens (use the token, e.g. "
                          "var(--color-...))")
        bad_d = set()
        for m in DECL.finditer(text):
            for v in PX.finditer(m.group(2)):
                lit = f"{float(v.group(1)):g}{v.group(2)}"
                if lit not in FREE and lit not in dims:
                    bad_d.add(f"{m.group(1).lower()}: {lit}")
        for m in TW_ARBITRARY.finditer(text):
            lit = m.group(1)
            if lit not in dims:
                bad_d.add(f"[{lit}]")
        if bad_d:
            errors.append(f"{name}: sizes {', '.join(sorted(bad_d)[:6])} are not design tokens (use a spacing, "
                          "radius or type token)")
        if fonts:
            bad_f = set()
            for m in FONT_DECL.finditer(text):
                for fam in m.group(1).split(","):
                    fam = fam.strip().strip("'\"").lower()
                    if fam and not fam.startswith("var(") and fam not in fonts and fam not in GENERIC_FONTS:
                        bad_f.add(fam)
            if bad_f:
                errors.append(f"{name}: fonts {', '.join(sorted(bad_f)[:4])} are not in the tokens")
    return errors


# ---------------------------------------------------------------- microcopy
TEXT_ATTR = re.compile(r"""\b(?:aria-label|placeholder|title|alt|label)\s*=\s*["']([^"'{}]{2,120})["']""", re.I)
BUTTON = re.compile(r"<(button|a)\b[^>]*>\s*([^<>{}]{1,60}?)\s*</\1>", re.I | re.S)
SUBMIT_VALUE = re.compile(r"""<input\b[^>]*type\s*=\s*["']submit["'][^>]*value\s*=\s*["']([^"']+)["']""", re.I)
HEADING = re.compile(r"<(h[1-6]|button|label|th)\b[^>]*>\s*([^<>{}]{3,80}?)\s*</\1>", re.I | re.S)
TEXT_NODE = re.compile(r">\s*([^<>{}]{2,200}?)\s*<", re.S)
BARE_ACTIONS = {"submit", "ok", "okay", "click", "go", "yes", "no", "send", "save", "continue", "proceed",
                "click me", "button"}
PLACEHOLDER = re.compile(r"\blorem ipsum\b|\bdolor sit amet\b|\bTODO\b|\bFIXME\b|\bTBD\b|\bxxx+\b|\bplaceholder text\b|"
                         r"\bsample text\b|\btext goes here\b", re.I)
GENERIC_ERROR = re.compile(r"^\s*(?:an?\s+)?(?:unknown\s+|unexpected\s+)?(?:error(?:\s+occurred)?|something went wrong|"
                           r"invalid(?:\s+input|\s+value|\s+data)?|failed|oops[!.]*|request failed|error!?)\s*[.!]*\s*$",
                           re.I)
SMALL_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with", "via"}


def _visible(text: str) -> str:
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
    return _strip_noise(text)


def _title_case(s: str) -> bool:
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", s)]
    big = [w for w in words if w.lower() not in SMALL_WORDS]
    return len(words) >= 3 and len(big) >= 3 and all(w[0].isupper() and not w.isupper() for w in big)


def copy_problems(paths: list[str]) -> list[str]:
    errors = []
    for p in paths:
        if not p.lower().endswith((".html", ".htm", ".tsx", ".jsx", ".vue", ".svelte", ".astro", ".cshtml",
                                   ".razor")):
            continue
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                text = _visible(f.read())
        except OSError:
            continue
        name = os.path.basename(p)
        strings = [m.group(1).strip() for m in TEXT_NODE.finditer(text)] + \
                  [m.group(1).strip() for m in TEXT_ATTR.finditer(text)]
        strings = [s for s in strings if re.search(r"[A-Za-z]", s) and not re.search(r"[;=]|=>|\)\s*$|^\W", s)]
        found = set()
        for s in strings:
            if re.search(r"\bclick here\b|^\s*here\s*$|\bread more\b\s*$", s, re.I):
                found.add(f"'{s[:40]}' says nothing about where it goes; name the destination")
            if PLACEHOLDER.search(s):
                found.add(f"'{s[:40]}' is placeholder text")
            if GENERIC_ERROR.match(s):
                found.add(f"'{s[:40]}' is a bare error; say what happened and what to do next")
            if re.search(r"\b(?:error|failed|invalid|wrong)\b[^!]*!", s, re.I):
                found.add(f"'{s[:40]}' shouts at the user; drop the exclamation mark")
        for m in list(BUTTON.finditer(text)) + [(None, v) for v in SUBMIT_VALUE.findall(text)]:
            label = (m.group(2) if hasattr(m, "group") else m[1]).strip()
            if label.lower() in BARE_ACTIONS:
                found.add(f"'{label}' does not say what happens; name the action (e.g. 'Submit request')")
        for m in HEADING.finditer(text):
            if _title_case(m.group(2)):
                found.add(f"'{m.group(2).strip()[:40]}' is in Title Case; use sentence case")
        errors += [f"{name}: {x}" for x in sorted(found)]
    return errors


# ---------------------------------------------------------------- reports: axe, Lighthouse, inspector
def _files(spec) -> list[str]:
    items = spec if isinstance(spec, list) else [spec]
    out = []
    for it in items:
        if os.path.isdir(it):
            for root, _, names in os.walk(it):
                out += [os.path.join(root, n) for n in names if n.endswith(".json")]
        else:
            out += [x for x in _glob.glob(it, recursive=True) if x.endswith(".json")] if any(c in it for c in "*?[") \
                else ([it] if os.path.isfile(it) else [])
    return sorted(set(out))


BLOCKING_IMPACT = {"serious", "critical"}


def parse_axe(paths) -> dict:
    """@axe-core/playwright's AxeBuilder().analyze() results, one JSON file per screen, state and width."""
    reports, blocking, minor = [], [], []
    for f in _files(paths):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            blocking.append({"file": os.path.basename(f), "id": "unreadable", "help": "not valid axe JSON",
                             "impact": "critical", "nodes": 0})
            continue
        if not isinstance(data, dict) or "violations" not in data:
            continue
        reports.append(os.path.basename(f))
        for v in data.get("violations", []):
            item = {"file": os.path.basename(f), "id": v.get("id"), "help": (v.get("help") or "")[:100],
                    "impact": v.get("impact"), "nodes": len(v.get("nodes", [])),
                    "target": ((v.get("nodes") or [{}])[0].get("target") or [""])[0]}
            (blocking if (v.get("impact") or "").lower() in BLOCKING_IMPACT else minor).append(item)
    return {"reports": reports, "blocking": blocking, "minor": minor}


LH_DEFAULTS = {"performance": 0.9, "accessibility": 0.95, "lcp_ms": 2500, "cls": 0.1, "tbt_ms": 200, "js_kb": 350}


def parse_lighthouse(paths, budget: dict | None = None) -> dict:
    """Lighthouse result JSON (lhr), e.g. .lighthouseci/lhr-*.json from `lhci collect`."""
    b = {**LH_DEFAULTS, **(budget or {})}
    pages, errors = [], []
    for f in _files(paths):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                lhr = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(lhr, dict) or "categories" not in lhr or "audits" not in lhr:
            continue
        a = lhr["audits"]
        num = lambda k: (a.get(k) or {}).get("numericValue")  # noqa: E731
        js = None
        for item in ((a.get("resource-summary") or {}).get("details") or {}).get("items", []) or []:
            if item.get("resourceType") == "script":
                js = round(item.get("transferSize", 0) / 1024, 1)
        page = {"url": lhr.get("finalDisplayedUrl") or lhr.get("finalUrl") or lhr.get("requestedUrl"),
                "performance": (lhr["categories"].get("performance") or {}).get("score"),
                "accessibility": (lhr["categories"].get("accessibility") or {}).get("score"),
                "lcp_ms": num("largest-contentful-paint"), "cls": num("cumulative-layout-shift"),
                "tbt_ms": num("total-blocking-time"), "js_kb": js}
        pages.append(page)
        for k in ("performance", "accessibility"):
            if page[k] is not None and page[k] < b[k]:
                errors.append(f"{page['url']}: {k} score {page[k]:.2f} (min {b[k]})")
        for k, label in (("lcp_ms", "LCP"), ("cls", "CLS"), ("tbt_ms", "TBT"), ("js_kb", "JS kB")):
            if page[k] is not None and page[k] > b[k]:
                errors.append(f"{page['url']}: {label} {round(page[k], 2)} (max {b[k]})")
    return {"pages": pages, "errors": errors}


def inspector_fails(path: str) -> tuple[list[str] | None, str | None]:
    """FAIL findings in a taste-inspector report.json (inspect.mjs --json --app)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            rep = json.load(f)
    except OSError:
        return None, "missing"
    except ValueError:
        return None, "not valid JSON"
    return sorted({x.get("id", "?") for x in rep.get("findings", []) if x.get("level") == "FAIL"}), None


# ---------------------------------------------------------------- fidelity (Design2Code-style element match)
def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _tokens(s: str) -> set:
    return set(re.findall(r"[a-z0-9]+", _norm_text(s)))


def fidelity(mock: dict, built: dict, tolerance_px: int = 24) -> dict:
    """Compare a fidelity.mjs snapshot of the approved mockup with one of the built screen at the same width.
    Text: share of the mockup's visible text blocks found in the built screen (data values may differ: a block
    counts when most of its words are there). Actions: buttons and links matched by role and name. Layout:
    for matched blocks, their centre positions (relative to the screen's content box) within a tolerance."""
    def blocks(s):
        return [b for b in s.get("texts", []) if _norm_text(b.get("text"))]
    mb, bb = blocks(mock), blocks(built)
    btoks = [(_tokens(b["text"]), b) for b in bb]
    matched, missing_text, moved = [], [], []
    for b in mb:
        t = _tokens(b["text"])
        if not t:
            continue
        best = max(btoks, key=lambda x: len(t & x[0]) / max(len(t), 1), default=None)
        if best and len(t & best[0]) / len(t) >= 0.6:
            matched.append((b, best[1]))
        else:
            missing_text.append(b["text"][:60])
    text_score = len(matched) / max(len([b for b in mb if _tokens(b["text"])]), 1)
    acts_b = {(a.get("role"), _norm_text(a.get("name"))) for a in built.get("actions", [])}
    acts_m = [(a.get("role"), _norm_text(a.get("name"))) for a in mock.get("actions", []) if _norm_text(a.get("name"))]
    missing_actions = [f"{r} '{n}'" for r, n in acts_m if (r, n) not in acts_b
                       and not any(n and n in x[1] for x in acts_b if x[0] == r)]
    action_score = 1 - len(missing_actions) / len(acts_m) if acts_m else 1.0
    ok_pos = 0
    for m, b in matched:
        dx = abs((m.get("x", 0) + m.get("w", 0) / 2) - (b.get("x", 0) + b.get("w", 0) / 2))
        dy = abs((m.get("y", 0) + m.get("h", 0) / 2) - (b.get("y", 0) + b.get("h", 0) / 2))
        if dx <= tolerance_px * 2 and dy <= max(tolerance_px * 4, 0.1 * float(built.get("height") or 0)):
            ok_pos += 1
        else:
            moved.append(f"'{m['text'][:30]}' moved {int(dx)}px across, {int(dy)}px down")
    layout_score = ok_pos / len(matched) if matched else 0.0
    score = round(0.45 * text_score + 0.35 * action_score + 0.20 * layout_score, 3)
    overflow = bool(built.get("overflow_x"))
    return {"score": score, "text": round(text_score, 3), "actions": round(action_score, 3),
            "layout": round(layout_score, 3), "missing_text": missing_text[:10],
            "missing_actions": missing_actions[:10], "moved": moved[:10], "overflow_x": overflow}


def fidelity_dir(d: str, screens: list[str], widths: list[int], floor: float) -> dict:
    """Judge every screen and width under d (<SCR>-<width>-mockup.json / -built.json, from fidelity.mjs)."""
    out, errors = {}, []
    for sid in screens:
        for w in widths:
            mp, bp = (os.path.join(d, f"{sid}-{w}-{k}.json") for k in ("mockup", "built"))
            if not (os.path.isfile(mp) and os.path.isfile(bp)):
                errors.append(f"{sid} at {w}px has no fidelity snapshots (run factory.py fidelity)")
                continue
            with open(mp, "r", encoding="utf-8") as f1, open(bp, "r", encoding="utf-8") as f2:
                r = fidelity(json.load(f1), json.load(f2))
            out[f"{sid}@{w}"] = r
            if r["score"] < floor:
                why = (r["missing_text"][:3] and ["missing text " + ", ".join(repr(x) for x in r["missing_text"][:3])]
                       or []) + (r["missing_actions"][:3] and ["missing " + ", ".join(r["missing_actions"][:3])] or []) \
                    + (r["moved"][:2] or [])
                errors.append(f"{sid} at {w}px matches the approved mockup at {r['score']:.2f} (min {floor:g}): "
                              + "; ".join(why))
            if r["overflow_x"]:
                errors.append(f"{sid} at {w}px scrolls sideways")
    return {"screens": out, "errors": errors}


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="ui.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("tokens"); s.add_argument("path")
    s = sub.add_parser("rawlint"); s.add_argument("files", nargs="+"); s.add_argument("--tokens", required=True)
    s = sub.add_parser("copy"); s.add_argument("files", nargs="+")
    s = sub.add_parser("axe"); s.add_argument("paths", nargs="+")
    s = sub.add_parser("lighthouse"); s.add_argument("paths", nargs="+")
    s = sub.add_parser("fidelity"); s.add_argument("mockup"); s.add_argument("built")
    a = ap.parse_args(argv)
    if a.cmd == "tokens":
        t = load_tokens(a.path)
        out = {"ok": not t["errors"], "errors": t["errors"], "tokens": len(t["tokens"])}
    elif a.cmd == "rawlint":
        errs = raw_values(a.files, load_tokens(a.tokens))
        out = {"ok": not errs, "errors": errs}
    elif a.cmd == "copy":
        errs = copy_problems(a.files)
        out = {"ok": not errs, "errors": errs}
    elif a.cmd == "axe":
        r = parse_axe(a.paths)
        out = {"ok": not r["blocking"], **r}
    elif a.cmd == "lighthouse":
        r = parse_lighthouse(a.paths)
        out = {"ok": not r["errors"], **r}
    else:
        with open(a.mockup, "r", encoding="utf-8") as f1, open(a.built, "r", encoding="utf-8") as f2:
            out = fidelity(json.load(f1), json.load(f2))
    print(json.dumps(out, indent=2))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
