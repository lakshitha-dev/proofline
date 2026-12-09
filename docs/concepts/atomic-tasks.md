---
title: Atomic tasks and tests first
parent: Concepts
nav_order: 4
---

# Atomic tasks and tests first

This page explains how Proofline splits work into very small tasks, why the tests are written before the code, and what happens when a task fails.

## Why small tasks

Small tasks are built more accurately than big ones.
The developer holds the whole task in mind, only a few known tests prove it, and a failure points at one place.

The factory goes as small as it can: **one behaviour, one file**.
A medium feature is usually 15 to 40 tasks at this size. That is intended.

## The rules for a task

The task list is `tasks.md`. A script checks it before the run may move on.

1. **One behaviour.** A task delivers one thing a user or system can observe. It names the acceptance criteria it delivers in its title.
2. **One non-test file.** Test files do not count. Two files means two tasks joined by a contract.
3. **At most 60 changed lines.** The script measures this from git when the task is done. Up to 10% over is a warning. More than that is a failed attempt.
4. **A kind.** One of `domain`, `api`, `ui`, `integration`, `impl`, `migration`, `setup`, `config`, `scaffold`, `docs`.
5. **Contracts.** A task says what it leaves for later tasks in a `Provides:` line. It names what it calls from earlier tasks in a `Uses:` line. Code that already exists is marked `existing:`.
6. **Explicit order.** `Depends:` lists the tasks that must be done first. Cycles are refused.
7. **No collisions.** Tasks in the same wave never touch the same file.
8. **Full coverage.** Every acceptance criterion in the proposal is delivered by at least one task.
9. **Reuse first.** A task names the existing function or component to reuse.
10. **Critiqued.** A task critic reviews the whole list in a fresh context before tasks are ready.
11. **Path first.** The first waves make the path exist from end to end, with nothing behind it.

### Exceptions for setup work

- A `config`, `setup`, `scaffold` or `docs` task may list up to four non-test files. With more than one file, it is under the 60-line budget.
- Tasks of kind `setup`, `config`, `scaffold` and `migration` with one file are exempt from the line budget.
- Every task has a test, except tasks of kind `config`, `setup`, `scaffold` and `docs`.

You can change the limits per project. See `task_limits` in [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}).

### Path first

When the change has an endpoint or a screen, the first waves create the path:

- one small `api` task registers the route and answers with a typed placeholder;
- one small `ui` task mounts the screen shell in the app.

Every later task fills in one behaviour behind that path.
In a plan of four waves or more, the first route and the first `ui` task must lie in the first third of the waves.

The reason: a plan that builds every part first and joins them at the end cannot run an API or browser test until the end. Wiring defects then show when they cost most.

When a change truly cannot have an early path, a person accepts the plan with a reason:

```bash
F set tasks_ready --ack-late-entry --by "<you>" --reason "<why>"
```

## What a task looks like

```text
## Wave 1: the path
- [ ] `T1` — POST /leave is registered and answers 501 with the LeaveResponse shape (AC-1)
  - Files: src/Leave/LeaveEndpoints.cs
  - Kind: api
  - Uses: existing: TenantConnection.Open
  - Provides: POST /leave
- [ ] `T2` — The My leave screen is mounted at /leave with its empty state (AC-1)
  - Files: web/src/leave/LeavePage.tsx
  - Kind: ui
  - Provides: component LeavePage
- [ ] `T3` — Create the leave_requests table with tenant policy (AC-1)
  - Files: db/migrations/0016_leave_requests.sql
  - Kind: migration

## Wave 2
- [ ] `T4` — A leave request starts as Pending and rejects an end before its start (AC-1)
  - Files: src/Leave/LeaveRequest.cs
  - Kind: domain
  - Depends: T3
  - Provides: LeaveRequest.Create(employeeId, start, end)
```

Wave headings are for people. The checker computes the real waves from the `Depends:` lines.

## The task critic

The task-critic is a separate agent in a fresh context. It did not write the plan.
It looks for tasks that are too big, hidden coupling, missing contracts, wrong order, and criteria that no task really delivers.
It writes `task-critique.md` with findings ranked P0, P1 and P2.

`set tasks_ready` refuses while the critique is missing, is older than `tasks.md`, skips a task or has an open P0.

## Tests first

Tests are written before the code. This phase is called *red*, because the new tests must fail.

`set tests_red` checks all of this:

- **The tests lint clean.** A test with no assertion, an assertion on a constant, a fixed sleep, or `.only` or `.skip` is refused.
- **Every new test fails for the right reason.** A compile error, a failed import, a refused connection or a broken fixture is the wrong reason.
- **Every existing test passes.**
- **No test is flaky.** The suite runs 3 times. A test whose result changes between runs is refused.
- **Every acceptance criterion is covered.** A criterion marked `[RULE]` needs a property test. Every non-public endpoint needs 401 and 403 rows, and other-tenant rows when the proposal mentions tenants.
- **Each test is mapped to a task that can pass it.** An API test maps to a task that can reach the route. A browser test maps to a task that can reach the screen.
- **Page-level locators are counted in the approved mockup.** A locator that matches more than one element, or none, is reported.

Then the tests and the test plan are frozen.
The spec and the failing tests are committed on the run branch `factory/<slug>`.
Only a person can unfreeze them:

```bash
F reopen tests --by "<you>" --reason "<why>"
```

## The build, wave by wave

For each wave:

1. From wave 2 on, a **checkpoint** runs first. The app must build and start, and every test of the tasks done so far must still pass.
2. `F task start <T>` writes the task's **context pack**. The pack holds the task's file, its criteria, its tests, its contracts with snippets, the screen to match, library notes and approved lessons.
3. One developer agent builds each task. It works from the pack only. Developers in the same wave run in parallel.
4. `F task done <T>` runs the task's own tests, checks the line budget and checks that everything in `Provides:` exists. Then it commits the task. There is one commit per task.

Browser tests (api, e2e, visual) need a running app. They are deferred to the next checkpoint, which boots the app once for every done task.

A task cannot be started again once it is done. Only a person rolls it back:

```bash
F task rollback T3 --by "<you>"
```

## When a task fails: the escalation ladder

`task done` refusing is a failed attempt. The script counts the attempts and allows only the next step.

| Failures | Next step |
| --- | --- |
| 1 | `task retry`: a fresh pack with the failure in it |
| 2 | `task split`: the architect writes smaller tasks. Or `task bestofn`: three developers in separate git worktrees, and the attempt that passes within budget wins |
| After that | A person decides: `task reset --by "<you>"` |

## Fix tasks

When verify, review or the user test finds a problem, the fix is a task too:

```bash
F task add --fix P1-2 --file <path> --acs AC-3 --title "<what it fixes>"
```

A fix task is built like any other task: a pack, one file, 60 lines, one commit.
A P0 or P1 counts as closed only when its fix task is done.
