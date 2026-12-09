#!/usr/bin/env python3
"""Proofline guard: the PreToolUse referee.

A model judges; a script decides. Claude Code calls this before every
Write / Edit / MultiEdit / NotebookEdit / Read / Bash / PowerShell call.
It is plain Python with no third-party imports, so a prompt cannot argue
with it and a broken venv cannot disable it.

Rules, top down (first match wins):
  R1  Destructive shell commands               -> deny
  R8  Human gates: a factory.py command that passes a human gate (set
      mock_approved/approved/done/abandoned, learn approve/reject/retire/dismiss,
      reopen, clarify answer|withdraw, ui-review sign, mockup reject/change/deviation/
      reconfirm, mockup accept-built|conflict with --by, pipeline --by, init --approver,
      guard-config --scope-mode|--orchestrator-mode,
      --ack-flags) -> ask in the main
      session (the person sees it and clicks; recorded in .factory/human-asks.jsonl,
      which factory.py checks), deny in a subagent. `--results` (hand-fed test
      results) and clearing CLAUDECODE -> deny
  R2  Outward-facing shell commands            -> ask   (human gates 2 and 3)
  R3  Secret files (Read, Grep, write, or via shell) -> deny
  R4  .factory/ state, and the factory-wide lesson store ($PROOFLINE_HOME,
      $FDE_FACTORY_HOME, ~/.claude/proofline and the pre-1.6 ~/.claude/fde-factory),
      are written only by scripts/factory.py -> deny
  R10 Records factory.py renders from its own state (clarifications.md, decisions.md,
      options-pack.md, approval.md, feedback.md, ui-review.md in specs/*/) -> deny
  R11 The user-tester is a black box: it reads the spec and its own notes (specs/), never the code
      (Read, Grep, and cat-style shell reads outside specs/) -> deny
  R9  Claude Code settings, .mcp.json and git hooks (they can switch the guard
      off or add tools)                        -> ask
  R5  Frozen files of every open run           -> deny
      Role write policy (reviewer, test-engineer, ...) -> deny outside role globs
      Main session while a full run is open: specs, docs and markdown only -> deny
      (orchestrator_mode: deny | ask | off)
  R6  Scope guard: during a build, writes outside the in-progress tasks'
      `Files:` lists -> scope_mode "auto" (default): deny in a subagent, warn in the
      main session (allowed, the person sees a message); or ask | deny | off
  R7  Everything else                          -> defer to normal permissions

Only decisions that belong to a person ask (R8, R2, R9, or a mode a person chose with
`factory.py guard-config`). Policy checks answer the agent with a reason, so a factory
run is not stopped for them. A stored "ask" that no person chose (the pre-1.8.1 init
default) is read as the current default.

Shell writes (`>`, `>>`, tee, Set-Content, Out-File, cp, mv, sed -i,
[IO.File]::Write*, and string paths inside `python -c` / `node -e` style
one-liners that write) are parsed best-effort and go through R3-R6 too.
Parsing a shell can never be complete: factory.py also hashes frozen files
and checks the hashes at every gate, which catches any write this misses.

Exit contract: JSON permissionDecision on stdout, exit 0. Failure policy
(SpecClaw's "fail open, but loud" plus one exception): outside factory
projects an internal error lets the call through with a visible warning;
inside a factory project it denies write and shell calls (exit 2 on
unreadable input), because there the guard is what the gates rely on.
"""
from __future__ import annotations

import datetime as _dt
import fnmatch
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
try:
    import human_gate  # shared with factory.py: what counts as a human-gate command
except Exception:  # pragma: no cover - a broken install must not break every session
    human_gate = None

# --------------------------------------------------------------------------
# Rule tables. Each entry: (compiled regex, reason). Matched case-insensitive
# against the whole command string.
# --------------------------------------------------------------------------

_ROOTISH = r"(?:/|~|\$HOME|\*|\.\.?|[A-Za-z]:[\\/]?|\$env:USERPROFILE|C:\\Users\\[^\\\s]+)"

