#!/usr/bin/env python3
"""Test-quality evidence the factory reads from a project's own tools: mutation reports, coverage reports,
security scanner SARIF, and a lint for test files. The tools themselves (Stryker, mutmut, coverlet,
c8/istanbul, coverage.py, Semgrep, Gitleaks, osv-scanner) run as project commands; this module only parses
their standard report formats and decides.

  quality.py mutation <report.json> [--files a,b] [--min 70]
  quality.py coverage <cobertura.xml|lcov.info> [--files a,b] [--min-line 80] [--min-branch 70]
  quality.py sarif    <report.sarif>
  quality.py testlint <test files...>
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

KILLED = {"killed", "timeout"}
SURVIVED = {"survived", "nocoverage"}
NOT_COUNTED = {"ignored", "compileerror", "runtimeerror", "pending", "skipped"}


def _norm(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _matches(path: str, files: list[str] | None) -> bool:
    if not files:
        return True
    p = _norm(path)
    return any(p == _norm(f) or p.endswith("/" + _norm(f)) or _norm(f).endswith("/" + p) for f in files)


# ---------------------------------------------------------------- mutation
def parse_mutation(path: str, files: list[str] | None = None) -> dict:
    """Stryker's mutation-testing-report-schema JSON ({"files": {path: {"mutants": [...]}}}), or a summary
    ({"killed": n, "survived": n, "timeout": n, "no_coverage": n}) such as mutmut's CI stats."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    killed = survived = 0
    survivors = []
    if isinstance(data.get("files"), dict):
        for fname, body in data["files"].items():
            if not _matches(fname, files):
                continue
            for m in body.get("mutants", []):
                st = str(m.get("status", "")).lower()
                if st in KILLED:
                    killed += 1
                elif st in SURVIVED:
                    survived += 1
                    loc = (m.get("location") or {}).get("start") or {}
                    survivors.append({"file": _norm(fname), "line": loc.get("line"),
                                      "mutator": m.get("mutatorName"), "replacement": m.get("replacement"),
                                      "status": m.get("status")})
    else:
        killed = int(data.get("killed", 0)) + int(data.get("timeout", 0))
        survived = int(data.get("survived", 0)) + int(data.get("no_coverage", data.get("no_tests", 0)))
    total = killed + survived
    score = round(100.0 * killed / total, 1) if total else None
    return {"score": score, "killed": killed, "survived": survived, "total": total, "survivors": survivors[:50]}


# ---------------------------------------------------------------- coverage
def parse_cobertura(path: str) -> dict:
    """{file: {line: (hits, branches_covered, branches_total)}}"""
    out: dict[str, dict] = {}
    root = ET.parse(path).getroot()
    sources = [s.text.strip() for s in root.iter("source") if s.text]
    for cls in root.iter("class"):
        fname = _norm(cls.get("filename") or "")
        lines = out.setdefault(fname, {})
        for ln in cls.iter("line"):
            n = int(ln.get("number", 0))
            hits = int(float(ln.get("hits", 0)))
            bc = bt = 0
            m = re.search(r"\((\d+)/(\d+)\)", ln.get("condition-coverage") or "")
            if ln.get("branch") == "true" and m:
                bc, bt = int(m.group(1)), int(m.group(2))
            prev = lines.get(n, (0, 0, 0))
            lines[n] = (max(prev[0], hits), max(prev[1], bc), max(prev[2], bt))
    return {"files": out, "sources": sources}


def parse_lcov(path: str) -> dict:
    out: dict[str, dict] = {}
    cur = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line.startswith("SF:"):
                cur = out.setdefault(_norm(line[3:]), {})
            elif line.startswith("DA:") and cur is not None:
                n, hits = line[3:].split(",")[:2]
                prev = cur.get(int(n), (0, 0, 0))
                cur[int(n)] = (max(prev[0], int(hits)), prev[1], prev[2])
            elif line.startswith("BRDA:") and cur is not None:
                n, _blk, _br, taken = line[5:].split(",")[:4]
                prev = cur.get(int(n), (0, 0, 0))
                cur[int(n)] = (prev[0], prev[1] + (1 if taken not in ("-", "0") else 0), prev[2] + 1)
            elif line == "end_of_record":
                cur = None
    return {"files": out, "sources": []}


