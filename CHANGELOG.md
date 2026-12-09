# Changelog

## 1.9.1 (9 December 2026)

**Setup work in one task, and the figures to decide task size.** The plan was to raise the 60-line limit to
about 100. Measured on the pilot build (102 tasks, median 30 changed lines), that would have merged 3 tasks:
tasks are small because of the one-file rule, not the line limit. What did cost task cycles for nothing was
setup work: 11 `config` and `docs` tasks of one to three lines each, such as create a project, add it to the
solution, reference it.

- **A setup task may list several files.** A `config`, `setup`, `scaffold` or `docs` task may list up to four
  non-test files (`"task_limits": {"setup_files": 4}`; `1` restores the old rule). These tasks have no tests,
  so no test's accuracy depends on their size. With more than one file the task is under the line budget
  like any other, so it cannot carry untested code at length.
- **The plan check points at one-file setup tasks.** Three or more of them in a plan is a warning at
  `set tasks_ready`, naming them.
- **The scorecard shows first-try rate by task size** (1-30, 31-60 and over 60 changed lines), run by run.
- **Unchanged:** one file and 60 lines for code tasks (`domain`, `api`, `ui`, `integration`, `impl`). In the
  pilot, tasks failed at least once in 5 of 51 (1-30 lines), 8 of 35 (31-45) and 2 of 15 (46-60): too few to
  say that a bigger task fails more, or that it does not. The limit should change only on the figures of a
  second run, which the scorecard now gives.

**Updating to 1.9.1:** run `/plugin marketplace update proofline`, then restart Claude Code. Nothing to change
in a project.

## 1.9.0 (9 December 2026)

**Proof early: the path exists first, and tests are mapped where they can pass.** In the pilot build the API
and the screen first existed in waves 9 and 10 of 11. About 112 tests were mapped to tasks where they could
not pass, 59 browser tests waited for one task, and the wiring bugs and the defects in the frozen tests
showed only at the end: two reopens of the tests by a person and 138 minutes of rework after verify.

- **Path first (rule 11 of the atomic tasks).**
  - When a change has an endpoint or a screen, the first waves make the path exist with nothing behind it: a
    small `api` task registers the route with a typed placeholder answer, and a small `ui` task mounts the
    screen shell. Later tasks fill in one behaviour each.
  - `set tasks_ready` refuses a plan of four waves or more whose first route or first `ui` task comes after
    the first third of the waves. The message gives the numbers: "the first route (POST /leave, T58) is in
    wave 9 of 11; make the path exist by wave 4".
  - When a change cannot have an early path, a person accepts the plan with a reason:
    `set tasks_ready --ack-late-entry --by <name> --reason "<why>"`. It is a human gate, recorded in the run,
    the journal and the evidence pack.
- **A test is mapped to a task that can reach what it tests.** `set tests_red` refuses an `api` test whose
  task neither provides a route nor depends on one, and a browser test whose task is not a `ui` task and
  depends on none. It warns when one task holds more than half of the API and browser tests.
- **Locators are counted in the approved mockup before the tests are frozen.**
  - `set tests_red` reads each page-level locator with fixed text from the red browser tests
    (`page.getByRole`, `getByLabel`, `getByText`, `getByPlaceholder`, `getByTestId`, `getByTitle`,
    `getByAltText`) and counts its visible matches in every state of the mockup, with the project's own
    Playwright. The result is saved as `specs/<run>/locator-check.json` and summarised in the evidence pack.
  - A locator that matches more than once, or nowhere, is a warning in the gate's output.
    `"locator_check": "refuse"` in `.factory/config.json` makes a double match stop the gate; `"off"` skips
    the check. A line can be waived with `// locator-ok: <reason>`, which the evidence pack lists.
  - A check that could not run (no Playwright in the project, no browser, no Node) says so in the output,
    the journal and the file, and the gate goes on.
- **Unchanged:** task size (one file, 60 lines), the task critic, the red-test freeze, and every other gate.

**Updating to 1.9.0:** run `/plugin marketplace update proofline`, then restart Claude Code.
- A run that is already past `tasks_ready` is not judged again for a late path.
- `"task_limits": {"entry_by_third": 0}` in `.factory/config.json` turns the path check off for a project.

