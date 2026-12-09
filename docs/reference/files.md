---
title: Files the factory writes
parent: Reference
nav_order: 7
---

# Files the factory writes

This page lists the files and folders that Proofline creates, where they live, and who writes each one.

There are three places:

| Place | What it holds |
| --- | --- |
| `specs/` in your project | The work of each run: proposal, mockup, tasks, test plan, reports |
| `.factory/` in your project | Run state, settings, logs and lessons |
| `~/.claude/proofline/` in your home folder | Lessons that apply to every project |

## The change folder: `specs/<NNN-slug>/`

A full run gets a numbered change folder, such as `specs/001-leave-requests/`.

### Files the agents write

| File | Written by | What it is |
| --- | --- | --- |
| `research.md` | researcher | Cited research with library versions |
| `proposal.md` | architect | Requirements, acceptance criteria, edge cases, data model and screens |
| `mockup/index.html` | designer | The one clickable mockup |
| `mockup/brief.md` | designer | Each screen's anchor, acceptance criteria, review points and states |
| `mockup/tokens.json` | designer | The design tokens, in W3C format |
| `mockup/inspect/report.json` | the design inspector | The inspector's findings. It must have 0 FAIL |
| `tasks.md` | architect | The atomic tasks. The task markers are written only by `factory.py task` |
| `task-critique.md` | task-critic | The plan critique, with ranked findings |
| `split-<T>.md` | architect | Smaller tasks that replace a task that failed twice |
| `testplan.md` | test-engineer | The test plan: which test proves which acceptance criterion |
| `verify-report.md` | test-engineer | The result of verify |
| `user-test.md`, `user-test/` | user-tester | What happened when the app was used, with screenshots |
| `ux-critique.md` | ux-critic | Advisory notes on the built screens |
| `review-pass-1.md`, `review-pass-2.md`, `review-report.md` | reviewer | The two review passes and the merged report |

### Records the script writes

`factory.py` writes these files from its own state. The guard keeps you and the agents from editing them.

| File | What it is |
| --- | --- |
| `clarifications.md` | Every question |
| `decisions.md` | What was decided, by whom and when |
| `options-pack.md` | A decision paper in plain words: the pending blocking questions, with options and a recommendation, plus what is already decided |
| `approval.md` | One row per screen with its status, plus the version history |
| `feedback.md` | Each change you asked for on the mockup, as `FB-n` |
| `ui-review.md`, `ui-review.html` | The UI sign-off record, and the page that shows mockup and built screen side by side |
| `packs/<T>.md` | The context pack of one task |
| `locator-check.json` | The count of each page-level locator in the approved mockup |
| `evidence.md` | The evidence pack for the pull request |

## Standalone work: `specs/adhoc-<slug>/`

A phase command with no run open writes here.
Nothing in this folder is approved, frozen or signed.
See [Running one phase at a time]({{ site.baseurl }}{% link guides/one-phase-at-a-time.md %}).

## Run state: `.factory/`

Only `factory.py` and the plugin's hooks write this folder.

| File or folder | What it is |
| --- | --- |
| `config.json` | The project settings. See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}) |
| `current_run` | The id of the current run |
| `runs/<id>/` | One folder per run |
| `runs/<id>/run.json` | The run's state |
| `runs/<id>/intake.md` | The requirement as it came in, fenced as data |
| `runs/<id>/mockup/v<N>/` | A private snapshot of every mockup version you were shown |
| `runs/<id>/journal.jsonl` | The run's journal |
| `runs/<id>/agents.jsonl` | A log of agent starts |
| `runs/<id>/test-results*.json` | Test results of the run |
| `ledger.jsonl` | Agent, model, tokens and tool calls, for the cost report |
| `audit.jsonl` | The guard's log |
| `human-asks.jsonl` | The record of each human-gate prompt |
| `incidents.jsonl`, `learnings.jsonl` | The append-only logs of incidents and lessons |
| `LEARNINGS.md` | The readable trail of lessons, regenerated on every change |
| `decisions.json` | Project-wide decisions that carry into later runs |
| `tracker.html` | The Proofline Tracker page |
| `scorecard.md` | The scorecard across runs |
| `.gitignore` | Keeps transient files out of git |

`init` writes a `.gitignore` inside `.factory/` that ignores `current_run`, `audit.jsonl.1`, `*.tmp`, `tmp/` and `.lock/`.

## Your home folder: `~/.claude/proofline/`

| File | What it is |
| --- | --- |
| `learnings.jsonl`, `LEARNINGS.md` | Factory-wide lessons, with ids `G-n` |

Set the environment variable `PROOFLINE_HOME` to use another folder.
The folder from before version 1.6, `~/.claude/fde-factory/`, is still read, with a warning.

## Other places

| Place | When |
| --- | --- |
| The git branch `factory/<slug>` | Every full run. One commit per task. The factory never commits to `main` and never merges |
| `.worktrees/<T>-<n>/` | During a best-of-N attempt on a failing task |
| `.taste-skill/` | Working files of the bundled design skill |
| `.claude/settings.json` | Only with `init --harden`, which adds deny rules |
| Your test folders | The tests the test-engineer writes |
| `*-snapshots/` | Playwright screenshot baselines. They freeze when every screen is signed |

## Published pages

Three pages are published as Claude artifacts, each at one link that is updated in place:

- the mockup;
- the UI review page;
- the Proofline Tracker.
