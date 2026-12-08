# Phase: Review and UI sign-off

Run mode of `/proofline:review`, and step 7 of the full `/proofline:factory` run. The run is at `verifying or review`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

4. **proofline:reviewer** (a different model from the builder) reviews **twice**, each time in a fresh
   context: pass 1 reads the diff in file order and writes `specs/<c>/review-pass-1.md`; pass 2 reads it in
   reverse order and writes `review-pass-2.md`. Then one more reviewer call merges them into
   `specs/<c>/review-report.md`, keeping only findings with a `file:line` that either pass found and
   dropping ones it cannot confirm. Any open P0 or P1 → `F set building --note "<finding ids>"` and one
   `F task add --fix <P1-n> --file <path> --acs <AC> --title "…"` per finding; a finding is closed only when
   its fix task is done. `F set pr_ready --evidence
   specs/<c>/review-report.md` refuses while a P0/P1 is open, the verdict asks for changes, or a pass is
   missing. When it passes it writes `specs/<c>/evidence.md`, the evidence pack: per AC the tasks and their
   commits, the tests and their results, the screens with fidelity and sign-off, and the quality gates.
5. **UI review.** `F ui-review page` writes `specs/<c>/ui-review.html`: per screen, the approved mockup and
   the built screen side by side at each width, the fidelity score, inspector and accessibility results, the
   UX critic's and user-tester's notes, the review points and the sign command. Publish it as an artifact with
   its images (`files`, the paths the command prints) and send the link. A named person compares each built
   screen with the approved mockup, using the review points. They sign
   per screen: `F ui-review sign SCR-1,SCR-2|all --by "<their name>"`, or `--not-ok --note "<what
   differs>"` (logged as an incident). Then ask which is right:
   - **the mockup** → `F set building` and a fix task for the screen (`phase-build.md` step 7);
   - **the built screen** (the person prefers what was built) → `F mockup accept-built SCR-n --by
     "<name>"`; **proofline:designer** updates only that screen of `mockup/index.html` from the built
     screenshots; `F mockup stamp`; publish to the same link; `F mockup accept-built SCR-n --url <link>`.
     The version goes up, no task is replayed, and the person signs the screen again.
   The factory never signs it. A signature goes stale when a task on its screen is done after it; the page
   marks it STALE and `done` refuses until it is signed again. When every screen is signed, the Playwright
   screenshot baselines (`*-snapshots/`) are frozen.