**Known limits of the locator check** (it is new, and reports rather than refuses by default):
- It reads only calls on `page`. A locator behind a helper or a page object (`panel(page).getByText(...)`),
  stored in a variable, chained, or built from a variable is counted as "not checked".
- It can only see what the mockup shows. On the pilot's original red tests it checked 19 locators and found
  none ambiguous; the two locator defects of that run were one helper-scoped locator and one that matched a
  second element only in the built app. So this check would not have prevented those two. What moves their
  discovery forward is the early path: the browser tests run from the first waves, not the last.

## 1.8.2 (8 December 2026)

**Faster builds: a check runs when it can tell you something.** In the pilot build, tests took at least 38% of
the build time: every finished task ran the whole suite, and every checkpoint ran tests of tasks not built yet.
No check is removed: every mapped test still has to be in a report and pass, at the task, at the checkpoint
and at verify.

- **A finished task runs its own tests.**
  - The presets (`dotnet`, `playwright`, `vitest`, `jest`, `pytest`) now select tests by id at `task done`.
  - A command can carry `select` and `skip` argument templates (`tests-config --select`, `--skip`) with
    `{ids_re}`, `{not_ids_re}`, `{ids_dotnet}` or `{ids_k}`.
  - A selection may run more tests than asked, never fewer. A command without one runs whole, as before.
- **Cheaper checkpoints.**
  - A command waits for the checkpoint only when every one of its levels needs a running app. A unit command
    that also lists `api` now runs at task time.
  - Tests of tasks not built yet are left out where the runner can exclude by exact id (Playwright, vitest,
    jest). Tests with no id still run, so a regression in old code is still caught.
  - The same command listed twice runs once.
  - Fix tasks found together share one wave, and so one checkpoint.
- **No refusals for the factory's own reasons.**
  - The scope guard lets a developer write the `with-task` test files the test plan gives its task.
  - The test plan check refuses a `with-task` test file shared by two tasks. Such a file is frozen when the
    first task is done, which blocked the second task in the middle of the build; now it is caught in the plan.
  - Up to 10% over the line budget is a warning in the run history; more is refused
    (`"task_limits": {"lines_tolerance": 10}`; `0` restores the old rule).
  - When the build writes no test report while other tasks are still in progress, `task done` is refused
    without a ladder step: run it again when they have finished.
- **`doctor`** warns about a duplicate test command and about a task-time command that runs whole.
- **Unchanged:** planning, the task critic, the red-test freeze, and every gate.

**Updating to 1.8.2:** run `/plugin marketplace update proofline`, then restart Claude Code.
- Test commands recorded before 1.8.2 have no selection and still run whole. Between runs, record them again
  with `factory.py tests-config --preset <name>`; `factory.py doctor` lists the ones that need it.
- A duplicate command added to work around the old `api` rule can be removed.

## 1.8.1 (7 December 2026)

**Fewer prompts: the guard asks only for your decisions.** A factory run is meant to go on by itself between
human gates. In the 1.8.0 trial run, 28 of the 37 permission prompts were policy checks, not decisions.

- **Who is asked.** A permission prompt now appears only for:
  - human gates (R8);
  - push, PR and deploy (R2);
  - changes to Claude Code settings, `.mcp.json` and git hooks (R9);
  - a mode a person chose with `guard-config`.
- **Out of task scope** (`scope_mode`, new default `auto`):
  - a subagent's write outside its task's `Files:` is **denied**, and the agent is told to report back so the
    orchestrator adds or splits a task;
  - the main session's write is **allowed with a visible warning**, and audited as `warn`.
- **The orchestrator writing code during a run** (`orchestrator_mode`, default `deny`) is denied with the
  reason: dispatch a developer task.
- **Shell parsing.**
  - The guard splits commands only on `;`, `&` and `|` outside quotes.
  - It ignores `>` inside quoted text and here-documents.
  - It reads `sed -i` files after the script (`-e`, `-f`, BSD `-i ''`).
  - It drops tokens that cannot be file names.
  - Fixed: a sed expression (`s#'@/components/ui'#…`) and HTML or JavaScript text (`Sign`, `{`, `)`,
    `stroke-width=`) were treated as files.
  - `bash -c "…"` and `sh -c` are still read inside the quotes.
