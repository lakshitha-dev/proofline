# Phase: Build

Run mode of `/proofline:build`, and step 6 of the full `/proofline:factory` run. The run is at `tests_red or building`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

`F set building`. Configure the smoke check once if the project has none:
`F smoke-config --cmd "<build or start command>" [--url http://localhost:<port>/health]`.
For each wave from `F status` (`waves`):
1. From wave 2 on, `F checkpoint` first: the app builds and starts (smoke), and every test of the tasks
   done so far still passes with no regression. Later waves start only after a passing checkpoint.
2. `F task start <T>` for each task in the wave. It refuses tasks whose dependencies are not done and writes
   the task's **context pack** (`specs/<c>/packs/<T>.md`): its file, ACs, tests, contracts with snippets of
   what it uses, the screen to match, library notes and approved lessons.
3. Dispatch one **proofline:developer** per task, in one message so they run in parallel. Give each only
   its pack path. A pack-only context is the point: the developer does not read the whole spec.
4. When the wave's developers have all reported: `F task done <T>` for each task. Running it while another
   developer is still editing can break the shared build; the script then refuses without a ladder step and
   you run it again once they have finished. The script runs the task's own unit, integration and
   property tests (only its test files and ids), or `check_cmd` for a task with no tests. Browser tests (api, e2e,
   visual) are listed as `deferred` and run at the next `F checkpoint`, which boots the app once for every
   done task. A developer may run its own browser tests with the project's command before reporting done. When
   a deferred test fails at the checkpoint, the script sets that task back to in progress and adds a failed
   attempt to its ladder: dispatch the developer again with `F task retry <T>`. The script also lints the
   task's `with-task` tests, checks the line budget (60 changed lines) and that every `Provides` exists, then
   commits the task (one commit per task on the run branch) and freezes its `with-task` tests. A refusal is a failed attempt and climbs the **escalation ladder**, which the script
   enforces:
   - 1 failure → `F task retry <T>` (a fresh pack with the failure in it) → re-dispatch the developer.
   - 2 failures → either the architect splits it into smaller tasks (`specs/<c>/split-<T>.md`, each new task
     with a `Tests:` line taking over some of the old task's tests) and `F task split <T> --from <file>`;
     or **best-of-N**: `F task bestofn <T> prepare` (3 git worktrees), dispatch 3 developers in one message,
     each editing only its own `.worktrees/<T>-<n>/…` copy, optionally score them with the reviewer, then
     `F task bestofn <T> pick [--scores 1=0.8,2=0.3]` and `F task done <T>`.
   - after that → ask the human; they decide and run `F task reset <T> --by "<name>" --reason "…"`, or
     `F task fail <T>`.
5. A done task that turns out wrong: the human can undo its commit with
   `F task rollback <T> --by "<name>" --reason "…"` (only while no later task builds on it).
6. **The screen cannot be built as drawn.** A developer that reports `blocked_reason: "mockup_infeasible"`
   (with `screen` and `detail`) is not a failed attempt. Record it: `F mockup conflict --screen SCR-n --task
   <T> --note "<the developer's detail>"`, and ask the person which way to go:
   - change the mockup for that screen: `F mockup change --by "<name>" --screen SCR-n --text "…"` (the
     run goes back to `proposed`; only the changed screen's tasks are replayed after approval);
   - accept a deviation: `F mockup deviation SCR-n --by "<name>" --note "<how it may differ, and why>"`
     (fidelity on that screen is reported, not enforced, and the deviation shows on the UI review);
   - keep the mockup: `F mockup conflict --screen SCR-n --keep --by "<name>"`, then `F task retry <T>`.
   `set verifying` waits until every conflict is decided.
7. **Fix tasks.** When verify, review, the user-tester or the UI review sends the run back to building with
   a finding, add a task for it instead of editing outside a task: `F task add --fix <finding id, e.g. P1-2
   or AC-3> --file <path> --acs AC-3 --title "<what it fixes>" [--test <test id>]`. It is appended to
   `tasks.md` under *Wave fix* and built like any task (pack, one file, 60 lines, one commit).
   `set verifying` refuses while a fix task is open.
8. **The person changes their mind about the mockup mid-build.** `F mockup change --by "<name>" --screen
   SCR-n --text "…"` works from `mock_approved` to `pr_ready`. It does not use a build loop; it unfreezes
   only the proposal, research and mockup, and keeps the UI sign-offs of screens that do not change. Then
   follow `phase-propose.md` from step 4 (revise, stamp, same link, approve).
