---
title: The pipeline and its phases
parent: Concepts
nav_order: 1
---

# The pipeline and its phases

This page explains the path a requirement takes, from the first message to the closed run.
It covers lanes, the two pipelines, the run states and what each phase does.

## A run

A *run* is one requirement moving through the factory.
Each run has an id, a state and a folder.
Only one run is current per project. Other open runs stay frozen until you switch back to them.

## Intake, lanes and size

A run starts with intake. `factory.py intake` reads the requirement from chat text, a GitHub issue or a file.
It scans the text for prompt injection, which is text that tries to give the factory instructions.
It then picks a lane, a size and a pipeline.

A *lane* is the kind of work. There are seven:

| Lane | What it produces |
| --- | --- |
| `code-change` | A code change with tests, on a branch, ready for a pull request |
| `prototype` | A single-file HTML prototype with synthetic data |
| `screenshot` | Screenshots of real screens, taken with a Playwright script |
| `deck` | A slide deck, with every number checked against its source |
| `research` | A cited research document |
| `doc` | A written document |
| `ops` | A runbook and the exact commands, handed to a person. The factory never runs operations work itself |

The *size* is S, M or L.

- A `code-change` of size M or L takes the **full pipeline**.
- Everything else takes the **simple pipeline**. This includes a size S code change, such as a typo, a label or a one-line fix.

Every lane passes gate 1 (approval) before work starts and gate 2 (human hand-off) before anything leaves the machine.

Untrusted intake text is fenced and scanned. It never gets the `ops` lane.

## The full pipeline

```mermaid
flowchart LR
    intake -->|"you answer the blocking questions"| clarified
    clarified --> researched --> proposed
    proposed -->|"you ask for changes: same mockup, same link"| proposed
    proposed -->|"you approve the mockup"| mock_approved
    mock_approved --> tasks_ready --> tests_red --> building --> verifying
    verifying -->|"fails: fix tasks (max 3 loops)"| building
    verifying --> review
    review -->|"P0/P1: fix tasks"| building
    review --> pr_ready
    pr_ready -->|"you sign every screen, open the PR, close the run"| done
    building -.->|"you change the mockup (mockup change, up to pr_ready)"| proposed
    classDef gate fill:#fde8e8,stroke:#c0392b,color:#000
    class mock_approved,done gate
```

The red states are human gates. A person enters them through a permission prompt.
The dotted line is a change after approval. It works from `mock_approved` to `pr_ready` and replays only the changed screens' tasks.

The same path as text:

```text
intake -> clarified [you answer the blocking questions] -> researched -> proposed -> [you approve the mockup]
       -> tasks_ready -> tests_red -> building (task start/done per task) -> verifying
       -> [you sign the UI review] -> review -> pr_ready -> [you open the PR] -> done
```

## The phases of the full pipeline

Each phase ends with a `factory.py set <state>` command. The command refuses when the evidence is missing.

| Phase | Who works | What it produces | State after |
| --- | --- | --- | --- |
| Clarify | intake-analyst, then you | Numbered questions and your decisions: `clarifications.md`, `decisions.md`, `options-pack.md` | `clarified` |
| Research | researcher | `research.md`, with sources and versioned recommendations | `researched` |
| Propose | architect, designer, then you | `proposal.md` and the clickable mockup. You approve it at gate 1 | `proposed`, then `mock_approved` |
| Plan | architect, task-critic | `tasks.md` and `task-critique.md` | `tasks_ready` |
| Tests | test-engineer | `testplan.md` and the failing tests | `tests_red` |
| Build | one developer per task | One commit per task on the branch `factory/<slug>` | `building` |
| Verify | test-engineer, user-tester, ux-critic | `verify-report.md`, `user-test.md`, `ux-critique.md` | `verifying`, then `review` |
| Review | reviewer, then you | `review-report.md`, `evidence.md` and your signature on each screen | `pr_ready` |
| Ship | release-docs, then you | The PR body and the cost report. You open the pull request and close the run | `done` |