- **`factory.py guard-config`:**
  - `--show` prints the modes in effect;
  - `--scope-mode auto|ask|deny|off` and `--orchestrator-mode deny|ask|off` change them. Changing them is a
    human gate (`--by`).
  - `doctor` prints the modes.
- **The tracker reminder hook** runs only after Bash, PowerShell and agent calls, not after every tool call.
- **Unchanged:** destructive commands, secrets, the `.factory/` single writer, frozen files, role write
  limits, human gates, and the user-tester's black box.

**Updating to 1.8.1:** run `/plugin marketplace update proofline`, then restart Claude Code.
- Projects set up before 1.8.1 hold `"scope_mode": "ask"` from init. It is read as the new default unless you
  choose it again with `factory.py guard-config --scope-mode ask --by <you>`.

## 1.8.0 (7 December 2026)

**The Proofline Tracker.** Every project has one live page at one link, from setup to the last run. It replaces
Mission Control.

- **One page per project:** `.factory/tracker.html`, built by the new `scripts/tracker.py`.
  - The project home shows setup (the doctor results and the approver), every run, totals, standalone work,
    recent activity, and what needs you, each item with its exact command.
  - Each run opens a full view:
    - a progress line with the gates;
    - KPIs;
    - tabs for Timeline (each phase's time and cost), Agents (model, tokens, cost, task and result for each
      agent, plus running agents with a ticking timer), Build (the waves), Quality, What happened (the
      journal, with filter chips and search), Control (gates, guard decisions by role, questions and lessons)
      and Traceability.
  - Branded "Proof green on ink", dark first with a light mode, IBM Plex Sans and JetBrains Mono.
  - Self-contained: it opens offline.
- **Live while you watch:**
  - `factory.py` rewrites the page after every command that changes something. The SubagentStart and ledger
    hooks rewrite it when an agent starts and stops. It is only written when something changed.
  - A new PostToolUse hook, `hooks/tracker_nudge.py`, reminds the orchestrator once per change to republish
    the file with `publish_files`. The bytes go from disk, not through the model.
  - Open pages switch to the new version on their own and keep their tab, filters and scroll.
- **The journal:**
  - `factory.py note --kind issue|accuracy|win|note --text "…"` and `note --agent <role> --task "…" --result
    "…"` append to `runs/<id>/journal.jsonl`, or to `.factory/journal.jsonl` with no run.
  - factory.py adds refused gates and incidents as issues, passed human gates as wins, and lane and pipeline
    changes as notes, by itself.
  - Text over 600 characters, empty text and secret-looking text are refused. Injection-looking text is kept
    and flagged.
- **Setup publishes the tracker:** `/proofline:setup` step 5 runs `F tracker`, publishes it, then
  `F tracker --url <link> --slug <slug>`. The factory skill's new *Tracker (always live)* section replaces
  *Mission Control*. Phase skills journal agent results in a run, and standalone work at project level.
- **Retired:** `specs/<c>/mission.html` is no longer written. `F mission` is an alias of `F tracker`.
- **Fix: `scorecard` crashed before a proposal existed.** `report.trace` read `proposal.md`, `tasks.md` and
  `testplan.md` with a reader that raises on a missing file. It now reads them as empty, which also removes
  the "tasks.md missing" warning at early gates.
- **Tests:** new `tests/test_tracker.py` and `tests/test_journal.py`, plus guard, report, phases and factory
  tests. **Evals:** guard cases G66–G70.

**Fast, honest task checks.** Found in a real run: one task's check took 61 minutes, a test run that timed out
was judged on an old report, and every task, even one with no tests, booted the app for the browser tests.

- **A timeout stops the whole test run and fails it.** A test command runs in its own process group; on timeout
  the tree is killed (`taskkill /T` on Windows), so a test server cannot hold the run open. The run returns
  within the timeout plus 15 seconds, and a timed-out command is never evidence.
- **Old reports are refused.** A report at a fixed path (for example `reports/e2e.junit.xml`) is moved aside
  before the command runs, and a report the run did not write is listed as stale and refused.
- **Task done runs only the task's own fast tests.** Unit, integration and property commands run on the
  task's test files (`{files}`, `{ids}`). Browser commands (api, e2e, visual) wait for the wave checkpoint,
  which boots the app once for every done task. A command's `"when": "task"` keeps it at task done. The JSON
  says `tests_run`, `deferred` and `seconds`.
