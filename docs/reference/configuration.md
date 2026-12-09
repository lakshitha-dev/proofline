---
title: Configuration
parent: Reference
nav_order: 3
---

# Configuration

This page lists the settings of a Proofline project, what each one does, and the command that writes it.

## Where settings live

Project settings live in one file: `.factory/config.json`.
`factory.py init` creates it. A new file looks like this, plus a `created` time stamp:

```json
{
  "scope_mode": "auto",
  "test_commands": []
}
```

{: .important }
Only `factory.py` writes `.factory/`. Inside Claude Code, the guard denies any other write to that folder. Change settings with the commands on this page.

## Settings at a glance

| Key | What it holds | Written by |
| --- | --- | --- |
| `approvers` | The people who may pass human gates | `F init --approver "<name>"` |
| `test_commands` | How the project runs its tests | `F tests-config` |
| `check_cmd` | A typecheck or build for tasks with no tests | `F tests-config --check-cmd` |
| `smoke` | How to build or start the app | `F smoke-config` |
| `ui` | Where the app runs and where each screen lives | `F ui-config` |
| `quality` | The test-quality gates | `F quality-config` |
| `scope_mode`, `orchestrator_mode` | How the guard treats policy checks | `F guard-config` |
| `task_limits` | The size limits of a task | No command. See below |
| `locator_check` | What the locator check does on a bad match | No command. See below |
| `tracker_url`, `tracker_slug` | The published link of the tracker | `F tracker --url <link> --slug <slug>` |

## Approvers

`approvers` is a list of names. When it is set, the `--by` name of a human gate must be on it.
Each name must be a person. Adding an approver is itself a human gate.

```bash
F init --approver "Your Name"
```

Repeat `--approver` to add more than one person.

## Test commands

`test_commands` is a list. Each entry says how to run one set of tests and where its report lands.

### Presets

```bash
F tests-config --preset dotnet --target tests/MyApp.Tests
F tests-config --preset playwright --dir web
F tests-config --preset vitest
F tests-config --preset jest
F tests-config --preset pytest
```

| Preset | Test levels | Command it records | Report |
| --- | --- | --- | --- |
| `dotnet` | unit, integration, api | `dotnet test {target} --logger "trx;LogFileName=results.trx" --results-directory "{out}"` | TRX |
| `playwright` | e2e, visual | `npx playwright test --reporter=junit --retries=0` | JUnit |
| `vitest` | unit, integration, api | `npx vitest run --reporter=junit --outputFile="{out}/vitest.xml"` | JUnit |
| `pytest` | unit, integration, api | `python -m pytest -q {target} --junitxml="{out}/pytest.xml"` | JUnit |
| `jest` | unit, integration, api | `npx jest --ci --reporters=default --reporters=jest-junit` | JUnit |

`{out}` is a fresh results folder that the factory creates for each test run.
Every preset knows how to select a task's tests by id.

### Your own command

```bash
F tests-config --cmd "<command>" --levels unit,integration --select "<arguments>" --skip "<arguments>"
```

| Placeholder | Where | Filled with |
| --- | --- | --- |
| `{ids_re}` | `--select`, `--skip` | The selected test ids as a regular expression |
| `{not_ids_re}` | `--select`, `--skip` | A regular expression that leaves those ids out |
| `{ids_dotnet}` | `--select`, `--skip` | A `dotnet test --filter` expression |
| `{ids_k}` | `--select`, `--skip` | A pytest `-k` expression |
| `{files}` | the command | The selected test files |
| `{ids}` | the command | The test ids, joined by a pipe character |
| `{port}` | the command | A free port. It is also in the environment variable `PROOFLINE_PORT` |

A command with none of these runs whole. `F doctor` warns about a command that runs whole at every task, and about a duplicate command.

### When a command runs

- A command runs at **task done** for the task's own tests.
- A command whose levels all need a running app (api, e2e, visual) runs once per wave, at the **checkpoint**.
- `--when task` keeps a command at task done. `--when wave` moves it to the checkpoint.

### The check command

`check_cmd` is a cheap check for a task that has no tests, such as a typecheck or a build.

```bash
F tests-config --check-cmd "npx tsc --noEmit"
```

{: .note }
Test commands cannot change while a run's tests are frozen. Change them between runs. Adding a check command is still allowed, because it raises the bar.

## Smoke

`smoke` says how to build or start the app. The checkpoint between waves runs it.

```bash
F smoke-config --cmd "dotnet run --project src/Api" --url http://localhost:5000
```

| Flag | Meaning |
| --- | --- |
| `--cmd` | The build or start command |
| `--url` | A URL that answers when the app is up. With a URL, the factory starts the app, waits for the URL, then stops the app |
| `--dir` | The folder to run the command in. The default is the project root |
| `--timeout` | The time limit |

## UI

`ui` says where the built app runs and which route shows each screen. `ui-check` uses it.

```bash
F ui-config --url http://localhost:5173 --route SCR-1=/leave --route SCR-2=/leave/new
```

| Setting | Flag | Default | Meaning |
| --- | --- | --- | --- |
| `url` | `--url` | none | The base URL of the running app |
| `routes` | `--route SCR-n=/path` | none | The route of each screen |
| `storage_state` | `--storage-state <file>` | none | A saved Playwright session, for apps that need sign-in |
| `widths` | `--widths 1440,768,390` | 1440, 768 and 390 | The widths at which screens are compared |
| `floor` | `--floor 0.8` | 0.8 | The lowest accepted fidelity score |
| `inspector` | `--inspector <path>` or `off` | The inspector bundled with the plugin | The design inspector to run on built screens |

For an app behind sign-in, add `--storage-state auth.json --inspector off`.
Fidelity signs in with the saved session. The design inspector cannot sign in, so the gate warns instead.

