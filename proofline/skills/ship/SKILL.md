---
name: ship
description: Proofline ship phase: prepare the hand-off - docs, changelog, a PR body with the spec-to-test trail, the cost report and the evidence pack - and ask before any push or PR, never merging. On an open run it runs the factory's hand-off step; with no run it prepares a PR body for the current branch. Use when the user says /proofline:ship.
argument-hint: "[<branch>]"
---

# Proofline: ship

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase ship` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-ship.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: follow *Standalone* below on the current branch.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

1. Dispatch **proofline:release-docs** with the branch diff (`git diff <base>...HEAD`) and any
   `specs/adhoc-*/review-report.md` or `verify-report.md` for this work. It writes
   `specs/adhoc-<slug>/pr-body.md` and updates docs, README and changelog where the change needs it.
2. Show the person the PR body path and the changed docs. Ask before any push, PR or deploy; never merge.