- **A task with no tests runs `check_cmd`** (a typecheck or build) instead of the whole suite:
  `tests-config --check-cmd "<command>"`. It may be added after the tests are frozen, because it only raises
  the bar; clearing it then is refused.
- **The checkpoint reopens the task it caught.** A deferred test that fails at the checkpoint sets its task
  back to in progress, adds a failed attempt to its ladder (`how: "checkpoint"`) and writes an incident and a
  journal issue. A command that times out or writes no report reopens nothing; the checkpoint stays failed.
  The checkpoint records its time and its slowest command.
- **One test run at a time on the machine.** A lock under the factory home makes a second project's run wait
  (it says whose run it waits for). A dead or expired holder is taken over. `doctor` shows a live lock.
  `PROOFLINE_TEST_LOCK=off` turns it off.
- **`{port}`** fills a free port, also set as `$PROOFLINE_PORT`, for runners that start their own server.
- **The harness is committed with the red tests** (`playwright.config.*`, `vitest.config.*`,
  `jest.config.*`, `pytest.ini`, `conftest.py`, the test support folders, `package.json` and the lockfile). A
  later edit shows as scope drift.
- **Quieter scope warnings:** `.taste-skill/`, `.worktrees/` and a root `reports/` folder are no longer drift.
- **The tracker's Build tab** shows the last checkpoint (result, time, slowest command, reopened tasks) and
  marks a done task whose browser tests wait for the checkpoint as "proven at the checkpoint".
- **Setup** offers `check_cmd` and the smoke command.
- **Tests:** new `tests/test_runner.py`, plus build, tracker and setup tests. **Evals:** checks C54–C62.

**Updating to 1.8.0:** run `/plugin marketplace update proofline`, then restart Claude Code. Existing
`test_commands` keep working; add `{files}` to a command to run only the selected tests.

## 1.7.1 (3 December 2026)

- **Research uses Context7 and the web only.** Microsoft Learn is removed from the researcher's tools, the research phase, `doctor` and the README. Microsoft libraries come from Context7, and service limits and settings from the cited learn.microsoft.com page through web fetch.
- **Docs:** `docs/architecture.html` is synced with the published page: the living mockup section, Claude artifacts (where the mockup, UI review and Mission Control are published) in place of Vercel, which the plugin never used, and no Microsoft Learn.
- **Architecture diagrams match 1.7.** The page shows all 11 agents and the scripts as the state writer, the record keepers (clarify, signoff, feedback), the judges and learn.py. The README diagrams add the record keepers, live docs, Claude artifacts, mockup snapshots, the same-link revision loop, fix tasks and a mockup change after approval.

## 1.7.0 (3 December 2026)

**The living mockup.** A requirement now has one mockup and one link, from the first draft to the signed UI, and the factory has a recorded path for each way the mockup changes during a run.

