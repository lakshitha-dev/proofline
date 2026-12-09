---
title: Human gates
parent: Concepts
nav_order: 2
---

# Human gates

This page explains which decisions belong to a person, and how Proofline makes sure a person really made them.

## What a human gate is

A *human gate* is a command that only a person may approve.
Inside Claude Code, every human gate shows you a permission prompt.
The prompt names the gate and the approver.
Your click is the approval.

A model cannot approve for you. A subagent cannot approve either.

## The two main gates

- **Gate 1: approve the mockup.** You approve the proposal and its clickable mockup before any task is planned. On the simple pipeline, gate 1 is the approval of the short change note.
- **Gate 2: hand-off.** You sign each built screen, open the pull request and close the run.

## Every command that is a human gate

| Command | What you decide |
| --- | --- |
| `set mock_approved` | The proposal and mockup are approved (full pipeline) |
| `set approved` | The plan is approved (simple pipeline) |
| `set done` | The pull request is opened or merged, and the run is closed |
| `set abandoned` | The run is stopped for good |
| `clarify answer`, `clarify withdraw` | The answer to a question, or that a question no longer matters |
| `mockup reject`, `mockup change` | The mockup must change, before or after approval |
| `mockup deviation` | A built screen may differ from the mockup |
| `mockup reconfirm` | The approval still stands after a decision changed |
| `mockup accept-built` with `--by` | The mockup should follow the built screen |
| `mockup conflict --keep` with `--by` | The mockup stays as drawn and the task is retried |
| `ui-review sign` | A built screen matches its mockup |
| `task reset`, `task rollback` | A failed task gets another try, or a done task's commit is undone |
| `reopen` | Approved, frozen work is opened for change |
| `learn approve`, `learn reject`, `learn retire`, `learn dismiss` | What the factory learns from a mistake |
| `pipeline` with `--by` | A size M or L change may take the simple pipeline |
| `init --approver` | Who may approve this project's gates |
| `guard-config` with a mode | How strict the guard is with policy checks |
| `--ack-flags` | Flagged text in research or the proposal is accepted |
| `set tasks_ready --ack-late-entry` | A plan whose first route or screen comes late is accepted, with a reason |

Push, pull request and deploy commands also ask you first. See [Guard rules]({{ site.baseurl }}{% link reference/guard-rules.md %}).

## How a gate passes

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant G as guard.py
    participant Y as You
    participant F as factory.py
    O->>G: F set mock_approved --by "Your Name"
    G->>Y: Permission prompt naming the gate and the approver
    Y-->>G: Allow
    G->>F: Runs, and the prompt is recorded once in .factory/human-asks.jsonl
    F->>F: Checks the fingerprint of what you saw, open questions, frozen files
    F-->>O: ok, plus the next step
```

1. The orchestrator runs the gate command with your name in `--by`.
2. The guard turns the command into a permission prompt.
3. You click Allow.
4. The guard records the prompt once in `.factory/human-asks.jsonl`.
5. `factory.py` checks that record before it accepts the gate.

## What is refused

- A gate that the prompt never showed is refused.
- A gate run from a subagent is denied.
- Typing `--by` by hand is not approval.
- `--by` must be a person. A name such as "Claude", "model", "AI", "agent", "assistant" or "bot" is refused.
- When the project has an approvers list, `--by` must be on it.
- Test results fed in by hand with `--results` are refused inside Claude Code. Gates judge only the tests the script ran itself.

## An approval covers exactly what you saw

When the mockup is shown, the factory fingerprints the proposal, the mockup and each screen.
A *fingerprint* is a hash of the content.
`set mock_approved` refuses if anything changed since the version you saw, or if a question is still open.

After approval, the proposal, the research and the mockup are frozen.
Frozen files are hashed when they are frozen. A change by any means stops the next gate or task.
Only a person can reopen them:

```bash
F reopen proposal --by "<you>" --reason "<why>"
```

## Stale approvals

An approval can go stale:

- A decision changed after approval, for example with `clarify answer --change`. The next gate asks you to run `mockup reconfirm` or to ask for a change.
- A UI signature goes stale when a task on that screen is finished after it. `set done` refuses until the screen is signed again.

## From your own terminal

From your own terminal, outside Claude Code, the CLI works as written. You run the gate command yourself, with your name in `--by`.

## In headless runs

Under `claude -p`, the guard's "ask" is a denial. A headless run stops at every human gate.
See [Headless runs]({{ site.baseurl }}{% link guides/headless-runs.md %}).

## Limits

The prompt record is per gate and name, valid for 15 minutes and used once.
If you decline the prompt, the record stays for that window.
See [Known gaps and limits]({{ site.baseurl }}{% link known-gaps.md %}).
