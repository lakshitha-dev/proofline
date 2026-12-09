---
title: Enforced rules
parent: Reference
nav_order: 6
---

# Rules the factory enforces with code

This page lists every rule that Proofline enforces with a script, not with a prompt.
The second column names the script, command or guard rule that enforces it.

A rule in a prompt can be ignored by a model. A rule in a script cannot.

## Approval and human gates

| Rule | Enforced by |
| --- | --- |
| No build before a person approves the plan | `factory.py set approved --by` and `set mock_approved --by` |
| A human gate passes only through Claude Code's permission prompt. The guard asks the person and denies subagents. `factory.py` refuses a gate the prompt never showed | Guard R8, `human_gate.py` |
| `--by` must be a person, and on the `approvers` list when one is set | `human_gate.py` |
| An approval covers exactly the version shown. Screens, review points and the UI sign-off are checked by script | `checks.py brief`, `signoff.py` |
| Every standard question is judged. Blocking ones are answered by a named person before research. Agent questions block approval | `clarify.py`, `set clarified`, `set mock_approved` |
| Injection text in the research or the proposal stops its gate until a person accepts it | `--ack-flags` |
| Rendered records (clarifications, decisions, options pack, approval, UI review) are never edited by hand | Guard R10 |

## The guard

| Rule | Enforced by |
| --- | --- |
| Destructive commands are denied. Push, pull request and deploy ask a person | Guard R1, R2 |
| Secrets are never read or written, by tool or shell. Grep cannot read secrets | Guard R3 |
| `init --harden` adds Claude Code `permissions.deny` rules as a second layer | `factory.py init` |
| Only the factory writes the lesson stores | Guard R4 |
| The reviewer and the test-engineer cannot edit source | Guard R5 |
| Writes outside the in-progress task's `Files:` list are denied for a subagent and warned for the main session | Guard R6, `guard-config` |
| The main session does not write code while a full run is open | Guard, orchestrator rule |
| Claude Code settings, `.mcp.json` and git hooks ask a person | Guard R9 |
| Writes hidden in `python -c`, `node -e` or `[IO.File]::` one-liners go through the same write rules | Guard shell parsing |
| Every open run stays frozen, not just the current one | Guard |
| Frozen files are hashed when frozen. A change by any means stops the next gate or task | `factory.py` |
| Untrusted intake text is fenced and scanned, and never gets the ops lane | `factory.py intake` |

## Research, proposal and mockup

| Rule | Enforced by |
| --- | --- |
| No proposal without cited, versioned research | `checks.py` |
| No mockup with an inspector FAIL | `checks.py` |
| A mockup comes with W3C design tokens and uses only them. UI code uses only them too: no raw hex, px spacing or fonts | `ui.py`, `set proposed`, `task done` |
| Words a person can act on: no bare "Submit", "Click here", "Something went wrong", Title Case or placeholder text in the mockup or UI tasks | `ui.py` |
| Every screen declares its empty, loading and error states, or says why not. Each state has an e2e or visual test. Each screen has a keyboard test | `checks.py` |

## Tasks

| Rule | Enforced by |
| --- | --- |
| Tasks are micro: one behaviour in one non-test file, with a kind, covered by acceptance criteria, with no cycles or wave collisions | `checks.py tasks` |
| A setup task (`config`, `setup`, `scaffold`, `docs`) may touch up to 4 files, and is then under the line budget | `checks.py tasks`, `task done` |
| One-file tasks connect through contracts. Each `Provides:` has one owner. Each `Uses:` resolves to a task it depends on, or to `existing:`. The provided symbol exists at done | `checks.py tasks`, `task done` |
| Path first: in a plan of four waves or more, the first route and the first screen exist within the first third of the waves, unless a person accepts a late one with a reason | `checks.py tasks`, `set tasks_ready --ack-late-entry --by` |
| A fresh-context plan critic reviews every task. An open P0, or a critique older than `tasks.md`, stops `tasks_ready` | `checks.py critique` |
| A task changes at most 60 non-test lines, measured from git at done. Setup, config, scaffold and migration are exempt | `task done` |
| Every task has a test, except kinds `config`, `setup`, `scaffold` and `docs` | `checks.py testplan`, `task done` |