- **One link, updated in place.** The designer edits `mockup/index.html` and the orchestrator publishes that file to the same link every time. `set proposed` no longer needs a `v<N>.html` copy (an old copy that differs is refused); it keeps a private snapshot of each version in `.factory/runs/<id>/mockup/v<N>/`, records the link on the first publish and warns if a later one differs.
- **Feedback is recorded.** New `scripts/feedback.py`. `factory.py mockup reject --by --screen --text` (a human gate) records items FB-n in `feedback.json`, rendered to `specs/<c>/feedback.md`, which the guard protects. Screens with no item are recorded as OK in that version.
- **The revision gate.** On republish every open item needs `ADDRESSES: FB-n | …` or `DECLINED: FB-n | …` in `brief.md`; an addressed screen must have changed; a screen that changed unasked warns and is listed. `mockup stamp` writes a revision banner (stripped from every fingerprint) and `mockup diff` shows what changed.
- **Per-screen fingerprints** (`signoff.screen_hashes`) drive the revision gate, the approval page's version history and the change impact.
- **Revisions are no longer incidents.** The third rejection of the same screen logs one `revision-loop` incident and suggests a call or a clarify question.
- **Approval continues the run**: `set mock_approved` closes the feedback and prints `next`; the phase reference goes straight on to planning. "Changed since shown" now renders.
- **Change after approval:** `mockup change` (a human gate) from `mock_approved` to `pr_ready`. It unfreezes only the proposal, research and mockup, uses no build loop (`change_requests` counts it), keeps the UI sign-offs of unchanged screens, and `impact` now sees visual changes, so `tasks_ready` replays only the UI tasks of changed screens (visual-only replays may stay green at `tests_red`).
- **Build-time conflicts:** the developer contract has `blocked_reason: "mockup_infeasible"` with `screen` and `detail`; `mockup conflict` records it, and the person picks `mockup change`, `mockup deviation` (fidelity reported, not enforced, shown on the UI review and evidence) or `mockup conflict --keep`. `set verifying` waits for the decision.
- **The built screen as the new mockup:** `mockup accept-built SCR-n --by`, then the designer updates that screen only and `mockup accept-built SCR-n --url` republishes it as a new version.
- **Fix tasks:** `task add --fix <finding> --file --acs [--test]` appends a task under *Wave fix* and re-freezes `tasks.md`. `set verifying` refuses while one is open, and a P0/P1 that cites an unfinished fix task stays open.
- **Stale approvals and sign-offs:** a changed clarify decision after approval blocks the gates from `tasks_ready` on until `mockup reconfirm` or a change; a UI signature goes stale when a task on its screen is done after it, and `done` refuses it.
- **Other runs on the same screen** get a warning at `set proposed` and `set mock_approved`.
- **Unpark** returns only to where the run was parked or earlier (`parked_from`). `reopen` now works in `pr_ready`.
- ui-check and the build packs use the approved snapshot as the baseline.
- **Agents and skills:** designer revise mode, architect feedback handling, developer conflict contract; `phase-propose`, `phase-build`, `phase-verify`, `phase-review` and the factory skill's change-request section.
- **Tests:** new `tests/test_feedback.py` and `tests/test_scenarios.py` (one end-to-end test per scenario), plus guard, factory, report and clarify tests. **Evals:** guard cases G58–G65.
- **Fix: the review gate could accept a stale ui-check.** It compared the ui-check time with the last task's done time to the second, so a ui-check and a later `task done` in the same second looked fresh. It now uses the order of events in the run history (`done_after_ui_check`). This also made `test_review_needs_a_fresh_ui_check_and_a_clean_user_test` fail intermittently in CI.

## 1.6.0 (3 December 2026)

**The factory is now Proofline**, and anyone with access can install it and use it one phase at a time.

- **Renamed `fde-factory` to `proofline`.** The plugin, the marketplace and the folder are renamed. Commands are now `/proofline:<name>` and agents `proofline:<role>`.
  - The guard's role map, the black-box rule and SubagentStart use the new prefix. The old one gets no role grants.
  - Factory-wide lessons move to `~/.claude/proofline/` (`$PROOFLINE_HOME`). `$FDE_FACTORY_HOME` and the old `~/.claude/fde-factory/` are still read, the old folder with a warning to move it, and the guard protects every one of these.
  - `.factory/` and `factory.py` keep their names, so open runs carry on.
- **Install from GitHub and set up in one command.** `/plugin marketplace add lakshitha-dev/proofline`, then `/proofline:setup`.
  - `factory.py doctor` (`scripts/doctor.py`) checks what is required: `python` 3.10+ as `python`, `git`, and that the hooks have run (SessionStart leaves `hooks-seen.json` in the store).
  - It also checks the optional tools, naming the phases that need each one, and prints the exact fix for anything missing.
  - Setup then names the approver (`init --approver`) and records the test command for the detected stack.
- **One command per phase:** `/proofline:clarify`, `research`, `propose`, `plan`, `tests`, `build`, `verify`, `review`, `ship`.
  - `factory.py phase <name>` decides from a single `PHASES` table, per pipeline.
  - On an open run, a phase command moves it one step, or refuses and names the right command.
  - With no run, a phase command works on existing work in `specs/adhoc-<slug>/` and never passes a human gate. Build is run-only.
  - `status` now shows `next_phase`.
  - The factory skill's sections 1b–7 moved, word for word, into `skills/factory/references/phase-*.md`. The full run and the phase commands read the same text, and a test checks that no line was lost.
