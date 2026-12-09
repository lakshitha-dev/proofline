---
title: The learning loop
parent: Concepts
nav_order: 6
---

# The learning loop

This page explains how Proofline records a mistake, turns it into a lesson, and hands that lesson to later runs.
The aim is that a mistake is fixed once and not made again.

## The six steps

1. **Incident.** An *incident* is a logged mistake. `factory.py` logs one by itself when it refuses a state change, a task's tests fail, the build loops back, you ask for a revision, or approved work is reopened. The orchestrator logs the rest, such as guard denials and mistakes you point out.
2. **Self-fix.** The orchestrator fixes the cause itself, within the retry limits.
3. **Proposed lesson.** A *lesson* is one imperative rule. It comes with what went wrong, the root cause, the fix, the agents it applies to and the incidents it came from. The script refuses lessons that contain secrets or injected instructions. It also refuses a lesson that looks like an existing one.
4. **Human approval.** The orchestrator asks you. You can approve, approve with your own wording, or reject. Only your approval makes a lesson active.
5. **Applied.** When a factory agent starts, a hook adds its approved lessons to its context. The hand-off is logged against the run.
6. **Broken again?** If the same mistake happens again, the lesson is counted as repeated. It is then flagged to become a scripted check.

## You decide on every lesson

A proposed lesson is not active.
The factory never approves a lesson on your behalf.

```bash
F learn open                                   # incidents and lessons that wait for you
F learn approve L-2 --by "<you>"
F learn approve L-2 --by "<you>" --rule "<your wording>"
F learn reject L-3 --by "<you>" --reason "<why>"
```

Sometimes there is nothing to learn, for example after a network outage. Only you can close an incident without a lesson:

```bash
F learn dismiss I-4 --by "<you>" --reason "<why>"
```

## A run is not done while a mistake is open

`F set done` refuses while the run has:

- an incident with no lesson, repeat or dismissal; or
- a lesson waiting for you.

Two things reduce the noise:

- Refusals while a document is still being drafted close themselves when that gate passes.
- The same refusal repeated in a run is counted on one incident.

## From a lesson to a check

A written rule that did not hold needs a script.
When a lesson is broken again, it can become a check that a person approves:

```bash
F learn enforce L-2 --check "<rule name>" --by "<you>"
```

If a line pattern catches the mistake, the lesson becomes a *lint*, which is an automatic check on source lines:

```bash
F learn enforce L-2 --check "<rule name>" --pattern "<regex>" --files "<glob>" --message "<how to fix it>" --by "<you>"
```

Every later `task done` runs the lint on the task's files. You can also run it on one file:

```bash
F learn lint <file>
```

Lesson lints match one line at a time.

## Where lessons are stored

| Store | Ids | Scope |
| --- | --- | --- |
| `.factory/learnings.jsonl`, `.factory/incidents.jsonl`, `.factory/LEARNINGS.md` | `L-n`, `I-n` | This project |
| `~/.claude/proofline/learnings.jsonl` and `LEARNINGS.md` (or the folder in `$PROOFLINE_HOME`) | `G-n` | Every project |

Both logs are append-only. `LEARNINGS.md` is regenerated from them on every change.
It is the readable trail: the incident, the cause, the fix, the rule, who approved it, which runs and agents received it, and whether it was broken again.

Only the factory writes the lesson stores. The guard denies any other write.

## Commands

```text
/proofline:factory lessons     # what the factory has learned here
```

```bash
F learn list
F learn show L-2
F learn rules --for orchestrator   # the lessons one agent receives
F learn retire L-2 --by "<you>" --reason "<why>"
```

The full list of `learn` actions is in the [`factory.py` CLI reference]({{ site.baseurl }}{% link reference/cli.md %}).