## Tests

| Rule | Enforced by |
| --- | --- |
| Tests exist before code, fail first for the right reason, and are frozen afterwards | `set tests_red`, guard |
| Tests that change result between runs are refused as flaky. There are 3 runs at red and at review. Playwright retries are 0 | `test_results.py` |
| Tests with no assertion, constant asserts, fixed sleeps or `.only` or `.skip` are refused | `quality.py testlint` |
| `[RULE]` acceptance criteria need a property test. Every non-public endpoint needs 401 and 403 rows, and other-tenant rows when the proposal mentions tenants | `checks.py testplan` |
| An API or browser test is mapped to a task that can reach the route or the screen it tests | `checks.py testplan` |
| Page-level locators of the red browser tests are counted in the approved mockup before the freeze | `locators.py`, `set tests_red` |
| A task's own unit tests are frozen when it is done | `task done` |
| Gates judge only tests the script ran itself. Hand-fed `--results` are refused inside Claude Code | Guard R8 |
| A test-quality tool that is installed (Stryker, mutmut, `@axe-core/playwright`, `@lhci/cli`) must have its gate before tests are red | `set tests_red` |

## Build

| Rule | Enforced by |
| --- | --- |
| The developer works from a context pack that only the factory writes | `task start`, guard R10 |
| A task is done only when its mapped tests pass | `task done` |
| One commit per task on a run branch `factory/<slug>`, never `main`. A person can revert one task | `task done`, `task rollback` |
| A later wave starts only after a checkpoint: the app boots and every test of the work done so far still passes | `factory.py checkpoint`, `task start` |
| Failures climb a ladder: retry with the failure, then split or best-of-3 in worktrees, then a person | `task retry`, `task split`, `task bestofn`, `task reset` |
| A task cannot be started again once it is done. Only a person rolls it back | `task start` |
| Files no task declares are reported at `task done`. This is a warning, not a block | `task done` |
| Parallel `task done` calls and lesson ids never lose or share an update | `statelock.py` |
| At most 3 build and verify loops, then park and ask | `factory.py` |

## Verify, review and hand-off

| Rule | Enforced by |
| --- | --- |
| No review without a passing verify report. No pull request without a review report | `--evidence` checks |
| Review only when every planned test passes | `set review` |
| Review needs a fresh `ui-check`: each built screen matches the approved mockup at 1440, 768 and 390 (text, actions, layout; floor 0.8) and the inspector finds 0 FAIL | `factory.py ui-check` |
| Review needs axe results with no serious or critical violation per screen, and the Lighthouse budget, once configured | Quality gate |
| Review needs changed-line coverage, a mutation score, clean SARIF scans and a revert check, once configured. The gates freeze with the tests | Quality gate, `quality-config` |
| A black-box user-tester uses the built app. It can never read the code, and its open P0 or P1 stops review | Guard R11 |
| No pull request while the review has an open P0 or P1, asks for changes, or lacks two independent passes | `set pr_ready` |
| The pull request carries an evidence pack the factory wrote from what it ran | `set pr_ready` |
| Signing every screen freezes the Playwright screenshot baselines | `ui-review sign` |
| A change request rebuilds only what it touches. Done tasks of changed acceptance criteria or edge cases reopen. Kept work must stay green | `reopen proposal`, `set tasks_ready`, `set tests_red` |

## Learning

| Rule | Enforced by |
| --- | --- |
| Every mistake is logged. A lesson is active only after a person approves it. A run is not done while a mistake has no lesson | `factory.py learn`, `set done` |
| A lesson broken twice can become a lint a person approves. Every later `task done` runs it | `learn enforce --pattern`, `task done` |