- **The design-taste skill is bundled** in `skills/design-taste-frontend/` (MIT, Leonxlnx/taste-skill, with LICENSE and NOTICE).
  - `find_inspector` uses the bundled copy first.
  - The designer loads `proofline:design-taste-frontend`.
- **Docs:** the README covers installing from GitHub, setup, update and uninstall, upgrading from fde-factory, the one-phase table, and five new known gaps.
- **Tests:** new `tests/test_setup.py` and `tests/test_phases.py`, plus one guard test for the old prefix. **Evals:** 15 phase-routing cases in a new `phases` suite (`evals/cases/phases.json`).

## 1.5.0 (3 December 2026)

Proof you can see: what each requirement is proven by, how the run is going, and whether the factory gets
better.

- **Traceability** (`scripts/report.py`, `factory.py trace`): requirement → AC → task → commit → test → last
  result → screens and screenshots, one row per AC; an AC is proven when every test mapped to it passed.
- **Evidence pack in the PR.** `set pr_ready` writes `specs/<c>/evidence.md`: the approved design, ACs
  proven, the AC table, the quality gates (coverage, mutation, SARIF, revert check, axe, Lighthouse), the
  screens with fidelity per width and sign-off, and how it was built. release-docs pastes it into the PR.
- **Mission Control.** Every gate in the full pipeline rewrites `specs/<c>/mission.html` (light and dark,
  keyboard-expandable traceability rows); the orchestrator publishes it at each human gate.
- **Scorecard across runs** (`factory.py scorecard`): first-try pass rate, escalations, splits, best-of-N,
  lines per task, rework loops, coverage, mutation, accessibility, fidelity, user-test P0/P1, cost per AC,
  and the latest run against the earlier average.
- **Change-request replay.** `reopen proposal` keeps the approved spec; the next approval records what
  changed (`factory.py impact` shows it early); `set tasks_ready` reopens only the done tasks that implement a
  changed or removed AC or edge case; `set tests_red` then requires red only for reopened and new work and
  green for everything kept.
- **Lesson → lint.** `learn enforce L-n --pattern RE --files GLOB --message HOW --by <human>` (now a human
  gate) turns a lesson into a lint that every later `task done` runs; `learn lint <file>` runs it on demand.
- **Fixes.** The wave checkpoint now fails on a test of finished work that fails (it only checked the test
  was reported); `task start` refuses a task that is already done.
- Tests: `tests/test_report.py` (10). Evals: 6 check cases, 2 guard cases.

## 1.4.0 (3 December 2026)

World-class UI/UX, judged by scripts on the built app, not only on the mockup.

- **Design tokens.** The designer writes `mockup/tokens.json` (W3C DTCG 2025.10: colour, dimension, font family at
  least). `set proposed` refuses a mockup with a colour, spacing, radius, font size or font that is not a token;
  `task done` refuses the same in UI code.
- **State matrix.** `STATE: SCR-n | empty|loading|error|... | #anchor` (or `n/a | <why>`) in the brief; every
  declared state needs an e2e or visual row naming `SCR-n/<state>`, and every screen a keyboard row.
- **Microcopy lint** (`ui.py copy`) on the mockup and `Kind: ui` tasks: bare action labels, "Click here", bare
  errors, shouting, Title Case, placeholder text.
- **Fidelity to the approved mockup** (`scripts/fidelity.mjs` + `ui.py`): Edge over the DevTools protocol, no npm;
  the mockup screen at its anchor and the built route at 1440, 768 and 390; visible text, actions by role and
  name, and block positions give a score per screen and width (floor 0.8, frozen with the tests).
- **`ui-config` / `ui-check`.** Where the app runs and which route shows each screen; `ui-check` runs fidelity and
  the taste inspector on the built screens (0 FAIL, now required) and records the result. `set review` needs a
  ui-check newer than the last task done.
- **Accessibility gate.** axe results per screen, state and width (WCAG 2.2 AA tags); a serious or critical
  violation, or a screen with no result, refuses review. Keyboard rows required in the plan.
- **Performance budget.** Lighthouse results (`lhci collect`): performance, accessibility, LCP, CLS, TBT and JS
  bytes against a budget.
- **Installed means required.** When Task 0 has added Stryker, mutmut, `@axe-core/playwright` or `@lhci/cli`,
  `tests_red` refuses until the gate is recorded.
