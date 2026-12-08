---
name: tests
description: Proofline tests phase: tests written from acceptance criteria - unit, integration, API and Playwright E2E. On an open run at tasks_ready it writes the red tests and test plan; with no run it writes tests for existing code, linted by the factory's test lint and run by the project's runner. Use when the user says /proofline:tests or asks for tests for existing code.
argument-hint: "<path to code or feature> [<path to spec>]"
---

# Proofline: tests

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase tests` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-tests.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: follow *Standalone* below on the code the person named.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

1. Find the behaviour to test: the person's description, a spec or proposal if one exists, and
   the code itself. Write the cases you will cover into `specs/adhoc-<slug>/testplan.md` (one row per behaviour:
   level, test id, what it proves).
2. Dispatch **proofline:test-engineer** with that plan. It writes tests only in the project's test folders and
   never edits application code (the guard denies it).
3. `python "${CLAUDE_PLUGIN_ROOT}/scripts/quality.py" testlint <the new test files>`: no test without an
   assertion, no constant asserts, no fixed sleeps, no `.only`/`.skip`. Send failures back once.
4. Run the project's test command. Existing code should pass its new tests; report any that fail as possible
   bugs, with the test name and the failure, and do not change the code.