def parse_coverage(path: str) -> dict:
    return parse_lcov(path) if path.endswith((".info", ".lcov")) else parse_cobertura(path)


def coverage_of(report: dict, files: list[str], changed: dict[str, set] | None = None) -> dict:
    """Line and branch coverage over `files`, restricted to changed line numbers when given."""
    lh = lt = bh = bt = 0
    per = {}
    for f in files:
        key = next((k for k in report["files"] if _matches(k, [f])), None)
        if key is None:
            per[f] = {"line": None, "note": "not in the coverage report"}
            continue
        lines = report["files"][key]
        want = changed.get(f) if changed else None
        fl = fh = fb = fbt = 0
        for n, (hits, bc, btot) in lines.items():
            if want is not None and n not in want:
                continue
            fl += 1
            fh += 1 if hits > 0 else 0
            fb += bc
            fbt += btot
        lt, lh, bh, bt = lt + fl, lh + fh, bh + fb, bt + fbt
        per[f] = {"line": round(100.0 * fh / fl, 1) if fl else None,
                  "branch": round(100.0 * fb / fbt, 1) if fbt else None, "lines": fl}
    return {"line": round(100.0 * lh / lt, 1) if lt else None, "branch": round(100.0 * bh / bt, 1) if bt else None,
            "lines": lt, "files": per}