- **Black-box user-tester** (new agent): uses the running app as each role, never sees the code (guard R11 denies
  reads outside `specs/`), writes `user-test.md`; open P0/P1 stop review.
- **UX critic** (new agent, advisory): Nielsen's heuristics on the screenshots, one finding per screen, region and
  width, shown to the person who signs.
- **Side-by-side review page** (`ui-review page`): mockup and built screen per width, scores, findings, review
  points and the sign command, published as an artifact.
- **Frozen baselines.** When every screen is signed, Playwright's `*-snapshots/` baselines join the frozen files.
- Tests: `tests/test_ui.py` (15), 3 guard tests. Evals: 11 check cases, 7 guard cases.

## 1.3.0 (3 December 2026)

Tests you can trust: a passing test must also prove something.

- **Red for the right reason.** JUnit/TRX failure messages are kept; `tests_red` refuses a red test that fails
  because it does not compile, an import fails, the app is not running, the browser is missing or a fixture
  broke.
- **Flaky gate.** `tests_red` and `review` run the suite `flaky_runs` times (default 3); a test whose result
  changes is refused. The Playwright preset passes `--retries=0`; the config sets `failOnFlakyTests`.
- **Test lint** (`quality.py testlint`): no assertion, constant asserts, fixed sleeps, `.only`/`.skip`. Runs on
  red tests at `tests_red` and on a task's `with-task` tests at `task done`.
- **Property tests.** `[RULE]` ACs need a `PBT-n` row at level `property` (fast-check, Hypothesis, FsCheck).
- **Security rows enforced.** Every route in an `api` task's `Provides:` needs 401 and 403 rows, plus an
  other-tenant row when the proposal mentions tenants; `(public)` marks a deliberately open endpoint.
- **`with-task` tests frozen** at the task's `done`.
- **Checkpoint between waves** (`factory.py checkpoint`): smoke boot plus every test of the tasks done so far
  and no regressions; a later wave waits for it. Replaces `smoke` as the wave gate.
- **Review quality gate** (`quality-config`, frozen with the tests): coverage of the changed lines
  (Cobertura or lcov), mutation score on the changed files (Stryker report or a mutmut summary) with the
  surviving mutants listed, SARIF scans (error level or security-severity ≥ 7), and a revert check that
  reverts the last leaf tasks' commits in a worktree and requires their tests to fail. Setup, config,
  scaffold and migration files are left out of coverage and mutation.
- test-engineer gains a **strengthen** phase: new tests that kill the survivors after a human reopens tests.
- Tests: `tests/test_quality.py` (15). Evals: 10 new check cases (property, security rows, test lint, wrong
  reason).

## 1.2.0 (3 December 2026)

Accuracy: smaller tasks, each verified before it counts as done.

- **Micro-tasks.** One behaviour in one non-test file, with a `Kind:`; at most 60 changed non-test lines,
  measured from git at `task done` (setup, config, scaffold and migration exempt).
- **Contracts.** `Provides:` / `Uses:` lines tie one-file tasks together. Each contract has one owner; a use
  must resolve to a task it depends on, or be marked `existing:`; the provided symbol must exist at done.
- **Plan critic.** A new fresh-context `task-critic` agent writes `task-critique.md`; `tasks_ready` refuses an
  open P0, a missing task, no verdict, or a critique older than tasks.md.
- **Context packs.** `task start` writes `specs/<c>/packs/<T>.md` (file, ACs, edge cases, tests, contracts
  with snippets, screen to match, library notes, lessons, earlier attempts). Only the factory writes it.
- **Escalation ladder.** A refused `task done` is a failure: retry with the failure → split (architect's
  `split-<T>.md`, tests move to the new tasks) or best-of-3 in git worktrees → a human (`task reset`, a
  human gate).
- **Commit per task** on the run branch `factory/<slug>` (spec and red tests committed at `tests_red`);
  `task rollback` reverts one task (a human gate). The factory never commits to main and never merges.
- **Smoke boot** (`smoke-config`, `smoke`) before later waves.
- **Review that counts.** Two independent reviewer passes, merged; `pr_ready` refuses an open P0/P1 or a
  verdict that asks for changes.
- Tests: `tests/test_build.py` (12). Evals: 8 check cases, 5 guard cases.

