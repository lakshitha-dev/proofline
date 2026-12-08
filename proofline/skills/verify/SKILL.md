---
name: verify
description: Proofline verify phase: run every test and the configured quality gates, use the app as a person would, and write a verify report. On an open run it runs the factory's verify step (ui-check, user test, quality gate); with no run it verifies the current branch and writes specs/adhoc-<slug>/verify-report.md. Use when the user says /proofline:verify or asks whether a branch is ready.
argument-hint: "[<branch>]"
---

# Proofline: verify

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase verify` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-verify.md` and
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

1. Find the test commands: `.factory/config.json` `test_commands` if the factory is enabled here,
   otherwise the project's own (`package.json` scripts, `dotnet test`, `pytest`).
2. Dispatch **proofline:test-engineer** (phase verify) with the branch, the commands and the output path
   `specs/adhoc-<slug>/verify-report.md`. It runs everything, including Playwright E2E with axe scans if the
   project has them, and records each result.
3. If the app has a UI and can be started, dispatch **proofline:user-tester** to use it against the person's
   stated goals; it writes `specs/adhoc-<slug>/user-test.md` and never reads the code.
4. Report PASS or FAIL with the failing tests by name. A standalone verify is advice: it does not mark anything
   as verified.