Routes are project-wide. Two runs that change the same route share one route map.

## Quality gates

Quality gates are opt-in per project.
Until you record a gate, it is a warning in the pull request, not a pass.
Once recorded, a gate is checked at `set review`.

```bash
F quality-config --show
```

```bash
F quality-config --json '{
  "coverage": {"report": "coverage/coverage.cobertura.xml", "min_line": 80, "min_branch": 70},
  "mutation": {"cmd": "npx stryker run --incremental", "report": "reports/mutation/mutation.json", "min": 70},
  "security": [{"cmd": "semgrep scan --sarif -o semgrep.sarif", "report": "semgrep.sarif"}],
  "flaky_runs": 3, "revert_sample": 2}'
```

| Key | It reads | It refuses when |
| --- | --- | --- |
| `coverage` | Cobertura XML (coverlet, coverage.py) or lcov (c8, istanbul), written by the test commands | Line or branch coverage of the changed lines is under the minimum |
| `mutation` | Stryker's mutation report JSON, or a summary with `killed` and `survived` (mutmut) | The score on the changed files is under the minimum |
| `security` | SARIF from Semgrep, Gitleaks, osv-scanner or CodeQL | Any `error`-level finding, or a `security-severity` of 7 or more |
| `a11y` | axe JSON results the end-to-end tests wrote, for example `{"a11y": {"reports": "web/e2e/a11y"}}` | A serious or critical violation, or a screen with no result |
| `lighthouse` | Lighthouse result JSON from `lhci collect` | A score under the budget, or LCP, CLS, TBT or JS bytes over it |
| `flaky_runs` | A number. The default is 3 | How many times the suite runs at `tests_red` and `review` to find flaky tests |
| `revert_sample` | A number. The default is 2 | How many of the last leaf tasks the revert check covers |

A Lighthouse gate looks like this:

```json
{"lighthouse": {"cmd": "npx lhci collect --url=<url>", "reports": ".lighthouseci",
  "budget": {"performance": 0.9, "accessibility": 0.95, "lcp_ms": 2500, "cls": 0.1, "tbt_ms": 200, "js_kb": 350}}}
```

Three rules apply:

- **Installed means required.** When Stryker or mutmut, `@axe-core/playwright` or `@lhci/cli` is installed in the project, `tests_red` refuses until its gate is recorded.
- **The gates freeze with the tests.** `quality-config` is refused once the tests are red.
- **The revert check** reverts the commits of the last leaf tasks in a throwaway git worktree. Their tests must then fail again.

## Guard modes

Two settings say how strict the guard is with policy checks.

```bash
F guard-config --show
F guard-config --scope-mode deny --by "Your Name"
```

| Key | Values | Default | Meaning |
| --- | --- | --- | --- |
| `scope_mode` | `auto`, `ask`, `deny`, `off` | `auto` | What happens to a write outside the in-progress task's `Files:` list. `auto` denies it for a subagent and warns for the main session |
| `orchestrator_mode` | `deny`, `ask`, `off` | `deny` | What happens when the main session writes code while a full run is open |

Changing a mode is a human gate. `--show` is not.
See [Guard rules]({{ site.baseurl }}{% link reference/guard-rules.md %}).

## Task limits

`task_limits` changes the size limits of a task for one project. The defaults are:

```json
{"task_limits": {"files": 1, "lines": 60, "lines_tolerance": 10, "entry_by_third": 1, "setup_files": 4}}
```

| Key | Default | Meaning |
| --- | --- | --- |
| `files` | 1 | The number of non-test files a code task may touch |
| `lines` | 60 | The number of changed lines a task may have |
| `lines_tolerance` | 10 | The percentage over the line limit that is only a warning |
| `entry_by_third` | 1 | `1` checks that the first route and the first screen come early. `0` turns the check off |
| `setup_files` | 4 | The number of non-test files a `config`, `setup`, `scaffold` or `docs` task may list. `1` restores the one-file rule |

No command writes this key. It is read from `.factory/config.json`, so a person adds it to that file outside Claude Code.

## Locator check

`locator_check` says what the locator check does at `set tests_red`.

| Value | Meaning |
| --- | --- |
| `warn` | The default. A bad match is reported and the gate goes on |
| `refuse` | A locator that matches more than one element stops the gate |
| `off` | The check is skipped |

No command writes this key either. It is `"locator_check": "refuse"` or `"locator_check": "off"` in `.factory/config.json`.

## Role write rules

The guard has a default list of the files each agent may write. See [Agents]({{ site.baseurl }}{% link reference/agents.md %}).
A `roles` object in `.factory/config.json` is merged over those defaults, one agent at a time. Each key is an agent's full name, such as `proofline:reviewer`. Each value is the list of path patterns that agent may write.

Two more lists have defaults in the guard:

| Key | Default | Meaning |
| --- | --- | --- |
| `scope_always_allowed` | `.specclaw/**`, `specs/**`, `**/*.lock`, `package-lock.json` | Paths the scope check always allows |
| `orchestrator_writes` | `specs/**`, `docs/**`, `.specclaw/**`, `**/*.md`, `.taste-skill/**` | Paths the main session may write while a full run is open |

## Environment variables

| Variable | Meaning |
| --- | --- |
| `PROOFLINE_HOME` | The folder for factory-wide lessons. The default is `~/.claude/proofline/` |
| `PROOFLINE_PORT` | A free port, set for test commands |
| `CHROME_PATH` | The path to the browser, when Edge, Chrome or Chromium is not found by name |
| `CLAUDE_PLUGIN_ROOT` | Set by Claude Code. The folder of the installed plugin |

## Prices

The cost report reads `config/prices.json` in the plugin. It holds list prices in USD per million tokens, per model.
