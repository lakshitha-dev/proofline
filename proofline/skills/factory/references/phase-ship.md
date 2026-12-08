# Phase: Hand-off

Run mode of `/proofline:ship`, and step 7 of the full `/proofline:factory` run. The run is at `review or pr_ready`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

6. **proofline:release-docs** writes the PR body with `specs/<c>/evidence.md` in it. `F report` for the
   cost table. Ask the human before any push, PR or deploy; never merge. Once they have opened or merged it:
   `F set done --by "<their name>" --note "<PR URL>"`. It refuses while a screen is unsigned. Then
   `F scorecard` and tell the human, in one line each, how this run compares with the earlier ones (first-try
   rate, escalations, rework, coverage, mutation, accessibility, fidelity, cost per AC).
