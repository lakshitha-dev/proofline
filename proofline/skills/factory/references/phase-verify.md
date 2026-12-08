# Phase: Verify

Run mode of `/proofline:verify`, and step 7 of the full `/proofline:factory` run. The run is at `building (every task done) or verifying`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

1. `F set verifying`. Once per project: `F ui-config --url http://localhost:<port> --route SCR-1=/path …
   [--storage-state e2e/.auth/user.json]`. Start the app, then `F ui-check`: the script opens the approved
   mockup and each built screen at 1440, 768 and 390 (`scripts/fidelity.mjs`, Edge, no npm), scores how
   closely they match (text, actions, layout; floor 0.8) and runs the taste inspector on the built screens
   (0 FAIL). A failure lists what is missing or moved: back to building. Then, in one message:
   - **proofline:test-engineer** (phase verify) runs everything, including Playwright E2E with axe scans,
     and writes `verify-report.md`;
   - **proofline:user-tester** uses the running app as each role (it never sees the code; the guard
     denies it) and writes `user-test.md`. Its P0/P1 findings go back to building as fix tasks (at most 3
     rounds). Also dispatch it after each wave that adds UI, so problems surface early;
   - **proofline:ux-critic** reads the screenshots and writes advisory `ux-critique.md` notes.
2. FAIL → `F set building --note "<what failed>"` (at most 3 loops; the script enforces it), then one fix
   task per failure: `F task add --fix <AC-n or finding> --file <path> --acs AC-n --title "…"`
   (`phase-build.md` step 7). A screen that cannot be built as drawn is a conflict, not a fix
   (`phase-build.md` step 6).
3. PASS → `F set review --evidence specs/<c>/verify-report.md`. The script re-runs the tests (3 times,
   for flakiness): every planned test must pass and every task must be done. Then the **quality gate**:
   coverage of the changed lines, mutation score on the changed files, SARIF scans with no high finding,
   and a revert check (in a throwaway worktree, the last leaf tasks' commits are reverted and their tests
   must fail again). A refusal lists surviving mutants or tests that prove nothing: ask the human to
   `F reopen tests`, dispatch **proofline:test-engineer** (phase strengthen) to add tests that kill them,
   then `F set review` again.
