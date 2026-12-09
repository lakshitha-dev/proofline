---
title: Architecture
nav_order: 6
---

# Architecture

This page shows the parts of Proofline, what each part may write, and how they talk to each other.

{: .note }
An interactive version of these diagrams is on its own page. Open [the interactive architecture page]({{ site.baseurl }}{% link architecture.html %}) and click any component to trace what it talks to.

## The factory

![Proofline architecture: you, the Claude Code session with the orchestrator and role agents, the guard hooks, the deterministic scripts, repo state, live knowledge and outside systems]({{ "/images/architecture.png" | relative_url }})

- **You** bring the requirement and make the approvals.
- **The orchestrator** (`/proofline:factory`) sends each step to a role agent. It never writes the code itself, and each agent may write only its own files.
- **Deterministic scripts** (`factory.py` and the checkers) are the only writers of run state. They refuse any step that lacks its evidence. *Deterministic* means the same input always gives the same answer.
- **The guard hooks** run on every tool call. They deny destructive commands and secret reads, keep approved files frozen, and turn your gates into permission prompts. Push, pull request and deploy always ask you first.

## Parts and who may write what

```mermaid
flowchart LR
    you(["You"])
    subgraph cc["Claude Code session"]
        orch["Orchestrator<br/>/proofline:factory or /proofline:PHASE"]
        agents["Role agents<br/>intake-analyst, researcher, architect, task-critic,<br/>designer, test-engineer, developer, user-tester,<br/>ux-critic, reviewer, release-docs"]
    end
    guard{{"guard.py<br/>PreToolUse hook on every tool call"}}
    factory["factory.py<br/>the only writer of run state"]
    records["Record keepers, called by factory.py<br/>clarify.py, signoff.py, feedback.py:<br/>decisions, approvals, mockup feedback"]
    judges["Judges: compute, never write state<br/>checks.py, build.py, quality.py, ui.py,<br/>fidelity.mjs, report.py, test_results.py, doctor.py"]
    specs[("specs/NNN-slug/<br/>proposal, mockup, feedback,<br/>tasks, tests, reports")]
    state[("project .factory/<br/>runs, mockup snapshots,<br/>history, ledger, lessons")]
    live["Live docs<br/>Context7, web search"]
    artifacts["Claude artifacts<br/>mockup (one link), UI review,<br/>Proofline Tracker (live)"]
    out["Evidence pack,<br/>cost report, PR body"]
    specclaw["SpecClaw<br/>code-change lane"]

    you -->|"requirement, answers, approvals"| orch
    orch -->|"dispatches"| agents
    agents -->|"write only their own files"| specs
    agents -->|"researcher, versions cited"| live
    orch -->|"every state change"| factory
    orch -->|"publishes"| artifacts
    artifacts -->|"you review, comment, sign"| you
    factory --> records
    factory --> judges
    factory --> state
    factory --> out
    orch --> specclaw
    guard -.->|"allow / ask / deny"| orch
    guard -.->|"role write policy"| agents
    guard -->|"human gate = permission prompt"| you
```

| Part | What it does | What it may write |
| --- | --- | --- |
| Orchestrator | The main session. It dispatches every agent | Specs, docs and Markdown while a full run is open. Never code |
| Role agents | Do the work, one job each | Only their own files. See [Agents]({{ site.baseurl }}{% link reference/agents.md %}) |
| `factory.py` | The state machine. Every move goes through it, and it refuses moves that lack evidence | Run state in `.factory/`, and the rendered records in `specs/` |
| Record keepers (`clarify.py`, `signoff.py`, `feedback.py`) | Keep decisions, approvals and mockup feedback | Their records, and only when `factory.py` calls them |
| Judges (`checks.py`, `build.py`, `quality.py`, `ui.py`, `fidelity.mjs`, `report.py`, `test_results.py`, `doctor.py`) | Compute and judge | Nothing. They never write state |
| `guard.py` | Checks every tool call | Its own logs |
| Claude artifacts | Hold the mockup, the UI review page and the tracker, each at one link that is updated in place | Published by the orchestrator |

## What is in the plugin

| Part | File | What it does |
| --- | --- | --- |
| Orchestrator skill | `proofline/skills/factory/SKILL.md` | `/proofline:factory` |
| Setup | `proofline/skills/setup/`, `scripts/doctor.py` | `/proofline:setup`: the machine check with fixes, the approver, the test command |
| Phase commands | `proofline/skills/<phase>/`, `skills/factory/references/phase-*.md` | `/proofline:clarify` to `/proofline:ship`: one step of a run, or standalone on existing work |
| Design skill (bundled) | `proofline/skills/design-taste-frontend/` | The designer's art direction and browser inspector |
| Lanes | `proofline/skills/factory/references/lanes.md` | code-change, prototype, screenshot, deck, research, doc, ops |
| Role agents | `proofline/agents/*.md` | The 11 agents |
| Gate checkers | `proofline/scripts/checks.py` | Research, proposal, one-file tasks with contracts, plan critique, test plan coverage |
| Build engine | `proofline/scripts/build.py` | Context packs, the line budget, a commit per task, the escalation ladder, split, best-of-N worktrees, the smoke boot |
| Test quality | `proofline/scripts/quality.py` | Mutation (Stryker, mutmut), coverage (Cobertura, lcov) on changed lines, SARIF, test lint |
| UI evidence | `proofline/scripts/ui.py`, `fidelity.mjs` | Design tokens, the raw-value and microcopy lint, axe and Lighthouse reports, fidelity of built screens to the approved mockup |
| Test runner | `proofline/scripts/test_results.py` | Runs the project's tests, reads JUnit and TRX, judges red and green by test id, finds flaky tests |
| Guard | `proofline/hooks/guard.py` | The PreToolUse hook. See [Guard rules]({{ site.baseurl }}{% link reference/guard-rules.md %}) |
| Ledger | `proofline/hooks/ledger.py` | Records agent, model, tokens and tool calls per run. Refreshes the tracker |
| Tracker | `proofline/scripts/tracker.py` | Builds the tracker page. `hooks/tracker_nudge.py` reminds the orchestrator to republish it |
| State machine | `proofline/scripts/factory.py` | Intake, lanes, gates, the 3-loop cap |
| Cost report | `proofline/scripts/cost.py` | Per-agent tokens and USD from the ledger |
| Proof and progress | `proofline/scripts/report.py` | Traceability, the PR evidence pack, the scorecard across runs, change-request impact |

## The hooks

The plugin registers these hooks with Claude Code. Each one runs a Python script.

| Hook | When it runs | Script | What it does |
| --- | --- | --- | --- |
| PreToolUse | Before every Write, Edit, MultiEdit, NotebookEdit, Read, Grep, Bash and PowerShell call | `guard.py` | Allows, asks or denies |
| PostToolUse | After Bash, PowerShell and agent calls | `tracker_nudge.py` | Reminds the orchestrator to republish the tracker when it changed |
| SubagentStart | When an agent starts | `subagent_start.py` | Adds the agent's approved lessons to its context, and logs the start |
| SubagentStop, Stop | When an agent or the session stops | `ledger.py` | Records agent, model and token usage |
| SessionStart | When a session starts, resumes, clears or compacts | `session_start.py` | Prints the open run, so a resumed session continues from its state |

## How a human gate passes

The guard turns a gate command into a permission prompt, records the prompt, and `factory.py` checks the record.
The sequence is on the [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}) page.

## The pipeline

The states of a run and the moves between them are on [The pipeline and its phases]({{ site.baseurl }}{% link concepts/pipeline.md %}).
