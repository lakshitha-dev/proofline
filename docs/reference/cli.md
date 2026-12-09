---
title: factory.py CLI reference
parent: Reference
nav_order: 2
---

# `factory.py` CLI reference

This page lists every subcommand of `factory.py`, with its arguments, its flags and one example.
`factory.py` is the command-line tool behind Proofline. It is the only writer of run state.

## How to call it

Inside Claude Code:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" <command> [arguments]
```

This site writes that as `F <command>`.

From your own terminal, in a clone of the repository:

```bash
python proofline/scripts/factory.py <command> [arguments]
```

The script uses only the Python standard library. It works on Windows, macOS and Linux.

### Global flag

| Flag | Meaning |
| --- | --- |
| `--cwd <path>` | The project folder to work in. The default is the current folder. Put it before the command |

### Output

Most commands print JSON. A refused command prints an error like this on standard error and exits with a non-zero code:

```json
{"ok": false, "error": "<the reason>"}
```

### Human gates

Some commands are human gates. They need `--by "<a person's name>"`.
Inside Claude Code the guard turns them into a permission prompt, and the script checks that the prompt really happened.
They are marked **human gate** below. See [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}).

---

## Setup and machine

### `doctor`

Shows what this machine has and lacks, per phase, with the fix for each item. Exits with code 1 while a required item is missing.

| Flag | Meaning |
| --- | --- |
| `--json` | Print the result as JSON |

```bash
F doctor
```

### `init`

Enables the factory in the current project. Creates `.factory/` with `config.json`.

| Flag | Meaning |
| --- | --- |
| `--approver "<name>"` | A person who may pass human gates. Repeatable. **Human gate** |
| `--harden` | Add `permissions.deny` rules for secrets and `.factory/` to `.claude/settings.json` |

```bash
F init --approver "Your Name" --harden
```

### `guard-config`

Shows or changes how the guard treats policy checks.

| Flag | Meaning |
| --- | --- |
| `--show` | Print the current modes |
| `--scope-mode <mode>` | One of `auto`, `ask`, `deny`, `off`. **Human gate** |
| `--orchestrator-mode <mode>` | One of `deny`, `ask`, `off`. **Human gate** |
| `--by "<name>"` | The person who sets the mode |

```bash
F guard-config --show
```

---

## Starting and routing a run

### `classify`

Prints the lane, the size and any injection flags for a piece of text. Writes no state.

| Argument | Meaning |
| --- | --- |
| `<text>` | The requirement text |

```bash
F classify "Make a deck for Friday's review"
```

### `intake`

Creates a run. Reads the source, scans it for injection, and picks the lane, the size and the pipeline.

| Argument or flag | Meaning |
| --- | --- |
| `<source>` | Requirement text, `#123` for a GitHub issue, an issue URL, or a file path |
| `--title <T>` | A title for the run |

```bash
F intake "#42"
```

### `lane`

Overrides the lane the rules picked. The override is logged.

| Argument or flag | Meaning |
| --- | --- |
| `<run>` | The run id |
| `<lane>` | The new lane |
| `--reason <R>` | Why. Required |

```bash
F lane <run-id> prototype --reason "this is a clickable demo, not a code change"
```

### `pipeline`

Changes a run's pipeline to `full` or `simple`.

| Argument or flag | Meaning |
| --- | --- |
| `<pipeline>` | `full` or `simple` |
| `--reason <R>` | Why |
| `--run <id>` | The run. The default is the current run |
| `--by "<name>"` | The person who approves it. For a size M or L change, only a person can approve the simple pipeline. **Human gate** |

```bash
F pipeline simple --reason "a one-line label fix"
```

### `phase`

Says whether a phase command is in run mode or standalone mode, and whether it may work now. Reads only.

| Argument or flag | Meaning |
| --- | --- |
| `<name>` | One of `clarify`, `research`, `propose`, `plan`, `tests`, `build`, `verify`, `review`, `ship` |
| `--run <id>` | The run. The default is the current run |

```bash
F phase review
```

The JSON answer has the fields `mode`, `ok`, `why` and `next`.

---

## Seeing where a run stands

### `status`

Shows the current run, or a named run, as JSON. The output includes `next_phase`.

| Argument | Meaning |
| --- | --- |
| `<run>` | Optional run id |