## 1.1.0 (2 December 2026)

How a requirement becomes an approved proposal and mockup, ported from SpecClaw (`bf-clarify`,
`propose`, `bf-prototype`) and adapted to new requirements rather than rebuilds.

- **Clarify record** (`scripts/clarify.py`): standard bank of 15 questions with fixed `SQ-n` ids, extracted
  `CQ-n`, agent-raised `PQ-n`. The script owns ids, statuses and the bank text; a draft that skips a bank
  question is refused. Answers only through `clarify answer ... --by <person>` (a human gate). Renders
  `clarifications.md`, `decisions.md` and the client-readable `options-pack.md`. Project-wide decisions
  carry into later runs. The full pipeline now requires `clarified` before research.
- **Ask, don't guess** (`clarify-triggers.md`, T1–T7): researcher, architect and designer return
  `open_questions`; an open one blocks mockup approval.
- **Proposal** must name every decided and open question by id; screens get permanent `SCR-n` ids.
- **Mockup brief** (`mockup/brief.md`, `checks.py brief`): SCREEN / REVIEW-POINT / PROVISIONAL directives,
  anchors checked against the mockup, every `[UI]` AC on a screen, vague review points refused.
- **Approval bound to the shown version** (`scripts/signoff.py`): `--url` needs `mockup/v<N>.html` identical to
  `index.html`; the proposal and mockup are fingerprinted at `set proposed`; `mock_approved` refuses a
  changed mockup and writes `approval.md`.
- **UI review**: `ui-review.md` from the review points; `ui-review sign` (human gate) per screen;
  `set done` waits for every screen.
- Guard R10: the five rendered records cannot be edited by hand or by shell.
- Tests 141 (`tests/test_clarify.py`), evals 81.

## 1.0.0 (2 December 2026)

The first release: one requirement in, a tested pull request out, with scripts (not prompts)
deciding when work may move on and a person approving every gate.

### Pipeline
- Intake from chat text, a GitHub issue or a brief on disk; untrusted text is fenced and scanned for
  prompt injection; seven lanes; size S/M/L picks the simple or the full pipeline.
- Full pipeline: research with live docs (Context7, Microsoft Learn, web) → proposal with Given/When/Then
  ACs and a clickable mockup checked by the taste inspector → **gate 1 (you)** → atomic tasks
  (one behaviour, at most 3 non-test files, waves) → tests written first and proven red → build task by
  task until each task's tests pass → verify (E2E and visual) → review on a different model → hand-off
  with a cost report → **gate 2 (you open or merge the PR)**.
- Nine role agents with write policies enforced by the guard; a cost ledger per agent.

### Learning loop
- The scripts log every mistake as an incident; a model only proposes a lesson; it is active only
  after you approve it; approved lessons reach each agent automatically when it starts (SubagentStart
  hook); a lesson broken again is flagged to become a scripted check. A run cannot finish while a
  mistake has no lesson. Drafting refusals close themselves; repeats are counted once.

### Guardrails (all enforced in code, each with a test)
- Human gates go through Claude Code's permission prompt and are denied to subagents; the script
  refuses a gate the prompt never showed. Optional approver list.
- Gates judge only tests the script ran itself.
- Frozen files are hashed when they freeze; a change by any route stops the next gate.
- Destructive commands denied; push, PR and deploy ask; the factory never merges.
- Secrets never read (Read, Grep, shell); `init --harden` adds Claude Code deny rules.
- Settings, `.mcp.json` and git hooks ask; the orchestrator does not write code during a run.
- Parallel updates are locked; every open run stays frozen; every task has a test; injection in research
  or the proposal needs your acceptance.

### Quality
- 130 tests and 71 deterministic eval cases (100% required), in CI on Ubuntu and Windows.
- Audit of 2 December 2026: 13 adversarial probes, all fixed and pinned as regression tests
  (`docs/audit-2026-12-02.md`).

### Known gaps
- Native Windows has no Claude Code sandbox: run unattended work in WSL2 or a devcontainer. See the
  README's "Known gaps".

## 0.4.0, 0.3.0 (2 December 2026)
Audit fixes and the learning loop; released together as 1.0.0.

## 0.2.0 (26 November 2026)
MVP: intake, lanes, agents, guard, ledger, state machine, evals.
