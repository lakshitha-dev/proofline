---
title: Commands
parent: Reference
nav_order: 1
---

# Commands

This page lists the slash commands that Proofline adds to Claude Code, and the everyday `factory.py` commands behind them.
A *slash command* is a command you type in Claude Code that starts with `/`. Each Proofline slash command is a skill of the plugin.

## The slash commands

| Command | Argument | What it does |
| --- | --- | --- |
| `/proofline:setup` | optional `--harden` | Checks the machine, records the approver, enables the factory and records the test command |
| `/proofline:factory` | a requirement, `#<issue>`, an issue URL, a path to a brief, `status`, `list` or `lessons` | Runs a requirement through the factory end to end, stopping at human gates |
| `/proofline:clarify` | requirement text, a path to a brief, or `#<issue>` | Turns a requirement into numbered questions with decisions |
| `/proofline:research` | a topic or question | Cited research from Context7, the web and the repository |
| `/proofline:propose` | brief text or a path to a brief | A proposal and a clickable mockup |
| `/proofline:plan` | a path to a spec or proposal, or `#<issue>` | Atomic tasks and a task critique |
| `/proofline:tests` | a path to code or a feature, and optionally a path to a spec | Tests written from acceptance criteria |
| `/proofline:build` | none | Builds an open run's tasks wave by wave. Run mode only |
| `/proofline:verify` | optional branch | Runs every test and the configured quality gates, and writes a verify report |
| `/proofline:review` | optional branch or PR number | Two independent reviewer passes, merged into one report |
| `/proofline:ship` | optional branch | Prepares the hand-off: docs, changelog and a PR body. Asks before any push |

The plugin also bundles a design skill, `design-taste-frontend`. The designer agent uses it to build and inspect the mockup.

## Check where things stand

```text
/proofline:factory status      # stage, waves, open questions, lessons waiting for you
/proofline:factory list        # every run in this project
/proofline:factory lessons     # what the factory has learned here
```

## Start a run

```text
/proofline:factory Add manager approval to leave requests
/proofline:factory #42
/proofline:factory docs/briefs/payroll.md
```

If a run is already open, the factory asks whether to resume it or to start a new one.

## One phase at a time

Each phase command works on an open run, or on existing work when no run is open.
See [Running one phase at a time]({{ site.baseurl }}{% link guides/one-phase-at-a-time.md %}) for the two modes and the states each command needs.

## Everyday `factory.py` commands

`F` means `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`.

| You want to | Command |
| --- | --- |
| See the run and what is next | `F status`, `F list` |
| Rewrite the tracker page, or print its link | `F tracker`, `F tracker --show` |
| Check this machine again | `F doctor` |
| Pause a run | `F set parked` |
| Stop a run for good | `F set abandoned --by "<you>"` |
| Change something already approved | `F reopen proposal --by "<you>" --reason "<why>"`, then `F impact` shows which tasks rebuild |
| Undo one task's commit | `F task rollback T3 --by "<you>"` |
| Sign the built screens | `F ui-review page`, then `F ui-review sign SCR-1 --by "<you>"` (or `all`) |
| Decide on lessons | `F learn open`, then `F learn approve L-2 --by "<you>"` |
| Compare runs over time | `F scorecard` |

Every subcommand and flag is in the [`factory.py` CLI reference]({{ site.baseurl }}{% link reference/cli.md %}).

## From your own terminal

Outside Claude Code, call the script by its path. From a clone of the repository:

```powershell
python proofline/scripts/factory.py classify "Make a deck for Friday's review"
python proofline/scripts/factory.py init --approver "Your Name" --harden
python proofline/scripts/factory.py status
```

## Commands before version 1.6

Before 1.6 the plugin was called `fde-factory`. Commands are now `/proofline:<name>` and agents are `proofline:<role>`.
See [Updating]({{ site.baseurl }}{% link updating.md %}).