```bash
F status
```

### `list`

Lists the runs in this project. Takes no arguments.

```bash
F list
```

### `report`

Prints the ledger and the cost report for a run, as Markdown.

| Argument | Meaning |
| --- | --- |
| `<run>` | Optional run id |

```bash
F report
```

### `trace`

Prints the traceability chain as JSON: requirement, acceptance criterion, task, commit, test, result, evidence.

| Flag | Meaning |
| --- | --- |
| `--run <id>` | The run |

```bash
F trace
```

### `impact`

Shows what an edited proposal changes against the approved one: acceptance criteria, edge cases and screens, and which done tasks reopen.

| Flag | Meaning |
| --- | --- |
| `--run <id>` | The run |

```bash
F impact
```

### `tracker`

Writes the Proofline Tracker page, `.factory/tracker.html`. `mission` is an alias of `tracker`.

| Flag | Meaning |
| --- | --- |
| `--show` | Print the tracker's published link |
| `--url <link>` | Record the published link |
| `--slug <slug>` | Record the published page's slug |
| `--run <id>` | The run |

```bash
F tracker --show
```

### `scorecard`

Writes `.factory/scorecard.md`: accuracy, quality and cost per acceptance criterion across runs.

| Flag | Meaning |
| --- | --- |
| `--json` | Print the result as JSON |

```bash
F scorecard
```

### `note`

Adds one line to the run's journal. The journal is the tracker's "What happened" tab.

| Flag | Meaning |
| --- | --- |
| `--kind <kind>` | One of `issue`, `accuracy`, `win`, `note`. The default is `note` |
| `--text <T>` | The line |
| `--agent <role>`, `--task <T>`, `--result <R>` | Record an agent's result instead. `--agent` and `--result` go together |
| `--phase <name>` | The phase the line belongs to |
| `--run <id>` | The run |

```bash
F note --kind issue --text "The smoke check timed out on the first try"
```

A line that looks like it contains a secret is refused.

### `attach`

Stores a file, such as a brief or a report, in the run folder.

| Argument or flag | Meaning |
| --- | --- |
| `<file>` | The file to store |
| `--run <id>` | The run |
| `--name <N>` | The name to store it under |

```bash
F attach docs/briefs/leave.md
```

---

## Moving a run

### `set`

Moves a run through the state machine. It refuses a move that skips a gate or lacks evidence.

| Argument or flag | Meaning |
| --- | --- |
| `<run>` | Optional run id. The default is the current run |
| `<state>` | The state to move to |
| `--by "<name>"` | The person, for a human gate |
| `--evidence <path>` | The report a state needs: the verify report for `review`, the review report for `pr_ready` |
| `--note <N>` | A note, such as what failed or the PR URL |
| `--url <link>` | The published mockup link, for `proposed` |
| `--ack-flags` | A person accepts injection flags in the research or the proposal. **Human gate** |
| `--ack-late-entry` | For `tasks_ready`: a person accepts a plan whose first route or screen comes late. Needs `--by` and `--reason`. **Human gate** |
| `--reason <R>` | Why, for `--ack-late-entry` |
| `--specclaw-change <name>` | Records a SpecClaw change name on the run |
| `--results <file>` | A test-results file to judge instead of running tests. Refused inside Claude Code |
| `--locators-from <file>` | For `tests_red`: captured locator counts. Refused inside Claude Code |

```bash
F set mock_approved --by "Your Name"
```

The states of the full pipeline are `intake`, `clarified`, `researched`, `proposed`, `mock_approved`, `tasks_ready`, `tests_red`, `building`, `verifying`, `review`, `pr_ready` and `done`.
The simple pipeline uses `approved` in place of `mock_approved` and has no `researched`, `tasks_ready` or `tests_red`.
Both have `parked` and `abandoned`.

The states `mock_approved`, `approved`, `done` and `abandoned` are **human gates**.

What each state checks:

| State | It needs |
| --- | --- |
| `clarified` | Every standard question judged. No blocking or raised question open |
| `researched` | `research.md` has sources and versioned recommendations |
| `proposed` | `proposal.md` passes its checks and carries every clarify id. The mockup brief names each screen. The inspector report has 0 FAIL. With open feedback, every item is answered |
| `mock_approved` | No open blocking or raised question. Nothing changed since it was shown |
| `tasks_ready` | `tasks.md` is atomic, the path comes first, and the task critique covers every task with no open P0 |
| `tests_red` | The test plan covers every acceptance criterion. New tests fail for the right reason. Old tests pass |
| `review` | Every planned test passes, every task is done, the quality gates pass, and for screens a fresh `ui-check` and a user test with no open P0 or P1 |
| `pr_ready` | A review report with two passes, no open P0 or P1, and a verdict that does not ask for changes |
| `done` | Every screen signed. No incident without a lesson, and no lesson waiting for you |

### `reopen`

Opens approved, frozen work for change. **Human gate.**

| Argument or flag | Meaning |
| --- | --- |
| `<what>` | `proposal` or `tests` |
| `--by "<name>"` | The person |
| `--reason <R>` | Why |
| `--run <id>` | The run |

```bash
F reopen proposal --by "Your Name" --reason "The approval rule changed"
```

---

## Questions and decisions

### `clarify`

Works on the numbered question and decision record.

| Action | What it does |
| --- | --- |
| `draft` | Turns the intake-analyst's clarify block into `clarifications.md`, `decisions.md` and `options-pack.md` |
| `raise` | Records an agent's question (`PQ-n`) instead of a guess. It blocks mockup approval |
| `answer` | Records answers as `ID="answer"` pairs. **Human gate** |
| `withdraw` | Withdraws questions by id. **Human gate** |
| `show` | Prints the record |

| Flag | Used with | Meaning |
| --- | --- | --- |
| `--from <file>` | `draft`, `raise` | The JSON file to read. `-` reads standard input for `draft` |
| `--by "<name>"` | `answer`, `withdraw` | The person who decided |
| `--change` | `answer` | Record a new decision over an old one. The old one stays in the history |
| `--reason <R>` | `withdraw` | Why the question no longer matters |
| `--open` | `show` | Show only open questions |
| `--title`, `--source`, `--trigger`, `--blocks`, `--finding`, `--default`, `--options`, `--type`, `--candidates` | `raise` | The parts of a raised question. `--trigger` is one of T1 to T7. `--options` takes choices separated by a pipe character |
| `--run <id>` | all | The run |

```bash
F clarify answer SQ-001="Staff sign in with the company account" CQ-002=default --by "Your Name"
```

An answer of `default` accepts the question's labelled default.

---

## The mockup and the UI review

### `mockup`

Works on the one live mockup: feedback, changes after approval, conflicts and deviations.

| Action | What it does |
| --- | --- |
| `reject` | The person asks for changes to what was shown. **Human gate** |
| `stamp` | Writes the revision banner into `index.html` |
| `diff` | Shows which screens changed and what is still open |
| `change` | A change after approval, from `mock_approved` to `pr_ready`. **Human gate** |
| `conflict` | Records that a screen cannot be built as drawn. With `--keep --by`, the person keeps the mockup. **Human gate** with `--keep` |
| `deviation` | The built screen may differ from the mockup. **Human gate** |
| `accept-built` | The mockup follows the built screen. **Human gate** with `--by` |
| `reconfirm` | The approval still stands after a clarify answer changed. **Human gate** |

| Argument or flag | Meaning |
| --- | --- |
| `<screens>` | For `deviation` and `accept-built`: one or more `SCR-n` |
| `--screen <SCR-n>` | The screen a note is about. Repeatable. `ALL` means every screen. `change` also takes `NEW` |
| `--text <T>` | What to change. Repeatable, one per `--screen` |
| `--from <file>` | A JSON file of `{screen, text}` items |
| `--by "<name>"` | The person |
| `--note <N>` | For `conflict` and `deviation`: the detail |
| `--task <T>` | For `conflict`: the task that reported it |
| `--keep` | For `conflict`: keep the mockup as drawn |
| `--url <link>` | For `accept-built`: the link after the updated mockup is published |
| `--run <id>` | The run |

```bash
F mockup reject --by "Your Name" --screen SCR-2 --text "Show the remaining balance next to each request"
```

### `ui-config`

Records where the built app runs and which route shows each screen.

