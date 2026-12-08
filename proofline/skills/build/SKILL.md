---
name: build
description: Proofline build phase: build an open run's atomic tasks wave by wave from their context packs, with one commit per task and the escalation ladder. Run mode only: it needs a run at tests_red or building. Use when the user says /proofline:build.
argument-hint: ""
---

# Proofline: build

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase build` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-build.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: say that building only happens inside a run, because it needs approved tasks and frozen red tests to be judged against, and suggest `/proofline:factory <requirement>`.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

Build has no standalone mode. A build is judged against approved tasks and frozen red tests;
without a run there is nothing to judge it against. Start one with `/proofline:factory <requirement>` (small
changes take the simple pipeline), or use `/proofline:plan` and `/proofline:tests` first to see the work.