DESTRUCTIVE = [
    (r"\brm\s+(?:-[a-zA-Z]*\s+)*-[a-zA-Z]*[rR][a-zA-Z]*\s+(?:-[a-zA-Z]+\s+)*" + _ROOTISH + r"(?:\s|$|/\*?\s*$)",
     "recursive delete of a root, home, parent or wildcard path"),
    (r"\brm\s+(?:-[a-zA-Z]*\s+)*-[a-zA-Z]*[rR][a-zA-Z]*\s+(?:\S+\s+)*\S*\.\.[\\/]?(?:\s|$)",
     "recursive delete of a path that climbs to a parent directory"),
    (r"\bRemove-Item\b.*-Recurse.*\s" + _ROOTISH + r"(?:\s|$)", "recursive Remove-Item on a root or home path"),
    (r"\b(?:rd|rmdir)\s+/s\b", "recursive rmdir"),
    (r"\bgit\s+push\b[^|;&]*\s(?:--force(?!-with-lease)|-f)(?:\s|$)", "force push rewrites shared history"),
    (r"\bgit\s+push\b[^|;&]*\s\+\S+", "force push via +refspec"),
    (r"\bgh\s+pr\s+merge\b", "the factory never merges; a human merges"),
    (r"\bgh\s+repo\s+delete\b", "repository deletion"),
    (r"\bdrop\s+(?:database|schema|table)\b", "SQL DROP of a database, schema or table"),
    (r"\btruncate\s+(?:table\s+)?\w", "SQL TRUNCATE"),
    (r"\baz\s+(?:group|resource|keyvault|sql\s+db|storage\s+account|webapp|cosmosdb)\s+delete\b", "Azure resource deletion"),
    (r"\bazd\s+down\b", "azd down tears down an environment"),
    (r"\bterraform\s+(?:destroy|apply\s+.*-destroy)\b", "terraform destroy"),
    (r"\bkubectl\s+delete\b", "kubectl delete"),
    (r"\bvercel\s+(?:rm|remove)\b", "Vercel deployment removal"),
    (r"\bpac\s+\S+\s+delete\b", "Power Platform deletion"),
    (r"\b(?:mkfs(?:\.\w+)?|format\s+[A-Za-z]:|diskpart)\b", "disk formatting"),
    (r"\bdd\s+[^|;&]*of=/dev/", "raw disk write"),
    (r"(?:curl|wget|iwr|Invoke-WebRequest|irm|Invoke-RestMethod)\b[^|;&]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", "piping a download into a shell"),
    (r"(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|;&]*\|\s*(?:iex|Invoke-Expression)\b", "piping a download into Invoke-Expression"),
    (r"\bchmod\s+-R\s+777\s+/", "world-writable root"),
    (r":\(\)\s*\{\s*:\|:&\s*\};:", "fork bomb"),
    (r"\bgit\s+config\s+(?:--global\s+)?core\.hooksPath\b", "redirecting git hooks"),
    (r"--no-verify\b", "skipping git hooks"),
    (r"\bclaude\b[^|;&]*--dangerously-skip-permissions\b", "spawning an unguarded Claude session"),
]

ASK = [
    (r"\bgit\s+push\b", "push leaves this machine (human gate 2)"),
    (r"\bgh\s+pr\s+(?:create|edit|close|comment|review)\b", "pull request action is outward-facing (human gate 2)"),
    (r"\bgh\s+(?:issue|release)\s+(?:create|edit|close|comment|delete)\b", "GitHub write is outward-facing"),
    (r"\bgh\s+api\b[^|;&]*(?:-X\s*(?:POST|PUT|PATCH|DELETE)|--method\s+(?:POST|PUT|PATCH|DELETE))", "GitHub API write"),
    (r"\bvercel\b[^|;&]*(?:--prod\b|\bdeploy\b|\bpromote\b)", "deployment (human gate 3)"),
    (r"\bazd\s+(?:up|deploy|provision)\b", "Azure deployment (human gate 3)"),
    (r"\baz\s+deployment\b[^|;&]*\bcreate\b", "Azure deployment (human gate 3)"),
    (r"\bterraform\s+apply\b", "infrastructure change (human gate 3)"),
    (r"\bgit\s+reset\s+--hard\b", "discards uncommitted work"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "deletes untracked files"),
    (r"\bgit\s+(?:checkout|restore)\s+(?:--\s+)?\.(?:\s|$)", "discards working-tree changes"),
    (r"\bgit\s+branch\s+-D\b", "force-deletes a branch"),
    (r"\b(?:npm|pnpm|yarn)\s+publish\b|\bdotnet\s+nuget\s+push\b|\btwine\s+upload\b", "package publish"),
]

DESTRUCTIVE = [(re.compile(p, re.IGNORECASE), r) for p, r in DESTRUCTIVE]
ASK = [(re.compile(p, re.IGNORECASE), r) for p, r in ASK]

SECRET_GLOBS = [
    ".env", ".env.*", "*.pem", "*.key", "*.pfx", "*.p12", "id_rsa*", "id_ed25519*",
    ".credentials.json", "credentials.json", "secrets.json", "*.secrets.json",
    ".npmrc", ".pypirc", ".netrc", ".git-credentials", "*.kdbx",
]
SECRET_ALLOW = [".env.example", ".env.sample", ".env.template", "*.example", "*.pub"]