| Flag | Meaning |
| --- | --- |
| `--url <U>` | The base URL of the running app |
| `--route SCR-n=/path` | The route of one screen. Repeatable |
| `--storage-state <file>` | A saved Playwright session, for apps that need sign-in |
| `--widths <list>` | The widths to check, such as `1440,768,390` |
| `--floor <score>` | The lowest accepted fidelity score, between 0 and 1. The default is 0.8 |
| `--inspector <path>` | The path to `inspect.mjs`, or `off` |
| `--show` | Print the current settings |

```bash
F ui-config --url http://localhost:5173 --route SCR-1=/leave --route SCR-2=/leave/new
```

The widths and the floor cannot change once the tests are frozen.

### `ui-check`

Scores each built screen against the approved mockup at each width, and runs the design inspector on the built screens.

| Flag | Meaning |
| --- | --- |
| `--run <id>` | The run |
| `--from <dir>` | Captured snapshots. Refused inside Claude Code |

```bash
F ui-check
```

### `ui-review`

Writes the UI review page, or signs built screens against the approved mockup.

| Action | What it does |
| --- | --- |
| `page` | Writes `ui-review.html`: mockup and built screen side by side, with every check |
| `sign` | Signs screens. **Human gate** |

| Argument or flag | Meaning |
| --- | --- |
| `<screens>` | For `sign`: `SCR-n`, several separated by commas, or `all` |
| `--by "<name>"` | The person who signs |
| `--not-ok` | The screen does not match |
| `--note <N>` | What differs |
| `--run <id>` | The run |

```bash
F ui-review sign SCR-1,SCR-2 --by "Your Name"
```

---

## Tasks and the build

### `task`

Works on the tasks of a run.

| Action | What it does |
| --- | --- |
| `list` | Lists the tasks |
| `start <T>` | Starts a task. Its dependencies must be done and the checkpoint after the earlier waves must have passed. Writes the task's context pack |
| `done <T>` | Finishes a task. Its mapped tests must pass, it must be within the line budget, and everything in `Provides` must exist. Makes one commit |
| `retry <T>` | After 1 failure: a fresh pack with the failure in it |
| `split <T> --from <file>` | After 2 failures: the architect's smaller tasks replace it |
| `bestofn <T> prepare` | After 2 failures: prepares 3 attempts in git worktrees |
| `bestofn <T> pick` | Picks the winning attempt |
| `fail <T>` | Marks a task as failed |
| `pack <T>` | Writes the task's context pack |
| `reset <T>` | A person gives a failed task another try. **Human gate** |
| `rollback <T>` | A person undoes a done task's commit. **Human gate** |
| `add --fix` | Adds a fix task after a send-back |

| Flag | Meaning |
| --- | --- |
| `--by "<name>"`, `--reason <R>` | For `reset` and `rollback` |
| `--from <file or finding>` | For `split`: the new tasks file. For `add --fix`: the finding it fixes |
| `--scores <list>` | For `bestofn pick`: scores per attempt, such as `1=0.9,2=0.4` |
| `--n <number>` | For `bestofn prepare`: the number of attempts |
| `--fix`, `--file <F>`, `--acs <AC-n>`, `--title <T>`, `--test <id>`, `--kind <K>` | For `add`: the fix task's file, acceptance criteria, title, test id and kind |
| `--results <file>` | A test-results file to judge. Refused inside Claude Code |
| `--run <id>` | The run |

```bash
F task done T3
```

### `smoke-config`

Records how to build or start the app for the smoke check.

| Flag | Meaning |
| --- | --- |
| `--cmd "<command>"` | The build or start command. Required |
| `--url <U>` | A URL that answers when the app is up |
| `--dir <folder>` | The folder to run the command in |
| `--timeout <seconds>` | The time limit |

```bash
F smoke-config --cmd "dotnet run --project src/Api" --url http://localhost:5000
```

### `smoke`

Builds or starts the app and checks that it answers.

| Flag | Meaning |
| --- | --- |
| `--run <id>` | The run |

```bash
F smoke
```

### `checkpoint`

Runs between waves: the smoke check, then every test of the tasks done so far.
A task in a later wave can start only after a passing checkpoint.

| Flag | Meaning |
| --- | --- |
| `--run <id>` | The run |
| `--results <file>` | A test-results file to judge. Refused inside Claude Code |

```bash
F checkpoint
```

---

## Tests and quality

### `tests-config`

Records how this project runs its tests. Test commands cannot change once a run's tests are frozen.