def changed_line_numbers(cwd: str, base: str, files: list[str]) -> dict[str, set]:
    """Added or modified line numbers per file since `base` (git diff -U0)."""
    try:
        p = subprocess.run(["git", "diff", "-U0", base, "--", *files], cwd=cwd, capture_output=True, text=True,
                           timeout=60, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return {}
    out: dict[str, set] = {}
    cur = None
    for line in p.stdout.splitlines():
        if line.startswith("+++ "):
            cur = None if line.endswith("/dev/null") else _norm(line[4:].split("/", 1)[1] if line[4:].startswith("b/") else line[4:])
            if cur:
                out.setdefault(cur, set())
        elif line.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                start, count = int(m.group(1)), int(m.group(2) or 1)
                out[cur] |= set(range(start, start + count))
    return out


# ---------------------------------------------------------------- SARIF (Semgrep, Gitleaks, osv-scanner, CodeQL)
HIGH = {"error"}


def parse_sarif(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    findings = []
    for run in data.get("runs", []):
        tool = ((run.get("tool") or {}).get("driver") or {}).get("name", "scanner")
        rules = {r.get("id"): r for r in ((run.get("tool") or {}).get("driver") or {}).get("rules", []) or []}
        for r in run.get("results", []) or []:
            rule = rules.get(r.get("ruleId")) or {}
            level = (r.get("level") or (rule.get("defaultConfiguration") or {}).get("level") or "warning").lower()
            sev = str((rule.get("properties") or {}).get("security-severity", ""))
            try:
                high = level in HIGH or float(sev) >= 7.0
            except ValueError:
                high = level in HIGH
            loc = ((r.get("locations") or [{}])[0].get("physicalLocation") or {})
            findings.append({"tool": tool, "rule": r.get("ruleId"), "high": high, "level": level,
                             "file": ((loc.get("artifactLocation") or {}).get("uri")),
                             "line": (loc.get("region") or {}).get("startLine"),
                             "message": ((r.get("message") or {}).get("text") or "")[:160]})
    return {"findings": findings, "high": [f for f in findings if f["high"]]}


# ---------------------------------------------------------------- test lint
ASSERT = re.compile(r"\bexpect\s*\(|\bassert\b|\bAssert\.|\.Should\(|\bpytest\.raises\b|\bverify\s*\(|"
                    r"toMatch(?:Aria)?Snapshot|toHaveScreenshot|\bcheck\s*\(|Assert\w*\(", re.IGNORECASE)
TRIVIAL = re.compile(r"expect\s*\(\s*(?:true|false|1|0)\s*\)\s*\.\s*toBe\w*\(\s*(?:true|false|1|0)?\s*\)|"
                     r"\bassert\s+(?:True|False|1|0)\s*$|Assert\.(?:True|False)\s*\(\s*(?:true|false)\s*\)|"
                     r"Assert\.Fail\s*\(|expect\.fail\s*\(|\bpytest\.fail\s*\(", re.MULTILINE)
SLEEP = re.compile(r"waitForTimeout\s*\(|\btime\.sleep\s*\(|Thread\.Sleep\s*\(|Task\.Delay\s*\(")
FOCUS_SKIP = re.compile(r"\b(?:test|it|describe)\.(?:only|skip)\s*\(|\bfit\s*\(|\bxit\s*\(|@pytest\.mark\.skip|"
                        r"\[Fact\s*\(\s*Skip\s*=|\[Theory\s*\(\s*Skip\s*=|\[Ignore\b")


def _blocks(text: str, path: str) -> list[tuple[str, str]]:
    """(test name, body) pairs, found by each language's test markers; a rough but useful split."""
    if path.endswith(".py"):
        out, cur, body, indent = [], None, [], 0
        for line in text.splitlines():
            m = re.match(r"^(\s*)(?:async\s+)?def\s+(test\w*)\s*\(", line)
            if m:
                if cur:
                    out.append((cur, "\n".join(body)))
                cur, body, indent = m.group(2), [], len(m.group(1))
                continue
            if cur and line.strip() and len(line) - len(line.lstrip()) <= indent and not line.lstrip().startswith(("#", "@", ")")):
                out.append((cur, "\n".join(body)))
                cur, body = None, []
            elif cur:
                body.append(line)
        if cur:
            out.append((cur, "\n".join(body)))
        return out
    if path.endswith(".cs"):
        parts = re.split(r"\[(?:Fact|Theory)\b[^\]]*\]", text)
        names = re.findall(r"\[(?:Fact|Theory)\b[^\]]*\][^(]*?\b(\w+)\s*\(", text)
        return list(zip(names, parts[1:]))
    starts = list(re.finditer(r"\b(?:test|it)\s*\(\s*(['\"`])(.*?)\1", text))
    return [(m.group(2), text[m.end(): starts[i + 1].start() if i + 1 < len(starts) else len(text)])
            for i, m in enumerate(starts)]


def lint_tests(paths: list[str]) -> dict:
    errors = []
    for p in paths:
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        name = os.path.basename(p)
        for n, body in _blocks(text, p):
            if not ASSERT.search(body):
                errors.append(f"{name}: '{n[:60]}' has no assertion (a test that cannot fail proves nothing)")
        for m in TRIVIAL.finditer(text):
            errors.append(f"{name}: '{m.group(0).strip()[:50]}' asserts a constant; a red test must fail because "
                          "the behaviour is missing")
        if SLEEP.search(text):
            errors.append(f"{name}: fixed sleeps ({SLEEP.search(text).group(0).strip()}) make tests slow and flaky; "
                          "wait for a condition (web-first assertions)")
        if FOCUS_SKIP.search(text):
            errors.append(f"{name}: '{FOCUS_SKIP.search(text).group(0)}' focuses or skips tests; every planned "
                          "test must run")
    return {"ok": not errors, "errors": errors}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="quality.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("mutation"); s.add_argument("path"); s.add_argument("--files"); s.add_argument("--min", type=float, default=70)
    s = sub.add_parser("coverage"); s.add_argument("path"); s.add_argument("--files")
    s.add_argument("--min-line", type=float, default=80); s.add_argument("--min-branch", type=float, default=70)
    s = sub.add_parser("sarif"); s.add_argument("path")
    s = sub.add_parser("testlint"); s.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    files = [x for x in (getattr(a, "files", None) or "").split(",") if x]
    if a.cmd == "mutation":
        r = parse_mutation(a.path, files or None)
        r["ok"] = r["score"] is not None and r["score"] >= a.min
    elif a.cmd == "coverage":
        rep = parse_coverage(a.path)
        r = coverage_of(rep, files or list(rep["files"]))
        r["ok"] = (r["line"] or 0) >= a.min_line and (r["branch"] is None or r["branch"] >= a.min_branch)
    elif a.cmd == "sarif":
        r = parse_sarif(a.path)
        r["ok"] = not r["high"]
    else:
        r = lint_tests(a.paths)
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
