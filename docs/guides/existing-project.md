---
title: Use it on an existing project
parent: Guides
nav_order: 2
---

# Use it on an existing project

Use this guide when you already have code, tests and an app that runs.
Proofline never rewrites your project to suit itself. It works on a branch and must keep your existing tests green.

In the commands below, `F` means `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`.
You can simply say these commands in chat.

## 1. Set up and record your tests

```text
/proofline:setup
```

Setup detects your stack and proposes the test command. It runs the command once you agree.

| Your stack | Command |
| --- | --- |
| .NET (xUnit, NUnit, MSTest) | `F tests-config --preset dotnet --target tests/MyApp.Tests` |
| Playwright end-to-end | `F tests-config --preset playwright --dir web` |
| Vitest | `F tests-config --preset vitest` |
| Jest | `F tests-config --preset jest` |
| Python | `F tests-config --preset pytest` |
| A typecheck or build for tasks with no tests | `F tests-config --check-cmd "npx tsc --noEmit"` |

### When each test runs

- When a task is marked done, the factory runs only that task's own tests. A preset selects them by id.
- A command whose levels all need a running app (api, e2e, visual) runs once per wave, at the checkpoint. The *checkpoint* boots the app once and runs the tests of every done task.

### Your own test command

Record your own command with `--cmd`:

```bash
F tests-config --cmd "<your test command>" --select "<arguments>" --skip "<arguments>"
```

- `--select` holds the arguments that run only some tests.
- `--skip` holds the arguments that leave some tests out.
- The arguments may use `{ids_re}` and `{not_ids_re}` (regular expressions), `{ids_dotnet}` (a `dotnet test --filter` expression) or `{ids_k}` (a pytest `-k` expression).
- Inside the command itself, `{files}` (the selected test files), `{ids}` (the test ids, joined by a pipe character) and `{port}` (a free port, also `$PROOFLINE_PORT`) are filled in the same way.
- A command with none of these runs whole. `F doctor` lists the commands that run whole at every task.
- Add `--when task` to keep a command at task done.

## 2. Tell it how to run your app
{: #run-your-app }

A new project gets these settings during its first run.
An existing app needs them before its first run.

| What | Command | Why |
| --- | --- | --- |
| How to start the app | `F smoke-config --cmd "dotnet run --project src/Api" --url http://localhost:5000` | Between build waves, the app must boot and every test must still pass |
| Where each screen lives | `F ui-config --url http://localhost:5173 --route SCR-1=/leave --route SCR-2=/leave/new` | Built screens are compared with the approved mockup at 1440, 768 and 390 px |
| If the app needs sign-in | add `--storage-state auth.json --inspector off` to `ui-config` | Fidelity signs in with a saved Playwright session. The design inspector cannot sign in |
| Quality gates (optional) | `F quality-config --json '{...}'` (see `F quality-config --show`) | Coverage, mutation, security, axe and Lighthouse are warnings until you set them. Then they are gates |

You can also skip this step. The factory asks for these settings when a run first needs them.

## 3. Start with single phases

Each phase also works on its own, on the code you already have.
Single phases have no gates and no risk.
Results go to `specs/adhoc-<slug>/`, and nothing in that folder counts as approved.

```text
/proofline:review                                  # two-pass review of the current branch against main
/proofline:tests src/Leave/LeaveService.cs         # write and run tests for existing code
/proofline:research EF Core row-level security with Postgres
/proofline:propose a self-service leave request screen for staff
/proofline:clarify add payroll approvals           # the questions you'd need answered first
```

This is a good way to see what the factory does before you trust it with a feature.
See [Running one phase at a time]({{ site.baseurl }}{% link guides/one-phase-at-a-time.md %}).

## 4. Run one real feature through the factory

```text
/proofline:factory Add manager approval to leave requests
/proofline:factory #42                             # a GitHub issue
/proofline:factory docs/briefs/payroll.md          # a brief file
```

Here is how a run behaves on existing code:

- **It works on a new branch,** `factory/<slug>`, with one commit per task. It never commits to `main` and never merges.
- **It reuses your code.** A task can declare `Uses: existing:<symbol>`, so it builds on your current services instead of writing new ones.
- **Your tests are the safety net.** Your existing tests must pass at every checkpoint between waves. If one fails, the next wave does not start.
- **Earlier answers carry over.** Answers that apply to the whole project, such as sign-in, tenancy and stack, are reused. Later runs ask fewer questions.
- **Only one run is current per project.** Other open runs stay frozen until you switch back to them.

## A suggested first week

1. Day 1: run `/proofline:setup`, then `/proofline:review` on a branch you already have.
2. Day 2: run `/proofline:tests` on a module with weak coverage.
3. Days 3 to 5: take one small, real feature (one or two screens) through `/proofline:factory`.
4. Then add `ui-config` and `quality-config`, so later runs are held to the full set of gates.
