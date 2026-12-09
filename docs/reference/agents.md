---
title: Agents
parent: Reference
nav_order: 4
---

# Agents

This page lists the 11 role agents of Proofline: what each one does, when it runs, and which files it may write.

An *agent* is a separate Claude session with one job and a limited set of tools.
The orchestrator starts every agent. The agents cannot start agents of their own.

Each agent may write only its own files. The guard enforces this on every tool call.
In Claude Code, an agent's full name is `proofline:<role>`, for example `proofline:reviewer`.

## The agents

| Agent | Model | What it does | When it runs |
| --- | --- | --- | --- |
| `intake-analyst` | sonnet | Reads the intake and turns it into a scoped brief: outcome, acceptance criteria, assumptions and missing information. Judges the standard questions | At the start of every run |
| `researcher` | sonnet | Researches the domain, similar products, the stack and libraries with their current versions, API facts, limits and risks. Writes a cited `research.md` | First in the full pipeline |
| `architect` | opus | Writes the proposal. After the mockup is approved, splits the work into atomic tasks. Later splits a task that failed twice | For the proposal and for the task breakdown |
| `designer` | opus | Builds the clickable HTML mockup with the bundled design skill, and inspects it until it has zero FAIL findings | After research, before the proposal goes to you |
| `task-critic` | opus | Reviews `tasks.md` in a fresh context and writes `task-critique.md` with ranked findings | After the architect writes the tasks |
| `test-engineer` | sonnet | Writes the test plan and the failing tests before any code. Later verifies the build against every acceptance criterion and writes the verify report | In the red phase, and in verify |
| `developer` | sonnet | Implements exactly one atomic task from its context pack, until the task's tests pass | Once per task. Several run in parallel within a wave |
| `user-tester` | sonnet | Uses the running app in a browser the way a person would, against each acceptance criterion and review point. Records what happened with screenshots | After each wave that adds UI, and before review |
| `ux-critic` | opus | Reviews screenshots of the built screens against the approved mockup, the brief and usability heuristics. Its notes are advisory and never block a gate | After the UI check, before the UI review |
| `reviewer` | opus | Reviews the diff for correctness, security, spec drift, simplicity and scope, on a different model from the builder | After verify passes, before a pull request |
| `release-docs` | sonnet | Updates docs, README and changelog. Writes the PR description with the spec-to-test trail and the cost report. Prepares deploy steps but never runs them | At the end of a run, after review approves |

## What each agent may write

These are the guard's default write rules.

| Agent | It may write |
| --- | --- |
| `intake-analyst` | Nothing. It is read-only |
| `researcher` | `specs/*/research.md` |
| `architect` | `specs/*/proposal.md`, `specs/*/tasks.md`, `specs/*/design.md`, `specs/*/split-*.md`, `docs/**`, `.specclaw/**` |
| `designer` | `specs/*/mockup/**`, `.taste-skill/**` |
| `task-critic` | `specs/*/task-critique.md` |
| `test-engineer` | Test files and folders (`tests/**`, `e2e/**`, `**/*.test.*`, `**/*.spec.*`, `**/test_*.py` and similar), `**/playwright.config.*`, `specs/*/testplan.md`, `specs/*/verify-report.md`, `specs/*/visual/**` |
| `developer` | The file of its one task. The scope rule limits it to the task's `Files:` list |
| `user-tester` | `specs/*/user-test.md`, `specs/*/user-test/**` |
| `ux-critic` | `specs/*/ux-critique.md` |
| `reviewer` | `specs/*/review*.md`, `.specclaw/**/review*.md` |
| `release-docs` | `docs/**`, `**/*.md`, `CHANGELOG*`, `README*`, `.specclaw/**` |

A project can change these rules with a `roles` object in `.factory/config.json`.
See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}).

## Rules worth knowing

- **The test-engineer cannot touch application source.** The reviewer cannot either.
- **A developer never edits the frozen tests.** It works from a context pack that only the factory writes.
- **The user-tester is a black box.** The guard denies it Read, Grep and cat-style shell reads outside `specs/`. It never sees the code.
- **The reviewer runs on a different model from the builder.** It finds problems. It never fixes them.
- **A subagent cannot pass a human gate.** The guard denies the command and the agent reports back to the orchestrator.
- **An agent that writes outside its task is denied with the reason.** It reports back, and the orchestrator adds the file to a task or splits the task.

## The orchestrator

The orchestrator is not one of the 11 agents. It is the main Claude Code session that runs `/proofline:factory`.

- It sends each step to a role agent and waits for it to finish.
- It never writes code while a full run is open. The guard limits its writes to `specs/`, `docs/` and Markdown files.
- It sends every state change through `factory.py`.

## Lessons reach every agent

When a Proofline agent starts, a hook adds its approved lessons to its context.
See [The learning loop]({{ site.baseurl }}{% link concepts/learning-loop.md %}).