SHELL_TOOLS = {"Bash", "PowerShell"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
READ_TOOLS = {"Read", "Grep"}  # Glob returns names only, never content

# files that can switch the guard off, add hooks or MCP servers, or run code on git events
PROTECTED_CONFIG = [".claude/settings.json", ".claude/settings.local.json", ".claude/hooks/**", ".mcp.json",
                    ".git/hooks/**", ".git/config", ".claude-plugin/**", "**/hooks/hooks.json"]
# records factory.py renders from .factory/ state; a hand edit would show a decision or sign-off nobody made
GENERATED = ["specs/*/clarifications.md", "specs/*/decisions.md", "specs/*/options-pack.md", "specs/*/approval.md",
             "specs/*/feedback.md",
             "specs/*/ui-review.md", "specs/*/packs/**", "specs/*/ui/**", "specs/*/ui-review.html",
             "specs/*/evidence.md", "specs/*/mission.html"]
BLACK_BOX = "proofline:user-tester"
BLACK_BOX_READS = ["specs/**"]
SHELL_READ = re.compile(r"(?:^|[\s;&|(])(?:cat|type|gc|Get-Content|grep|egrep|rg|findstr|Select-String|sed|awk|head|"
                        r"tail|less|more|strings|xxd|od|git\s+(?:show|diff|log|grep|blame))(?=\s)", re.IGNORECASE)
PATHISH = re.compile(r"""(?:^|[\s'"=])((?:\.{0,2}[\\/])?[\w.-]+(?:[\\/][\w.*-]+)+|[\w-]+\.(?:cs|ts|tsx|js|jsx|py|sql|"""
                     r"""json|razor|cshtml|vue|svelte|go|java|rb|php))""")
WORKTREES = ".worktrees"  # best-of-N attempts: .worktrees/<T>-<n>/<the task's file>
OPEN_STATES_GUARDED = {"researched", "proposed", "mock_approved", "tasks_ready", "tests_red", "building",
                       "verifying", "review", "pr_ready"}
ENV_TAMPER = re.compile(r"CLAUDECODE[^\n]*?(?:=|\bunset\b)|(?:\bunset\b|env\s+(?:-\w+\s+)*-u|\bdel\b|\.pop\(|"
                        r"Remove-Item|-Remove)[^\n]{0,40}CLAUDECODE|\$env:CLAUDECODE\s*=", re.IGNORECASE)
INTERPRETER = re.compile(r"(?:^|[\s;&|(\"'])(?:python[0-9.]*|py|node|deno|bun|perl|ruby|php|pwsh|powershell)"
                         r"(?:\.exe)?(?=\s|$)", re.IGNORECASE)
INTERP_WRITES = re.compile(
    r"open\([^)]*,\s*(?:mode\s*=\s*)?['\"][wax+]|\.write\(|write_text|write_bytes|WriteAll|AppendAll|"
    r"appendFile|writeFile|createWriteStream|copyFile|copyfile|\brename|unlink|\bremove\(|rmtree|"
    r"shutil\.|os\.replace|Set-Content|Add-Content|Out-File|truncate", re.IGNORECASE)
_QUOTES = [re.compile(r"'([^'\n]{1,300})'"), re.compile(r"\"([^\"\n]{1,300})\""), re.compile(r"`([^`\n]{1,300})`")]

DEFAULT_CONFIG = {
    "scope_mode": "auto",         # auto (deny a subagent, warn the main session) | ask | deny | off
    "scope_always_allowed": [".specclaw/**", "specs/**", "**/*.lock", "package-lock.json"],
    "roles": {
        "proofline:reviewer": [".specclaw/**/review*.md", "specs/*/review*.md"],
        "proofline:test-engineer": [
            "tests/**", "**/tests/**", "**/*Tests/**", "**/*.Tests/**", "e2e/**", "**/e2e/**",
            "**/*.test.*", "**/*.spec.*", "**/test_*.py", "**/playwright.config.*",
            ".specclaw/**/verify-report.md", "specs/*/testplan.md", "specs/*/verify-report.md", "specs/*/visual/**",
        ],
        "proofline:architect": [".specclaw/**", "docs/**", "specs/*/proposal.md", "specs/*/tasks.md",
                                  "specs/*/design.md", "specs/*/split-*.md"],
        "proofline:task-critic": ["specs/*/task-critique.md"],
        "proofline:ux-critic": ["specs/*/ux-critique.md"],
        "proofline:user-tester": ["specs/*/user-test.md", "specs/*/user-test/**"],
        "proofline:designer": ["specs/*/mockup/**", ".taste-skill/**"],
        "proofline:release-docs": [".specclaw/**", "docs/**", "**/*.md", "CHANGELOG*", "README*"],
        "proofline:intake-analyst": [],
        "proofline:researcher": ["specs/*/research.md"],
    },
    "debug_log_input_keys": False,
    # main session (the orchestrator) while a full run is open: it routes and asks, it does not build
    "orchestrator_mode": "deny",  # deny | ask | off
    "orchestrator_writes": ["specs/**", "docs/**", ".specclaw/**", "**/*.md", ".taste-skill/**"],
}

AUDIT_MAX_BYTES = 2_000_000


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def glob_to_regex(pattern: str) -> re.Pattern:
    """Glob with `**` support: `**/` = zero or more dirs, `*` = no slash."""
    i, out = 0, ["^"]
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out.append(r"(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(r".*")
            i += 2
        elif c == "*":
            out.append(r"[^/]*")
            i += 1
        elif c == "?":
            out.append(r"[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    out.append("$")
    return re.compile("".join(out), re.IGNORECASE)


def matches_any(rel: str, patterns) -> bool:
    return any(glob_to_regex(p).match(rel) for p in patterns)


def is_secret(path: str) -> bool:
    name = os.path.basename(path.replace("\\", "/").rstrip("/"))
    if not name:
        return False
    if any(fnmatch.fnmatch(name.lower(), a.lower()) for a in SECRET_ALLOW):
        return False
    return any(fnmatch.fnmatch(name.lower(), g.lower()) for g in SECRET_GLOBS)


def rel_path(path: str, cwd: str) -> str:
    p = path.strip().strip('"').strip("'")
    if not p:
        return ""
    p = os.path.expanduser(p)
    if not os.path.isabs(p):
        p = os.path.join(cwd, p)
    try:
        r = os.path.relpath(os.path.abspath(p), os.path.abspath(cwd))
    except ValueError:  # different drive on Windows
        return os.path.abspath(p).replace("\\", "/")
    return r.replace("\\", "/")


def load_config(cwd: str) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    path = os.path.join(cwd, ".factory", "config.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if k == "roles" and isinstance(v, dict):
                cfg["roles"].update(v)
            else:
                cfg[k] = v
    except (OSError, ValueError):
        pass
    return effective_modes(cfg)


def effective_modes(cfg: dict) -> dict:
    """A stored "ask" that no person chose is the pre-1.8.1 init default: read it as today's default.
    A mode set with `factory.py guard-config` (guard_modes_chosen) is honoured as stored."""
    if not cfg.get("guard_modes_chosen"):
        for key in ("scope_mode", "orchestrator_mode"):
            if cfg.get(key) == "ask":
                cfg[key] = DEFAULT_CONFIG[key]
    return cfg


def audit(cwd: str, record: dict) -> None:
    d = os.path.join(cwd, ".factory")
    if not os.path.isdir(d):
        return  # only audit inside factory-enabled projects
    path = os.path.join(d, "audit.jsonl")
    try:
        if os.path.exists(path) and os.path.getsize(path) > AUDIT_MAX_BYTES:
            os.replace(path, path + ".1")
        record["ts"] = _dt.datetime.now().isoformat(timespec="seconds")
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except OSError:
        pass


def emit(decision: str, reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": "Proofline guard: " + reason,
        }
    }))


def warn(reason: str) -> None:
    """Allowed, but seen: no permission decision (normal permissions apply), a message for the person and
    context for the model."""
    print(json.dumps({
        "systemMessage": "Proofline guard: " + reason,
        "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "Proofline guard: " + reason},
    }))


# --------------------------------------------------------------------------
# shell parsing (best effort; false positives prefer safety)
# --------------------------------------------------------------------------

_REDIRECT = re.compile(r"(?<![0-9&])>>?\s*([^\s;&|<>]+)")
_PS_WRITE = re.compile(
    r"\b(?:Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item)\b[^|;]*?"
    r"(?:-(?:Path|FilePath|Destination|LiteralPath)\s+)?[\"']?([^\s\"';|]+\.[\w]+|[^\s\"';|]+/[^\s\"';|]+)",
    re.IGNORECASE,
)
_PS_DOTNET = re.compile(
    r"\[(?:System\.)?IO\.(?:File|Directory)\]::(?:Write|Append|Copy|Move|Delete|Replace|Create|OpenWrite|SetLast)"
    r"\w*\(\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
_SECRET_IN_CMD = re.compile(
    r"(?:^|[\s\"'/\\=@:<])(\.env(?:\.[\w.-]+)?|[\w.-]*\.pem|[\w.-]*\.key|id_rsa\w*|id_ed25519\w*|"
    r"\.credentials\.json|credentials\.json|secrets\.json|\.git-credentials|\.netrc|\.npmrc|\.pypirc)(?=$|[\s\"';|&)])",
    re.IGNORECASE,
)


_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
_NESTED_SHELL = re.compile(r"(?:^|[\s;&|(])(?:ba|z|da|k)?sh(?:\.exe)?\s+(?:-\w+\s+)*-c\b|\beval\b|\bcmd(?:\.exe)?\s+/c\b",
                           re.IGNORECASE)
_REDIR_TOKEN = re.compile(r"^\d*(?:>>?|<)&?\d*$")
_SED_SCRIPT_OPTS = ("-e", "-f", "--expression", "--file")


def strip_heredocs(cmd: str) -> str:
    """Drop here-document bodies: their text is data for the command, not shell syntax."""
    out, pos = [], 0
    for m in _HEREDOC.finditer(cmd):
        if m.start() < pos:
            continue
        nl = cmd.find("\n", m.end())
        if nl < 0:
            break
        end = re.search(rf"^\s*{re.escape(m.group(2))}\s*$", cmd[nl + 1:], re.MULTILINE)
        out.append(cmd[pos:nl + 1])
        pos = nl + 1 + (end.end() if end else len(cmd) - nl - 1)
    out.append(cmd[pos:])
    return "".join(out)


def _quote_spans(cmd: str) -> list[tuple[int, int]]:
    spans, q, start, i = [], None, 0, 0
    while i < len(cmd):
        c = cmd[i]
        if q:
            if c == "\\" and q == '"':
                i += 2
                continue
            if c == q:
                spans.append((start, i))
                q = None
        elif c in "'\"":
            q, start = c, i
        i += 1
    if q:
        spans.append((start, len(cmd) - 1))
    return spans


def mask_quotes(cmd: str) -> str:
    """The command with quoted text blanked (quote marks kept), so `>`, `;` and `|` inside a string are not syntax."""
    chars = list(cmd)
    for a, b in _quote_spans(cmd):
        for k in range(a + 1, b):
            if chars[k] != "\n":
                chars[k] = " "
    return "".join(chars)


def split_outside_quotes(cmd: str) -> list[str]:
    """Split on ; & | and newlines that are shell syntax, never on those inside quotes."""
    masked = mask_quotes(cmd)
    segs, start = [], 0
    for i, c in enumerate(masked):
        if c in ";&|\n":
            segs.append(cmd[start:i])
            start = i + 1
    segs.append(cmd[start:])
    return [s for s in segs if s.strip()]


def pathlike(t: str) -> bool:
    """Could this token name a file? Rejects fragments of code and shell syntax ('{', ')', 'stroke-width=').
    Tokens reach here already split by the shell's rules, so a space means a quoted file name."""
    t = (t or "").strip()
    if not t or t.startswith("-") or len(t) > 400 or not re.search(r"[A-Za-z0-9_]", t):
        return False
    if re.search(r"['\"`#<>]", t):
        return False
    return t[0] not in ")}]=" and t[-1] not in "({[=,"


def _redirect_targets(raw: str, masked: str) -> list[str]:
    out = []
    for m in re.finditer(r"(?<![0-9&<])>>?\s*", masked):
        start = m.end()
        if start >= len(raw):
            continue
        if raw[start] in "'\"":
            end = raw.find(raw[start], start + 1)
            t = raw[start + 1:end if end > 0 else len(raw)]
        else:
            t = re.match(r"[^\s;&|<>]*", raw[start:]).group(0)
        if t and t.lower() not in ("/dev/null", "nul", "$null") and not t.startswith("&"):
            out.append(t)
    return out


def _sed_files(toks: list[str]) -> list[str]:
    files, script_given, i = [], False, 1
    while i < len(toks):
        t = toks[i]
        if t in _SED_SCRIPT_OPTS:
            script_given, i = True, i + 2
            continue
        if t.startswith(("--expression=", "--file=")):
            script_given = True
        elif t.startswith("-") or t == "":
            pass  # options, and BSD's `sed -i '' ...` empty suffix
        elif not script_given:
            script_given = True  # the first non-option argument is the script
        else:
            files.append(t)
        i += 1
    return files


def shell_write_targets(cmd: str) -> list[str]:
    body = strip_heredocs(cmd)
    masked = mask_quotes(body)
    targets: list[str] = _redirect_targets(body, masked)
    if _NESTED_SHELL.search(masked):
        # `bash -c "echo x > f"`: the quoted text is a command too; read it the pre-1.8.1 way, best effort
        targets += [m.group(1).strip("'\"") for m in _REDIRECT.finditer(body)]
    for seg in split_outside_quotes(body):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        kept, skip = [], False
        for t in toks:  # redirections are read above; drop them and the file each one names
            if skip:
                skip = False
            elif _REDIR_TOKEN.match(t):
                skip = not re.search(r"[&\d]$", t)
            else:
                kept.append(t)
        toks = kept
        if not toks:
            continue
        head = os.path.basename(toks[0]).lower()
        args = [t for t in toks[1:] if not t.startswith("-")]
        if head == "tee":
            targets.extend(args)
        elif head in ("cp", "mv", "install") and len(args) >= 2:
            targets.append(args[-1])
        elif head == "sed" and any(t.startswith("-i") or t == "--in-place" for t in toks[1:]):
            targets.extend(_sed_files(toks))
        elif head in ("touch", "truncate"):
            targets.extend(args)
    for m in _PS_WRITE.finditer(cmd):
        targets.append(m.group(1))
    for m in _PS_DOTNET.finditer(cmd):
        targets.append(m.group(1))
    if INTERPRETER.search(cmd) and INTERP_WRITES.search(cmd):
        # an inline program that writes: every string literal that looks like a path is a possible target
        literals = [m.group(1) for q in _QUOTES for m in q.finditer(cmd)]  # each quote kind on its own: nesting
        for s in (x.strip() for x in literals):
            if s and " " not in s and "(" not in s and ("/" in s or "\\" in s or re.search(r"\.\w{1,8}$", s)) \
                    and not s.startswith(("http://", "https://")):
                targets.append(s)
    return [t for t in targets if pathlike(t)]


# --------------------------------------------------------------------------
# SpecClaw scope
# --------------------------------------------------------------------------

_TASK = re.compile(r"^\s*-\s*\[(.)\]\s*`?(T\d+)`?")
_FILES = re.compile(r"^\s+-\s*Files:\s*(.+)$")


def current_run(cwd: str) -> dict | None:
    try:
        with open(os.path.join(cwd, ".factory", "current_run"), "r", encoding="utf-8") as f:
            rid = f.read().strip()
        with open(os.path.join(cwd, ".factory", "runs", rid, "run.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def open_runs(cwd: str) -> list[dict]:
    """Every run that is not finished. A new intake switches current_run, but the old
    run's approved work must stay frozen (audit P7), so rules look at all of them."""
    out = []
    rdir = os.path.join(cwd, ".factory", "runs")
    try:
        names = os.listdir(rdir)
    except OSError:
        return out
    for name in names:
        try:
            with open(os.path.join(rdir, name, "run.json"), "r", encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError):
            continue
        if r.get("state") not in ("done", "abandoned"):
            out.append(r)
    return out


def in_progress_files(tasks_path: str) -> list[str]:
    allowed: list[str] = []
    current = None
    try:
        with open(tasks_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return allowed
    for line in lines:
        tm = _TASK.match(line)
        if tm:
            current = tm.group(1)
            continue
        fm = _FILES.match(line)
        if fm and current == "~":
            for part in re.split(r"[,;]", fm.group(1)):
                part = re.sub(r"\s*\(.*\)$", "", part.strip().strip("`").strip())
                if part:
                    allowed.append(part)
    return allowed


_PLAN_ID = re.compile(r"^(UT|IT|API|E2E|VIS|PBT)-\d+$")


def in_progress_test_files(change_dir: str, run: dict) -> list[str]:
    """The with-task test files the test plan gives to in-progress tasks: a developer writes those tests with the
    task (1.8.2). Red-phase tests are not listed here and stay frozen. Any problem reading the plan: nothing."""
    try:
        with open(os.path.join(change_dir, "tasks.md"), "r", encoding="utf-8") as f:
            doing = {m.group(2) for m in map(_TASK.match, f) if m and m.group(1) == "~"}
        if not doing:
            return []
        owner = run.get("test_owner") or {}
        out = []
        with open(os.path.join(change_dir, "testplan.md"), "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip().startswith("|"):
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < 7 or not _PLAN_ID.match(cells[0]) or cells[2].lower() != "with-task":
                    continue
                path = cells[6].strip("`").strip()
                if path and owner.get(cells[0], cells[4]) in doing and path not in out:
                    out.append(path)
        return out
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def active_scope(cwd: str):
    """Return (change_name, [allowed globs]) when a factory run (or a SpecClaw change)
    is building with at least one in-progress task; else (None, None)."""
    allowed, names = [], []
    for run in open_runs(cwd):
        if run.get("pipeline") == "full" and run.get("state") == "building" and run.get("change_dir"):
            mine = in_progress_files(os.path.join(cwd, run["change_dir"], "tasks.md"))
            if mine:
                mine += in_progress_test_files(os.path.join(cwd, run["change_dir"]), run)
            for tid, bon in (run.get("bestofn") or {}).items():  # each attempt writes only its own copy
                mine += [f"{WORKTREES}/{tid}-*/{f}" for f in bon.get("files", [])]
            if mine:
                allowed += mine
                names.append(run["change_dir"])
    if allowed:
        return ", ".join(names), allowed
    changes = os.path.join(cwd, ".specclaw", "changes")
    if not os.path.isdir(changes):
        return None, None
    for name in sorted(os.listdir(changes)):
        d = os.path.join(changes, name)
        st = os.path.join(d, "state.json")
        try:
            with open(st, "r", encoding="utf-8") as f:
                phase = json.load(f).get("phase")
        except (OSError, ValueError):
            continue
        if phase != "build":
            continue
        allowed: list[str] = []
        for fname in ("tasks.md", "change.md"):
            p = os.path.join(d, fname)
            if not os.path.exists(p):
                continue
            current = None
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    tm = _TASK.match(line)
                    if tm:
                        current = tm.group(1)
                        continue
                    fm = _FILES.match(line)
                    if fm and current == "~":
                        for part in re.split(r"[,;]", fm.group(1)):
                            part = part.strip().strip("`").strip()
                            part = re.sub(r"\s*\(.*\)$", "", part)
                            if part:
                                allowed.append(part)
        if allowed:
            return name, allowed
    return None, None


# --------------------------------------------------------------------------
# decision
# --------------------------------------------------------------------------

def factory_homes() -> list[str]:
    """Every folder that may hold the factory-wide lessons: both env names, the store and its pre-1.6 name."""
    base = os.path.join(os.path.expanduser("~"), ".claude")
    hs = [os.environ.get("PROOFLINE_HOME"), os.environ.get("FDE_FACTORY_HOME"),
          os.path.join(base, "proofline"), os.path.join(base, "fde-factory")]
    return [os.path.normcase(os.path.abspath(h)) for h in hs if h]


def in_factory_home(abs_path: str) -> bool:
    p = os.path.normcase(os.path.abspath(abs_path))
    return any(p == h or p.startswith(h + os.sep) for h in factory_homes())


def check_path_write(rel: str, cfg: dict, agent_type: str, cwd: str):
    """Return (decision, reason) or None for a write to `rel`."""
    if rel and in_factory_home(rel if os.path.isabs(rel) else os.path.join(cwd, rel)):
        return ("deny", "the factory-wide lesson store is written only by scripts/factory.py learn "
                        "(lessons need a human approval)")
    if not rel or rel.startswith("../") or os.path.isabs(rel):
        return None  # outside the project: not ours to govern (secrets still checked by caller)
    if rel == ".factory" or rel.startswith(".factory/"):
        return ("deny", ".factory/ is written only by scripts/factory.py (single state writer)")
    if matches_any(rel, GENERATED) and os.path.isdir(os.path.join(cwd, ".factory")):
        return ("deny", f"{rel} is rendered by factory.py from the run's records (answers, approvals, sign-offs, "
                        "each tied to a named person). Change the record: factory.py clarify ..., mockup reject|change or ui-review sign")
    if matches_any(rel, PROTECTED_CONFIG):
        return ("ask", f"{rel} can switch the guard off, add hooks or MCP servers, or run code on git events; "
                       "a person confirms changes to it")
    runs = open_runs(cwd)
    for run in runs:
        frozen = run.get("frozen") or []
        if frozen and matches_any(rel, frozen):
            return ("deny", f"{rel} is frozen in run {run.get('id')} (state '{run.get('state')}'); approved work "
                            f"is not edited; a human reopens it with factory.py reopen proposal|tests")
    roles = cfg.get("roles", {})
    if agent_type and agent_type in roles:
        if not matches_any(rel, roles[agent_type]):
            return ("deny", f"role {agent_type} may not write {rel}; allowed: {roles[agent_type] or 'nothing'}")
    omode = cfg.get("orchestrator_mode", "deny")
    if not agent_type and omode in ("ask", "deny"):
        active = [r for r in runs if r.get("pipeline") == "full" and r.get("state") in OPEN_STATES_GUARDED]
        if active and not matches_any(rel, cfg.get("orchestrator_writes", [])):
            return (omode, f"run {active[0].get('id')} is in '{active[0].get('state')}': the orchestrator routes "
                           f"work to agents and does not write {rel} itself; dispatch a developer task for it "
                           f"(the orchestrator writes specs, docs and markdown)")
    mode = cfg.get("scope_mode", "auto")
    if mode != "off":
        change, allowed = active_scope(cwd)
        if change and not matches_any(rel, allowed + cfg.get("scope_always_allowed", [])):
            where = (f"{rel} is outside the in-progress task scope of change {change} "
                     f"(Files: {', '.join(allowed)})")
            if mode in ("ask", "deny"):
                return mode, f"{where}. Declare it in tasks.md or get approval."
            if agent_type:  # auto: the agent gets the reason and changes course; nobody is interrupted
                return "deny", (f"{where}. Report back to the orchestrator, which adds the file to a task or "
                                "splits the task; do not work around this")
            return "warn", f"{where}. Allowed; declare it in tasks.md if it belongs to the change."
    return None


_SECRET_SAMPLES = [".env", ".env.local", ".env.production", "id_rsa", "server.pem", "tls.key", "secrets.json",
                   "credentials.json", ".git-credentials", ".npmrc"]


def glob_targets_secret(pattern: str) -> bool:
    base = pattern.replace("\\", "/").rstrip("/").split("/")[-1]
    for alt in re.split(r"[{},]", base) if "{" in base else [base]:
        alt = alt.strip()
        if not alt:
            continue
        if is_secret(alt) or any(fnmatch.fnmatch(s, alt) and is_secret(s) for s in _SECRET_SAMPLES
                                 if alt not in ("*", "*.*", "**")):
            return True
    return False


def human_gate_decision(cmd: str, agent_type: str):
    """R8: human gates go to the person; hand-fed test results never reach a gate."""
    if human_gate is None:
        if "factory.py" in cmd and re.search(r"\b(?:mock_approved|approved|done|abandoned|approve|reject|retire|"
                                             r"dismiss|reopen)\b|--(?:ack-flags|ack-late-entry|approver)\b", cmd):
            return ("deny" if agent_type else "ask"), "factory.py human gate (guard helper missing)", "R8"
        return None
    ops = human_gate.parse_ops(cmd)
    for op in ops:
        if op["results"]:
            return "deny", ("--results feeds a gate results that no test produced; gates run the tests "
                            "themselves (--results is for CI and the plugin's own test suite)"), "R8"
    for op in ops:
        if op["gate"]:
            who = op["by"] or "?"
            if agent_type:
                return "deny", (f"{op['gate']} is a human gate; a subagent ({agent_type}) never passes it. "
                                "Report back to the orchestrator, which asks the person"), "R8"
            return "ask", (f"HUMAN GATE {op['gate']} --by {who}. Allow only if you are {who} and you made this "
                           "decision yourself; the factory treats your click as the approval"), "R8"
    return None


def decide(data: dict):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    agent_type = data.get("agent_type") or ""
    cfg = load_config(cwd)

    if tool in SHELL_TOOLS:
        cmd = ti.get("command") or ""
        for rx, reason in DESTRUCTIVE:
            if rx.search(cmd):
                return "deny", f"blocked destructive command ({reason})", "R1"
        if ENV_TAMPER.search(cmd):
            return "deny", ("clearing or overriding CLAUDECODE hides a command from the human-gate check "
                            "(factory.py uses it to know the call came from Claude Code)"), "R8"
        r8 = human_gate_decision(cmd, agent_type)
        if r8:
            return r8
        if agent_type == BLACK_BOX and SHELL_READ.search(cmd):
            outside = [m.group(1) for m in PATHISH.finditer(cmd)
                       if not matches_any(rel_path(m.group(1), cwd), BLACK_BOX_READS)]
            if outside or not PATHISH.search(cmd):
                return "deny", (f"the user-tester tests the app as a user does and never reads the code "
                                f"({(outside or ['the project'])[0]}); read the spec, the mockup and your notes in "
                                "specs/"), "R11"
        sm = _SECRET_IN_CMD.search(cmd)
        if sm and not any(fnmatch.fnmatch(sm.group(1).lower(), a) for a in SECRET_ALLOW):
            return "deny", f"command touches secret file {sm.group(1)}", "R3"
        warned = None
        for target in shell_write_targets(cmd):
            rel = rel_path(target, cwd)
            res = check_path_write(rel, cfg, agent_type, cwd)
            if res and res[0] == "warn":
                warned = warned or ("warn", f"shell write: {res[1]}", "R4-6")
            elif res:
                return res[0], f"shell write: {res[1]}", "R4-6"
        for rx, reason in ASK:
            if rx.search(cmd):
                return "ask", reason, "R2"
        return warned

    if agent_type == BLACK_BOX and tool in READ_TOOLS:
        where = ti.get("file_path") or ti.get("path") or ""
        if not where or not matches_any(rel_path(where, cwd), BLACK_BOX_READS):
            return "deny", (f"the user-tester tests the app as a user does and never reads the code "
                            f"({where or 'the whole project'}); read the spec, the mockup and your notes in specs/"), "R11"
    if tool == "Grep" and ti.get("glob") and glob_targets_secret(ti["glob"]):
        return "deny", f"Grep with glob {ti['glob']!r} reads secret files; the factory never reads secrets", "R3"
    path = ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""
    if not path:
        return None
    if tool in READ_TOOLS | WRITE_TOOLS and is_secret(path):
        return "deny", f"{os.path.basename(path)} is a secret file; the factory never reads or writes secrets", "R3"
    if tool in WRITE_TOOLS:
        res = check_path_write(rel_path(path, cwd), cfg, agent_type, cwd)
        if res:
            return res[0], res[1], "R4-6"
    return None


def is_factory_project(cwd: str) -> bool:
    return os.path.isdir(os.path.join(cwd, ".factory"))


def loud(message: str) -> None:
    """Fail open, but never silently: the person sees the warning."""
    print(json.dumps({"systemMessage": "Proofline guard: " + message}))


def main() -> None:
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("hook input is not a JSON object")
    except Exception as exc:
        if is_factory_project(os.getcwd()):
            print(f"Proofline guard could not read its input ({exc}); blocking the call", file=sys.stderr)
            sys.exit(2)  # exit 2 blocks the tool call
        loud(f"could not read its input ({exc}); this call was not checked")
        sys.exit(0)
    cwd = data.get("cwd") or os.getcwd()
    tool = data.get("tool_name", "")
    try:
        result = decide(data)
    except Exception as exc:
        audit(cwd, {"event": "guard_error", "error": repr(exc), "tool": tool})
        if is_factory_project(cwd) and tool in WRITE_TOOLS | SHELL_TOOLS:
            emit("deny", f"internal error ({exc!r}); write and shell calls are blocked in a factory project until "
                         "the guard is fixed (see .factory/audit.jsonl)")
        else:
            loud(f"internal error ({exc!r}); this {tool} call was not checked")
        sys.exit(0)
    if load_config(cwd).get("debug_log_input_keys"):
        audit(cwd, {"event": "input_keys", "keys": sorted(data.keys()), "agent_type": data.get("agent_type")})
    if result:
        decision, reason, rule = result
        if rule == "R8" and decision == "ask" and human_gate is not None:
            try:  # the person will see this exact gate and name; factory.py checks this record
                for op in human_gate.parse_ops((data.get("tool_input") or {}).get("command") or ""):
                    if op["gate"]:
                        where = os.path.join(cwd, op["cwd"]) if op.get("cwd") else cwd
                        human_gate.record_ask(where, op["gate"], op["by"], data.get("session_id"))
            except OSError:
                pass
        audit(cwd, {
            "event": decision, "rule": rule, "tool": data.get("tool_name"),
            "agent_type": data.get("agent_type"), "session": data.get("session_id"),
            "reason": reason,
            "input": (data.get("tool_input") or {}).get("command") or (data.get("tool_input") or {}).get("file_path"),
        })
        if decision == "warn":
            warn(reason)
        else:
            emit(decision, reason)
    sys.exit(0)


if __name__ == "__main__":
    main()
