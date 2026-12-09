# Atomic tasks

Small tasks are built more accurately than big ones. The developer holds the whole task in mind, only a
few known tests prove it, and a failure points at one place. The factory goes as small as it can: **one
behaviour, one file**. `checks.py tasks` enforces the rules marked **(checked)**, and `factory.py task done`
enforces the ones marked **(measured)**.

## The rules
1. **One behaviour.** A task delivers one thing a user or system can observe, and names the ACs it
   delivers in its title: `(AC-2)`. **(checked: only Kind config/setup/scaffold tasks may name no AC)**
2. **One non-test file.** Test files don't count. Two files means two tasks joined by a contract.
   `.factory/config.json` `"task_limits": {"files": 1, "lines": 60, "lines_tolerance": 10}` can change the
   limits per project.
   **(checked)**
   Setup work is the exception: a `config`, `setup`, `scaffold` or `docs` task may list up to four non-test
   files (`"setup_files": 4`), so "create the project, add it to the solution, reference it" is one task, not
   three. With more than one file it is under the line budget of rule 3. **(checked, measured)**
3. **At most 60 changed lines.** At `task done` the script measures `git diff --numstat` from the commit the
   task started on, counting new files in full. Up to 10% over (`lines_tolerance`) is a warning in the run
   history. More than that is a failed attempt: split the task, never grow it. Kinds `setup`, `config`, `scaffold` and `migration` are exempt. **(measured)**
4. **A Kind.** One of `domain`, `api`, `ui`, `integration`, `impl`, `migration`, `setup`, `config`,
   `scaffold`, `docs`. **(checked)**
5. **Contracts.** Every `domain`, `api`, `ui`, `integration` or `impl` task says what it leaves for later
   tasks in a `Provides:` line, and names what it calls from earlier tasks in a `Uses:` line. A Use must be
   provided by a task this task depends on, directly or through another task. Mark code that already
   exists as `existing: Name`. Each contract has one owner. **(checked)** At `task done` the task's file must
   define everything it Provides: the identifier, or every fixed part of a route. **(measured)**
6. **Explicit order.** `Depends:` lists the tasks that must be done first. No cycles. **(checked)**
7. **No collisions.** Tasks in the same wave never touch the same file; add a `Depends:` instead.
   **(checked)**
8. **Full coverage.** Every AC in the proposal is delivered by at least one task, and no task names an AC
   the proposal doesn't have. **(checked)**
9. **Reuse first.** Name the existing function or component to reuse, as `Uses: existing: …` or in a
   `Notes:` line.
10. **Critiqued.** The task-critic reviews the whole list in a fresh context before tasks are ready
    (`task-critique.md`, no open P0). **(checked)**
11. **Path first.** When the change has an endpoint or a screen, the first waves make the path exist from
    end to end with nothing behind it: one small `api` task registers the route and answers with a typed
    placeholder, and one small `ui` task mounts the screen shell in the app. Each has its own test (the route
    answers and refuses a caller who is not signed in; the shell renders). Every later task fills in one
    behaviour behind that path. In a plan of four waves or more, the first route and the first `ui` task must
    lie in the first third of the waves. **(checked)**

    Why: a plan that builds every part first and joins them in the last waves cannot run an API or browser
    test until the end. Wiring defects, and defects in the frozen tests themselves, then show when they cost
    most. With the path in place, each behaviour's tests pass at the task that builds it.

    When a change truly cannot have an early path, a person accepts the plan with a reason:
    `set tasks_ready --ack-late-entry --by <name> --reason "<why>"`. `"task_limits": {"entry_by_third": 0}`
    turns the check off for a project.

## Format (SpecClaw-compatible)
```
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

## Wave 3
- [ ] `T5` — POST /leave saves a request and returns it as Pending (AC-1)
  - Files: src/Leave/SubmitLeave.cs
  - Kind: api
  - Depends: T1, T4
  - Uses: LeaveRequest.Create, POST /leave
  - Provides: SubmitLeave.Handle(request)
  - Notes: follow the Flow-style sealed records in src/Crm/Enquiries.cs
```
The API test of "saves a request" is mapped to `T5` and passes when `T5` is done, because the route has been
there since wave 1.
Wave headings are for people; the checker computes the real waves from `Depends:`. `Estimate:` is optional
(if present it must be `small`); the line budget is measured, not estimated.

## Typical slicing (one task each)
| Layer | One task |
| --- | --- |
| Data | one migration (table + policy + grants) |
| Domain | one rule, calculation or record type |
| API | one endpoint (route + request/response + permission) in its own file |
| UI | one component or one screen state, wired to one endpoint through a Use |
| Integration | one external call or event handler |
| Setup | scaffolding, config, seed data (`Kind: config`) |

A medium feature is usually 15–40 tasks at this size. That is intended: every task is quick to build and
quick to check. The test harness (Playwright Test, a unit framework) is not a build task. It is set up in the
red phase, before tasks are built, because the red tests need it to run.

## When a task fails: the escalation ladder
`task done` refusing is a failed attempt. The script counts them and allows only the next step:
1 failure → `task retry` (the failure goes into the pack) · 2 failures → `task split` (the architect writes
smaller tasks, each with a `Tests:` line that takes over some of the old task's tests) or `task bestofn`
(3 developers in separate worktrees; the attempt that passes within budget wins) · after that → a person
decides (`task reset --by`).

The task markers (`[ ]`, `[~]`, `[x]`, `[!]`, `[-]` for a split task) are written only by `factory.py task`.
`tasks.md` is frozen for everyone else once tasks are ready.
