---
name: plan
description: Proofline plan phase: split approved work into atomic tasks (one behaviour in one non-test file, at most 60 changed lines, joined by Provides/Uses contracts) and have a fresh task critic review them. On an open run at mock_approved it runs the factory's task step; with no run it plans any spec, proposal or issue into specs/adhoc-<slug>/tasks.md. Use when the user says /proofline:plan.
argument-hint: "<path to spec or proposal> | #<issue>"
---

# Proofline: plan

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase plan` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-plan.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: follow *Standalone* below on the spec, proposal or issue the person gave.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

1. If the input is not already a proposal with numbered ACs, copy its requirements into
   `specs/adhoc-<slug>/proposal.md` through **proofline:architect** first, and run `C proposal` on it.
2. Dispatch **proofline:architect** to write `specs/adhoc-<slug>/tasks.md` by
   `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/atomic-tasks.md`.
3. Dispatch **proofline:task-critic** (fresh context) to write `specs/adhoc-<slug>/task-critique.md`. A P0 goes
   back to the architect, then the critic runs again.
4. `C tasks specs/adhoc-<slug>/tasks.md --proposal specs/adhoc-<slug>/proposal.md` and
   `C critique specs/adhoc-<slug>/task-critique.md --tasks specs/adhoc-<slug>/tasks.md` decide. Report the
   task count, the waves and any errors the scripts print.
