# Phase: Clarify

Run mode of `/proofline:clarify`, and step 1b of the full `/proofline:factory` run. The run is at `intake`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

Ported from SpecClaw: every question gets a permanent id, every answer a named person, and nothing moves on
while a blocking question is open. `factory.py` is the only writer of the record and of the three files it
renders into the change folder: `clarifications.md` (every question), `decisions.md` (what was decided, by
whom, when) and `options-pack.md` (the client-readable decision paper: blocking questions only, options,
our recommendation). The guard denies hand edits to all three.
1. Save the analyst's `clarify` block to `specs/<c>/clarify-draft.json` and run
   `F clarify draft --from specs/<c>/clarify-draft.json`. On a refusal (an unjudged bank question, a question
   with no default), send the reasons back to the analyst once and re-draft.
   Project decisions a named person made in an earlier run carry over and are not asked again.
2. `F clarify show --open`. Ask the human the blocking questions with AskUserQuestion (up to 4 per call,
   blocking first; use each question's options, recommended one first). When the decision belongs to
   someone else (a client), publish `options-pack.md` as a page for them and wait for their choice.
3. Record the answers in one command: `F clarify answer SQ-001="<answer>" CQ-002=default … --by "<name of
   the person who decided>"`. The guard shows the person a permission prompt; it is their approval. Never
   answer for them, never write "the client" or a company as the decider. `--change` records a new decision
   over an old one (the old one stays in the history). A question that no longer matters:
   `F clarify withdraw CQ-003 --reason "…" --by "<name>"`.
4. `F set clarified`. It refuses while any blocking or agent-raised question is open. Non-blocking open
   questions go ahead on their labelled default.
5. **Ask, don't guess, at every stage.** The researcher, architect and designer return `open_questions`
   instead of assuming (triggers T1–T7, `references/clarify-triggers.md`). Save them to a JSON file and run
   `F clarify raise --from <file>`; hand the new PQ ids back to the agent that raised them. An open PQ blocks
   the mockup approval, so ask the human at the next gate.

Simple pipeline: follow `references/lanes.md` for the lane (unchanged from before).
