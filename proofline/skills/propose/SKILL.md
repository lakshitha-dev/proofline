---
name: propose
description: Proofline propose phase: a proposal (FRs, Given/When/Then ACs, edge cases, screens) and a clickable HTML mockup built with the bundled design-taste skill. On an open run it runs the factory's gate-1 step; with no run it drafts a proposal and mockup for any brief and publishes the mockup, with no approval gate. Use when the user says /proofline:propose or wants a mockup for a brief.
argument-hint: "<brief text> | <path to brief>"
---

# Proofline: propose

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase propose` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-propose.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: follow *Standalone* below on the brief the person gave.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

1. Dispatch **proofline:architect** to write `specs/adhoc-<slug>/proposal.md` from the brief (and
   `research.md` or `questions.md` in that folder, if present). Then `C proposal specs/adhoc-<slug>/proposal.md`
   and send any errors back once.
2. Dispatch **proofline:designer** with the proposal's screen list. It writes `specs/adhoc-<slug>/mockup/`
   (`tokens.json`, `index.html`, `brief.md`) and inspects it until `mockup/inspect/report.json` has 0 FAIL.
3. Load the `artifact-design` skill once and publish `specs/adhoc-<slug>/mockup/index.html` as an artifact.
   When the person asks for changes, write them as items in `specs/adhoc-<slug>/mockup/notes.md` (`FB-n`, the
   screen, what to change), dispatch the designer in revise mode (it edits the same `index.html` in place
   and answers each item in `brief.md`), and publish the same file again: the link stays the same. There is
   no gate here; in a run the same loop is recorded by `F mockup reject`.
4. Show the person the ACs as a short list, the screens and the link. Say plainly that this is a draft: nothing
   is approved until it goes through a run (`/proofline:factory`), where approval is a recorded human gate.