### Clarify

The intake-analyst judges a fixed bank of 15 standard questions. Examples are users and roles, sign-in, where the app lives, data, other systems, personal data and tenancy.
It also extracts the questions that belong to this requirement.

Each question gets a permanent id: `SQ-n` for a standard question, `CQ-n` for one of the requirement's own.
You answer the blocking questions. `set clarified` waits for every blocking answer.
Project-wide answers, such as sign-in, tenancy and stack, carry into later runs.

Later agents ask instead of guessing. A question raised by the researcher, architect or designer gets the id `PQ-n`. An open `PQ` blocks mockup approval.

### Research

The researcher writes `research.md` from the repository, Context7 and the web.
Context7 is a service that serves current library documentation.
The gate refuses research with an uncited claim or a library without a version.

### Propose

The architect writes the proposal: functional requirements, acceptance criteria as Given, When, Then, edge cases, the data model and the screens.
The designer builds one clickable mockup.
You review it at one link and approve it. See [The living mockup]({{ site.baseurl }}{% link concepts/living-mockup.md %}).

### Plan, tests and build

The architect splits the work into atomic tasks. A fresh task critic reviews them.
The test-engineer writes the tests before any code, and the tests must fail first.
Developers then build the tasks in waves.
See [Atomic tasks and tests first]({{ site.baseurl }}{% link concepts/atomic-tasks.md %}).

### Verify

Verify checks the built work in four ways:

- **UI check.** Each built screen is compared with the approved mockup at 1440, 768 and 390 px wide. The score covers text, actions and layout, with a floor of 0.8. The design inspector must find 0 FAIL.
- **Tests.** The test-engineer runs everything, including Playwright end-to-end tests with accessibility scans, and writes `verify-report.md`.
- **User test.** The user-tester uses the running app as each role. It never sees the code.
- **UX critique.** The ux-critic reads the screenshots and writes advisory notes.

A failure sends the run back to building with one fix task per failure.
This loop may happen at most three times. After that the run is parked and a person is asked.

To pass into review, every planned test must pass and every task must be done.
Then the quality gate runs, once you have configured it: coverage of the changed lines, a mutation score, security scans and a revert check.
See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}).

### Review

The reviewer runs on a different model from the builder. It reviews twice, each time in a fresh context.
Pass 1 reads the diff in file order. Pass 2 reads it in reverse order.
A third call merges the two into `review-report.md`. It keeps only findings with a `file:line`.

Any open P0 or P1 goes back to building as a fix task.
No pull request is made while a P0 or P1 is open, while the verdict asks for changes, or while a pass is missing.

### Ship

The release-docs agent writes the PR body with the evidence pack in it.
The factory asks you before any push, pull request or deploy. It never merges.
Once you have opened or merged the pull request, you close the run with `set done`.

## The simple pipeline

The simple pipeline is for non-code lanes and for size S code changes.

| Step | Who | What |
| --- | --- | --- |
| Propose | orchestrator | A short change note with the acceptance criterion: `F set proposed` |
| Gate 1 | you | `F set approved --by <name>` |
| Build | developer | `F set building`. One task, test first |
| Verify | test-engineer | `F set verifying`. A verify report |
| Review | reviewer | `F set review --evidence <verify-report.md>`. A review report |
| Hand-off | release-docs | `F set pr_ready --evidence <review-report.md>`. You open the PR |

A simple run has no research, plan or tests phase. It may skip clarify.

## Parking and stopping a run

- **Park.** `F set parked` pauses a run from any open state. The run remembers where it was. It can resume there or earlier, never later.
- **Abandon.** `F set abandoned --by "<you>"` stops a run for good. Only a person can do this.

## Where the work lives

A full run's work lives in `specs/<NNN-slug>/`. Run state lives in `.factory/`.
See [Files the factory writes]({{ site.baseurl }}{% link reference/files.md %}).
