---
title: Evidence
parent: Concepts
nav_order: 5
---

# Evidence: the tracker, the evidence pack and the scorecard

This page explains the three places where Proofline shows its progress and its proof.

| What | Where | When it is written |
| --- | --- | --- |
| Proofline Tracker | `.factory/tracker.html`, one per project | After every change, from setup on |
| Evidence pack | `specs/<change>/evidence.md`, one per run | At `set pr_ready` |
| Scorecard | `.factory/scorecard.md`, one per project | When you run `F scorecard` |

## The Proofline Tracker

The tracker is one live page per project. It is published once at setup and kept live from then on.

### What it shows

**The project home** shows setup, every run, totals, standalone work and what needs you. Each item that needs you comes with the exact command.

**A run** shows a progress line with its gates, then these tabs:

- **Timeline:** each phase's time and cost.
- **Agents:** the model, tokens, cost and result for each agent.
- **Build:** the waves.
- **Quality.**
- **What happened:** the journal of issues, accuracy misses, wins and notes.
- **Control:** gates, guard decisions, questions and lessons.
- **Traceability.**

### Who writes it

- `factory.py` rewrites the page after every command that changes something.
- The agent hooks rewrite it when an agent starts and when it stops.
- The orchestrator republishes it from disk when a hook says it changed.

The open page then updates by itself. It keeps your tab and your filters.

### Commands

```bash
F tracker            # rewrite the tracker page
F tracker --show     # print its link
F note --kind issue --text "<what went wrong>"    # add a line to the journal
```

The journal kinds are `issue`, `accuracy`, `win` and `note`.

### Limits

- The tracker updates only while the Claude Code session runs. Once the session closes, the page stays at its last version and says the session is not running.
- The tracker shows the journal to everyone the page is shared with. Share the link only with people who may read it.

## The evidence pack

The evidence pack is `specs/<change>/evidence.md`.
The factory writes it from what it ran. It is not written by a model from memory.

For each acceptance criterion, it lists:

- the tasks and their commits;
- the tests and their results;
- the screens, with fidelity and sign-off;
- the quality gates.

The pull request carries the evidence pack in its body, with the cost of the run.

To see the same chain as JSON:

```bash
F trace
```

The chain is: requirement, acceptance criterion, task, commit, test, result, evidence.

## The cost report

Hooks record each agent, its model, its tokens and its tool calls in a ledger.
`F report` prints the ledger and the cost of a run as Markdown.

```bash
F report
```

Prices come from `config/prices.json` in the plugin. They are list prices in USD per million tokens.

## The scorecard

The scorecard compares runs over time.

```bash
F scorecard
```

It writes `.factory/scorecard.md`. For every full run it shows:

- first-try pass rate, escalations and splits;
- lines per task and rework;
- coverage, mutation, accessibility and fidelity;
- user-test findings;
- cost per acceptance criterion.

It also shows the latest run against the earlier average.

The scorecard counts only what the factory recorded. It compares runs of different sizes as they are.

## Change requests

When you edit an approved proposal, `F impact` shows what the edit changes and which done tasks it reopens.

```bash
F reopen proposal --by "<you>" --reason "<why>"
F impact
```

A change request rebuilds only what it touches.
Done tasks of changed acceptance criteria or edge cases reopen. Kept work must stay green.