| Flag | Meaning |
| --- | --- |
| `--preset <name>` | One of `dotnet`, `playwright`, `vitest`, `pytest`, `jest` |
| `--target <path>` | The test project or path, for a preset |
| `--dir <folder>` | The folder to run the command in |
| `--cmd "<command>"` | Your own test command, instead of a preset |
| `--levels <list>` | The test levels the command covers, separated by commas. The default for `--cmd` is `unit` |
| `--report <format>` | The report format. The default for `--cmd` is `junit` |
| `--results-glob <glob>` | Where the command writes its reports. The default is `{out}/*.xml` |
| `--select "<arguments>"` | Arguments that run only some tests, such as `--grep {ids_re}` |
| `--skip "<arguments>"` | Arguments that leave some tests out, such as `--grep-invert {ids_re}` |
| `--when <when>` | `task` or `wave`: when the command runs |
| `--check-cmd "<command>"` | A typecheck or build for tasks with no tests |
| `--show` | Print the recorded test commands |

```bash
F tests-config --preset playwright --dir web
```

### `quality-config`

Records the project's test-quality gates. They are checked at `set review`. They cannot change once the tests are red.

| Flag | Meaning |
| --- | --- |
| `--json '<object>'` | The gates to record. Allowed keys: `coverage`, `mutation`, `security`, `a11y`, `lighthouse`, `flaky_runs`, `revert_sample` |
| `--show` | Print the current gates |

```bash
F quality-config --json '{
  "coverage": {"report": "coverage/coverage.cobertura.xml", "min_line": 80, "min_branch": 70},
  "mutation": {"cmd": "npx stryker run --incremental", "report": "reports/mutation/mutation.json", "min": 70},
  "security": [{"cmd": "semgrep scan --sarif -o semgrep.sarif", "report": "semgrep.sarif"}],
  "flaky_runs": 3, "revert_sample": 2}'
```

See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}) for what each gate reads and when it refuses.

---

## Lessons

### `learn`

Works on incidents and human-approved lessons.

| Action | What it does |
| --- | --- |
| `open` | Lists the incidents and lessons that wait for a decision |
| `list` | Lists the lessons |
| `show <L-n>` | Shows one lesson |
| `incident` | Logs an incident |
| `propose` | Drafts a lesson from one or more incidents |
| `approve <L-n>` | Makes a lesson active. **Human gate** |
| `reject <L-n>` | Rejects a lesson. **Human gate** |
| `retire <L-n>` | Retires a lesson. **Human gate** |
| `dismiss <I-n>` | Closes incidents without a lesson. Several ids are separated by commas. **Human gate** |
| `repeat <L-n>` | Records that a lesson was broken again. Needs `--incident` |
| `enforce <L-n>` | Records the scripted check of a lesson, or makes it a lint. **Human gate** |
| `rules` | Prints the approved lessons for one agent |
| `lint <file>` | Runs the lesson lints on a file |

| Flag | Meaning |
| --- | --- |
| `--by "<name>"`, `--reason <R>` | For the human gates |
| `--kind <kind>`, `--message <M>`, `--ref <ref>` | For `incident`. Kinds: `refused`, `task`, `rework`, `revision`, `revision-loop`, `reopen`, `guard`, `human`, `other` |
| `--incident <I-n>` | For `propose` and `repeat`: the incident ids |
| `--what`, `--cause`, `--fix`, `--rule` | For `propose`: what went wrong, the root cause, the fix and the rule. `--rule` on `approve` sets your own wording |
| `--applies-to <agents>` | For `propose`: the agents the lesson applies to |
| `--tags <list>`, `--evidence <path>` | For `propose`: optional tags and a path to evidence |
| `--scope <scope>` | For `propose`: `project` or `factory`. `factory` means every project |
| `--distinct` | For `propose`: skip the check for a similar existing lesson |
| `--check <name>` | For `enforce`: the name of the scripted check |
| `--pattern <regex>` | For `enforce`: a regular expression a line must not match |
| `--files <globs>` | For `enforce`: the files the lint reads, separated by commas |
| `--for <agent>` | For `rules`: the agent |
| `--json` | Print the result as JSON |
| `--run <id>` | The run |

```bash
F learn approve L-2 --by "Your Name"
```
