<h1><img src="docs/images/logo.svg" alt="" width="36" height="36" align="top"> Proofline</h1>

**Every change ships with its proof.** · [proofline.click](https://proofline.click) · [Documentation](https://lakshitha-dev.github.io/proofline/)

Proofline is a software factory that runs inside Claude Code as a plugin. You give it a requirement, and it
returns a tested pull request with the evidence that the change works. The requirement can be a chat message,
a GitHub issue or a brief file.

- **Claude does the work** through 11 role agents: analyst, researcher, architect, designer, test-engineer,
  developers, reviewers and more.
- **Python scripts decide when work may move on.** A model cannot talk its way past a gate.
- **You make the decisions that matter.** You answer the open questions, approve a clickable mockup, sign
  each built screen and open the pull request. Every approval is Claude Code's own permission prompt, so a
  model can never approve for you.

**Contents:** [How it works](#how-it-works) · [Key features](#key-features) · [Quick start](#quick-start) ·
[New project](#guide-a-start-a-new-project) · [Existing project](#guide-b-use-it-on-an-existing-project) ·
[A real example](#a-real-example-end-to-end) · [Commands](#commands) · [Reference](#reference) ·
[Known gaps](#known-gaps-stated-not-hidden)

## How it works

### The factory

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img alt="Proofline architecture: you, the Claude Code session with the orchestrator and role agents, the guard hooks, the deterministic scripts, repo state, live knowledge and outside systems" src="docs/images/architecture.png">
</picture>

- **You** bring the requirement and make the approvals.
- **The orchestrator** (`/proofline:factory`) sends each step to a role agent. It never writes the code
  itself, and each agent may write only its own files.
- **Deterministic scripts** (`factory.py` and the checkers) are the only writers of run state. They refuse
  any step that lacks its evidence.
- **The guard hooks** run on every tool call. They deny destructive commands and secret reads, keep approved
  files frozen, and turn your gates into permission prompts. Push, PR and deploy always ask you first.

### From requirement to pull request

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/requirement-to-pr-dark.png">
  <img alt="Pipeline swimlanes across ten stages, from clarify to hand-off, with two human gates: approve the mockup and sign the UI and PR" src="docs/images/requirement-to-pr.png">
</picture>

Each stage moves on only when `factory.py` accepts its evidence. You decide twice: at **Gate 1**, where you
approve the mockup, and at **Gate 2**, where you sign the built UI and open the PR. A failed verify goes back
to the build at most three times before a person is asked. The bottom lane runs throughout the run: every
mistake is logged and fixed, and it becomes a lesson only when you approve it.

The interactive version of these diagrams is `docs/architecture.html`. Open it in a browser and click any
component to trace what it talks to.

## Key features

| | Feature | What it means for you |
| --- | --- | --- |
| 🧪 | **Black-box user-tester** | An agent uses the running app in a browser the way a person would, checks each acceptance criterion and takes screenshots. It is never allowed to read the code. A P0 or P1 it finds stops the review. |
| 🔍 | **Reviewer on a different model** | Two read-only review passes run on a different model from the one that built the code. No pull request is made while a P0 or P1 is open. |
| 🧩 | **Fresh-eyes task critic** | Checks the task list in a new context before any code is written. It looks for tasks that are too big, hidden coupling, and criteria that no task delivers. |
| 🎨 | **UX critic** | Reviews screenshots of the built screens against the mockup. Its notes are advisory and go to the person who signs the UI. |
| 👥 | **Eleven fenced role agents** | Each agent writes only its own files. The test-engineer cannot touch source code, and a developer can edit only its one task file. |
| 🔴 | **Tests first** | Tests are written before the code. They must fail for the right reason, and then they are frozen. Flaky tests are refused. |
| 🧱 | **Small tasks, built in waves** | Each task is one file of at most 60 lines, with one commit. A failing task is retried, then split or tried three ways, then handed to you. |
| 📐 | **Screens checked against the mockup** | Built screens are scored against the approved mockup at desktop, tablet and phone widths, with accessibility checks. You sign each screen. |
| ✋ | **You approve, not the model** | Every approval is Claude Code's permission prompt, naming the gate and the person. A subagent cannot approve. |
| 🛡️ | **Guard on every tool call** | Blocks destructive commands and secret reads, keeps approved files frozen, and asks before any push, PR or deploy. It asks you only for your decisions: policy checks answer the agent, so a run goes on by itself between gates. |
| 🖼️ | **Living mockup** | Each requirement has one clickable mockup at one link. Each change you ask for is answered, and a later change rebuilds only the screens it affects. |
| 📚 | **Research with live docs** | Uses Context7 and the web, with versions cited, so the design uses current libraries. |
| 📦 | **Proof with every PR** | An evidence pack links each acceptance criterion to its tasks, commits, tests and screens, with the cost of the run. |
| 📊 | **Proofline Tracker** | One live page per project, from setup on. It shows every run's phases with time and cost, each agent and its result, the waves, quality, gates, guard decisions and a journal of what happened, plus what needs you now. It updates itself while you watch. |
| 🔁 | **Learns from mistakes** | Every mistake is logged and a lesson is drafted. A lesson becomes active only after you approve it, and every later agent then receives it. |

## Quick start

Allow about 10 minutes. You do steps 1 to 3 once per machine and step 4 once per project.

### 1. Install the prerequisites

| Tool | Required? | Windows | macOS | Ubuntu/Debian |
| --- | --- | --- | --- | --- |
| Claude Code | **required** | `npm i -g @anthropic-ai/claude-code` or the desktop app | same | same |
| Python 3.10+, reachable as **`python`** | **required** (every hook and `factory.py`) | `winget install Python.Python.3.12` (tick "Add to PATH") | `brew install python`, then link `python` | `sudo apt install python3 python-is-python3` |
| git | **required** | `winget install Git.Git` | `xcode-select --install` | `sudo apt install git` |
| GitHub CLI `gh` | optional: issues and PRs | `winget install GitHub.cli` | `brew install gh` | `sudo apt install gh` |
| Node.js 22+ and Edge, Chrome or Chromium | optional: mockup inspector, UI check, fidelity | `winget install OpenJS.NodeJS.LTS` (Edge is built in) | `brew install node` | nodesource or `nvm install 22` |
| jq and the SpecClaw plugin | optional: code-change lane | `winget install jqlang.jq` | `brew install jq` | `sudo apt install jq` |
| Context7 MCP | optional: research with live library docs | connect in Claude Code with `/mcp` | same | same |

The scripts use only the Python standard library, so there is no `pip install` and no venv. You don't need to
check this table by hand: setup (step 4) checks every row and prints the exact fix for anything missing.

### 2. Install the plugin

Inside Claude Code:

```text
/plugin marketplace add lakshitha-dev/proofline
/plugin install proofline@proofline
```

Or from a terminal:

```bash
claude plugin marketplace add lakshitha-dev/proofline
claude plugin install proofline@proofline
```

The plugin installs for your user, so every project can use it. In every project the guard denies
destructive commands and secret reads. It adds the factory rules only in projects you set up.

### 3. Restart Claude Code

Restart Claude Code once so the hooks load.

### 4. Set up your project

```bash
cd path/to/your-project      # must be a git repo (run `git init` first if it is new)
claude
```

```text
/proofline:setup
```

Setup takes four steps:

1. **Checks the machine** (`factory.py doctor`) and prints a table of what is present and what is missing,
   with the fix for each item.
2. **Asks who approves** this project's gates. This must be a person's name, not a team.
3. **Enables the factory** (`factory.py init --approver "<name>"`). This creates a `.factory/` folder and
   leaves your code alone. On a shared repo, ask for `--harden` to also write Claude Code deny rules.
4. **Records the test command.** It detects your stack from `package.json`, `*.csproj`/`*.sln` or
   `pyproject.toml` and proposes the matching preset.

### 5. Check that it worked

- `/plugin` lists **proofline** as enabled.
- `/proofline:setup` ends with **"Ready: every required item is ok."**
- Typing `/proofline:` lists the commands: `factory`, `setup`, `clarify`, `research`, `propose`, `plan`,
  `tests`, `build`, `verify`, `review`, `ship`.

| Problem | Fix |
| --- | --- |
| `marketplace add` fails with a clone error | Check that git is installed and that the machine can reach github.com. |
| Doctor says **plugin hooks MISSING** | Restart Claude Code once. If that doesn't fix it, check that `/plugin` shows proofline as enabled. |
| Doctor says only `python3` is on PATH | Make `python` resolve, for example with `python-is-python3` or a symlink. The hooks call `python`. |
| `/proofline:*` commands are missing after an update | Run `/plugin marketplace update proofline`, then restart. |

**Update:** `/plugin marketplace update proofline`, then restart Claude Code. `/plugin` then shows the new
version (1.9.1). Your `.factory/` settings, runs and lessons carry over.
**Uninstall:** `/plugin uninstall proofline@proofline` and `/plugin marketplace remove proofline`. Your
lessons stay in `~/.claude/proofline/` and in each project's `.factory/`.
**Try it without installing:** clone the repo and run `claude --plugin-dir <clone>/proofline` for one session.

## Guide A: start a new project

Use this guide when the folder is empty or contains only a README.

1. **Create the repo and set up.**
   ```bash
   mkdir leave-app && cd leave-app && git init
   claude
   ```
   ```text
   /proofline:setup
   ```
   With no code yet, setup skips the test command. The test-engineer sets up the test harness during the
   first run. Setup ends with the link to your project's Proofline Tracker; keep it open.
2. **Give it the first requirement.** Write what a user should be able to do, not how to build it:
   ```text
   /proofline:factory A web app where staff request leave and their manager approves or rejects it.
   Stack: .NET 10 API, React front end, Postgres.
   ```
   For a bigger idea, write a brief in `docs/briefs/leave.md` and pass that path instead.
3. **Answer the questions.** The first run asks the most questions, because there are no earlier answers to
   reuse: who the users are, how they sign in, where the app runs, its data, other systems and tenancy. Each
   question offers options and a recommendation, so you can reply "take the recommendation" for most of
   them. Project-wide answers are saved for later runs.
4. **Approve the mockup.** You get one link to a clickable mockup. Ask for changes screen by screen until it
   is right, then say approve.
5. **Let it build.** The run creates the project skeleton, writes the tests, builds in waves and verifies.
   Watch progress on the tracker: phases fill in, running agents tick, and the journal says what happened.
6. **Sign the screens and open the PR.** Work happens on the branch `factory/<slug>`, never on `main`.
7. **Record how to run the app** once it exists (see [step 2 of Guide B](#2-tell-it-how-to-run-your-app)),
   so later runs check that the app boots and match screens against their mockups.

Tip: keep the first requirement small, such as one or two screens. Each later requirement is its own run on
top of the code the first one built.

## Guide B: use it on an existing project

Use this guide when you already have code, tests and an app that runs. Proofline never rewrites your project
to suit itself. It works on a branch and must keep your existing tests green.

### 1. Set up and record your tests

```text
/proofline:setup
```

Setup detects your stack and proposes the test command, which it runs once you agree. `F` stands for
`python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`, and you can simply say these commands in chat:

| Your stack | Command |
| --- | --- |
| .NET (xUnit, NUnit, MSTest) | `F tests-config --preset dotnet --target tests/MyApp.Tests` |
| Playwright end-to-end | `F tests-config --preset playwright --dir web` |
| Vitest or Jest | `F tests-config --preset vitest` (or `--preset jest`) |
| Python | `F tests-config --preset pytest` |
| A typecheck or build for tasks with no tests | `F tests-config --check-cmd "npx tsc --noEmit"` |

At `task done` the factory runs only the task's own tests: a preset selects them by id. A command whose levels
all need a running app (api, e2e, visual) runs once per wave at the checkpoint, which boots the app once for
every done task and leaves out the tests of tasks not built yet where the runner can exclude by exact id.

- **Your own command:** add `--select "<arguments>"` (run only some tests) and `--skip "<arguments>"` (leave
  some out) to `tests-config --cmd`. The arguments may use `{ids_re}` and `{not_ids_re}` (regular expressions),
  `{ids_dotnet}` (a `dotnet test --filter` expression) or `{ids_k}` (a pytest `-k` expression).
- **Inside a command:** `{files}` (the selected test files), `{ids}` (the test ids, joined by `|`) and `{port}`
  (a free port, also `$PROOFLINE_PORT`) are filled in the same way.
- A command with none of these runs whole. `F doctor` lists the commands that run whole at every task.
- Add `"when": "task"` to a command (or `--when task` to `tests-config`) to keep it at task done.

### 2. Tell it how to run your app

A new project gets these settings during its first run. An existing app needs them before its first run:

| What | Command | Why |
| --- | --- | --- |
| How to start the app | `F smoke-config --cmd "dotnet run --project src/Api" --url http://localhost:5000` | Between build waves, the app must boot and every test must still pass |
| Where each screen lives | `F ui-config --url http://localhost:5173 --route SCR-1=/leave --route SCR-2=/leave/new` | Built screens are compared with the approved mockup at 1440, 768 and 390 px |
| If the app needs sign-in | add `--storage-state auth.json --inspector off` to `ui-config` | Fidelity signs in with a saved Playwright session; the design inspector cannot sign in |
| Quality gates (optional) | `F quality-config --json '{...}'` (see `F quality-config --show`) | Coverage, mutation, security, axe and Lighthouse are warnings until you set them, then they are gates |

You can also skip this step. The factory asks for these settings when a run first needs them.

### 3. Start with single phases, which have no gates and no risk

Each phase also works on its own, on the code you already have. Results go to `specs/adhoc-<slug>/`, and
nothing in that folder counts as approved:

```text
/proofline:review                                  # two-pass review of the current branch against main
/proofline:tests src/Leave/LeaveService.cs         # write and run tests for existing code
/proofline:research EF Core row-level security with Postgres
/proofline:propose a self-service leave request screen for staff
/proofline:clarify add payroll approvals           # the questions you'd need answered first
```

This is a good way to see what the factory does before you trust it with a feature.

### 4. Run one real feature through the factory

```text
/proofline:factory Add manager approval to leave requests
/proofline:factory #42                             # a GitHub issue
/proofline:factory docs/briefs/payroll.md          # a brief file
```

Here is how a run behaves on existing code:
- **It works on a new branch,** `factory/<slug>`, with one commit per task. It never commits to `main` and
  never merges.
- **It reuses your code.** A task can declare `Uses: existing:<symbol>`, so it builds on your current
  services instead of writing new ones.
- **Your tests are the safety net.** Your existing tests must pass at every checkpoint between waves. If one
  fails, the next wave does not start.
- **Earlier answers carry over.** Answers that apply to the whole project, such as sign-in, tenancy and
  stack, are reused, so later runs ask fewer questions.
- **Only one run is current per project.** Other open runs stay frozen until you switch back to them.

### A suggested first week

1. Day 1: run `/proofline:setup`, then `/proofline:review` on a branch you already have.
2. Day 2: run `/proofline:tests` on a module with weak coverage.
3. Days 3–5: take one small, real feature (one or two screens) through `/proofline:factory`.
4. Then add `ui-config` and `quality-config`, so later runs are held to the full set of gates.

## A real example, end to end

This example adds **"Leave requests with manager approval"** to an existing .NET + React app that has
already been set up (Guide B, steps 1 and 2). It shows each command you type and what you see in return.

| # | You type or do | What happens | What you see |
| --- | --- | --- | --- |
| 1 | `/proofline:factory Staff request leave; their manager approves or rejects it; HR sees the totals` | Intake reads the request, checks it for injected instructions, and puts it in the code lane on the full pipeline | A short brief: the outcome, draft acceptance criteria and assumptions |
| 2 | Answer the questions in chat, for example "managers are the employee's line manager; take the recommendation for the rest" | Each answer is recorded with your name through a permission prompt. Sign-in and tenancy are already known from earlier runs | Numbered questions (`SQ-n`, `CQ-n`), each with options and a recommendation |
| 3 | Nothing | The researcher checks the current docs for your libraries and cites the versions | `research.md` |
| 4 | Open the mockup link | The architect writes the proposal and the designer builds a clickable mockup with screens `SCR-1` (my requests), `SCR-2` (new request) and `SCR-3` (approvals) | The proposal, with Given/When/Then criteria and edge cases, and one mockup link |
| 5 | "On SCR-3, show the remaining balance next to each request" | Your note is recorded as `FB-1`, and the designer edits the **same** mockup | The same link, now with a banner showing FB-1 on SCR-3 and how it was addressed |
| 6 | "Approve" | A permission prompt records that you approved this exact version | The run goes straight on to planning |
| 7 | Watch the tracker | The architect splits the work into one-file tasks and the task critic checks them. The test-engineer writes failing tests first, then developers build in waves, one commit each | A live page showing waves, tasks, tests passing and the cost so far |
| 8 | Nothing (or answer if asked) | A failing task is retried, then split. Between waves the app must boot and all tests, including your existing ones, must pass | Progress on the tracker, with each agent's result in the journal. You are asked only if a task fails at every rung of the ladder |
| 9 | Open the UI review page and sign each screen | Verify runs: tests, accessibility, fidelity to the mockup at three widths, and the black-box user-tester. The UX critic adds notes | Each built screen side by side with its mockup; you sign with `ui-review sign SCR-1` (or `all`) |
| 10 | Nothing | Two review passes on another model. Each P0 or P1 becomes a fix task that is built and verified like any other task | The review report |
| 11 | Open the PR when asked | Release-docs writes the PR body, the evidence pack and the cost report. The guard asks before the push | `evidence.md`: each criterion traced to its tasks, commits, tests and screens |
| 12 | Merge, then close the run | `set done` waits until every mistake in the run has a lesson you decided on | Lessons to approve or reject; approved lessons reach every later run |

If you change your mind after approving, say so. For example, "make SCR-2 a dialog instead of a page"
records `mockup change`, and only that screen's tasks are rebuilt. The other screens keep their sign-off.

## Commands

### Check where things stand

```text
/proofline:factory status      # stage, waves, open questions, lessons waiting for you
/proofline:factory list        # every run in this project
/proofline:factory lessons     # what the factory has learned here
```

### One phase at a time

Each step of the factory is also its own command.
- **With a run open,** a phase command moves that run one step. If the run is at another stage, it refuses
  and names the right command.
- **With no run open,** it works on existing work and writes to `specs/adhoc-<slug>/`. Standalone mode has no
  human gates, so nothing it makes counts as approved.

| Command | On an open run (state it needs) | With no run |
| --- | --- | --- |
| `/proofline:clarify` | intake | numbered questions and decisions for any requirement |
| `/proofline:research` | clarified | cited research on any topic |
| `/proofline:propose` | researched, proposed | proposal and clickable mockup for a brief, published, not approved |
| `/proofline:plan` | mock_approved | atomic tasks and a task critique for a spec or issue, checked by `checks.py` |
| `/proofline:tests` | tasks_ready | tests for existing code, linted and run |
| `/proofline:build` | tests_red, building | run only: start one with `/proofline:factory` |
| `/proofline:verify` | building (all tasks done), verifying | tests and quality gates on the current branch, report |
| `/proofline:review` | verifying, review | two reviewer passes on any branch or PR, merged report |
| `/proofline:ship` | review, pr_ready | PR body and docs for the current branch; asks before any push |

Examples with no run open:

```text
/proofline:review                          # review the current branch against main
/proofline:tests src/billing/invoice.ts    # write and run tests for existing code
/proofline:propose a self-service leave request screen for staff
/proofline:research Next.js 16 caching for per-tenant data
```

`factory.py phase <name>` makes the decision (it only reads state), and `factory.py status` shows
`next_phase`. A simple-pipeline run has no research, plan or tests phase. Each phase command follows the same
text as the full run (`skills/factory/references/phase-<name>.md`), so the two never drift.

### Everyday commands

In Claude Code, `F` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`. The orchestrator runs these
for you; you can also run them yourself.

| You want to | Command |
| --- | --- |
| See the run and what is next | `F status` · `F list` · `F tracker` (rewrite the tracker; `--show` prints its link) |
| Check this machine again | `F doctor` |
| Pause or stop a run | `F set parked` · `F set abandoned --by "<you>"` |
| Change something already approved | `F reopen proposal --by "<you>" --reason "…"`, then `F impact` shows which tasks rebuild |
| Undo one task's commit | `F task rollback T3 --by "<you>"` |
| Sign the built screens | `F ui-review page`, then `F ui-review sign SCR-1 --by "<you>"` (or `all`) |
| Decide on lessons | `F learn open`, then `F learn approve L-2 --by "<you>"` |
| Compare runs over time | `F scorecard` |

Inside Claude Code, every human gate shows you a permission prompt that names the gate and the approver, and
your click is the approval. The gates are:
- `set approved|mock_approved|done|abandoned`
- `clarify answer|withdraw`
- `ui-review sign`
- `task reset|rollback`
- `learn approve|reject|retire|dismiss`
- `reopen`
- `--ack-flags`

From your own terminal, the CLI works as written:

```powershell
python proofline/scripts/factory.py classify "Make a deck for Friday's review"
python proofline/scripts/factory.py init --approver "Your Name" --harden
python proofline/scripts/factory.py status
```

For unattended runs, see [Headless runs](#headless-runs-claude--p-need-an-allow-list).

## Reference

Everything below is detail for when you need it: the parts and their write rules, every rule the factory
enforces, the learning loop, testing the factory itself, and the known gaps.

### Architecture details

#### Parts and who may write what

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

- **Orchestrator.** The main session dispatches every agent and never writes code while a run is open.
- **Role agents.** Each agent may write only its own files: the test-engineer writes tests, the developer
  writes one task's file, and the reviewer and user-tester write only their reports. The guard enforces
  this with the hook's `agent_type`.
- **`factory.py`.** The state machine. Every move goes through it, and it refuses moves that lack evidence.
  The record keepers write their records only when factory.py calls them; the other scripts only compute
  and judge.
- **Claude artifacts.** The mockup, the UI review page and the Proofline Tracker are published as artifacts,
  each at one link that is updated in place. The tracker is republished from disk whenever it changes, so an
  open page updates by itself.
- **`guard.py`.** Runs on every tool call. It:
  - denies destructive commands and secret reads;
  - keeps frozen files frozen;
  - turns each human gate into a permission prompt that names the gate and the approver.
  - **Asks you only for your decisions:**
    - human gates, push/PR/deploy and changes to settings or hooks;
    - a subagent writing outside its task is denied with the reason, and it reports back;
    - the main session gets a warning instead;
    - `factory.py guard-config --show` prints the modes, and a person can change them with `--by`.

#### The full pipeline and its human gates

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

The red states are human gates: a person enters them through a permission prompt. Answering a blocking
question (`clarify answer`), asking for mockup changes (`mockup reject|change`), agreeing a deviation and
signing a built screen (`ui-review sign`) are human gates too, and the states after them wait for them. The
dotted line is a change after approval: it works from `mock_approved` to `pr_ready` and replays only the
changed screens' tasks. A run can be `parked` from any open state (and resumes there or earlier), or
`abandoned` by a person.

#### How a human gate passes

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

A gate that the prompt never showed is refused. A subagent cannot pass a gate. Typing `--by` by hand is not
approval. A fuller interactive page is at `docs/architecture.html`.

### Upgrading from fde-factory (before 1.6)

The plugin used to be called `fde-factory`. Remove the old one and install Proofline:

```text
/plugin uninstall fde-factory@fde-factory
/plugin marketplace remove fde-factory
/plugin marketplace add lakshitha-dev/proofline
/plugin install proofline@proofline
```

Commands are now `/proofline:<name>` and agents `proofline:<role>`. Projects keep their `.factory/` folder and
open runs unchanged. Factory-wide lessons in `~/.claude/fde-factory/` are still read, with a warning, until you
move the folder to `~/.claude/proofline/`.

## What is in the box

| Part | File | What it does |
| --- | --- | --- |
| Orchestrator skill | `proofline/skills/factory/SKILL.md` | `/proofline:factory <task \| #issue \| path \| status \| list>` |
| Setup | `proofline/skills/setup/`, `scripts/doctor.py` | `/proofline:setup`: machine check with fixes, approver, test command |
| Phase commands | `proofline/skills/<phase>/`, `skills/factory/references/phase-*.md` | `/proofline:clarify` … `ship`: one step of a run, or standalone on existing work |
| Design skill (bundled) | `proofline/skills/design-taste-frontend/` | the designer's art direction and browser inspector (MIT, Leonxlnx/taste-skill; see its NOTICE) |
| Lanes | `proofline/skills/factory/references/lanes.md` | code-change (SpecClaw), prototype, screenshot, deck, research, doc, ops |
| Role agents | `proofline/agents/*.md` | intake-analyst, researcher, architect, task-critic, designer, developer, test-engineer, user-tester, ux-critic, reviewer, release-docs |
| Gate checkers | `proofline/scripts/checks.py` | research, proposal (FR/AC/EC, G/W/T), one-file tasks with contracts, plan critique, test plan coverage (property, 401/403/tenant rows) |
| Build engine | `proofline/scripts/build.py` | context packs, line budget, commit per task, escalation ladder, split, best-of-N worktrees, smoke boot |
| Test quality | `proofline/scripts/quality.py` | mutation (Stryker/mutmut), coverage (Cobertura/lcov) on changed lines, SARIF, test lint |
| UI evidence | `proofline/scripts/ui.py`, `fidelity.mjs` | design tokens (W3C DTCG), raw-value and microcopy lint, axe and Lighthouse reports, fidelity of built screens to the approved mockup (Edge over DevTools, no npm) |
| Test runner | `proofline/scripts/test_results.py` | runs the project's tests (one run at a time on the machine, the whole process tree stopped on timeout, old reports refused), reads JUnit/TRX, judges red (for the right reason), green and waves by test id, finds flaky tests |
| Guard | `proofline/hooks/guard.py` | PreToolUse: destructive commands, secrets, `.factory/` single writer, role write policy, SpecClaw task scope, shell-redirect bypass |
| Ledger | `proofline/hooks/ledger.py` | SubagentStop/Stop: agent, model, tokens, tool calls per run; refreshes the tracker |
| Tracker | `proofline/scripts/tracker.py` | the project and run model and the live page; `hooks/tracker_nudge.py` reminds the orchestrator to republish it |
| State machine | `proofline/scripts/factory.py` | intake, lanes, gates (`--by`, `--evidence`), 3-loop cap |
| Cost report | `proofline/scripts/cost.py` | per-agent tokens and USD from the ledger |
| Proof and progress | `proofline/scripts/report.py` | traceability (AC → task → commit → test → evidence), the PR evidence pack, the scorecard across runs, change-request impact |

## The full pipeline (code changes of size M/L)

```
intake -> clarified [you answer the blocking questions] -> researched -> proposed -> [you approve the mockup]
       -> tasks_ready -> tests_red -> building (task start/done per task) -> verifying
       -> [you sign the UI review] -> review -> pr_ready -> [you open the PR] -> done
```

Work lives in `specs/<NNN-slug>/`: `research.md`, `proposal.md`, `mockup/index.html` (+ `brief.md`,
`inspect/report.json`), `tasks.md`, `testplan.md`, `verify-report.md`, and six records the script writes and
the guard keeps you and the agents from editing: `clarifications.md`, `decisions.md`, `options-pack.md`,
`approval.md`, `feedback.md`, `ui-review.md`. Every version of the mockup you were shown is kept privately in
`.factory/runs/<id>/mockup/v<N>/`.

### From requirement to approved mockup (ported from SpecClaw)

1. **Clarify.** The intake-analyst judges a fixed bank of 15 standard questions
   (`skills/factory/references/clarify-bank.md`: users and roles, sign-in, where it lives, data, other systems,
   personal data, tenancy, ...) and extracts the requirement's own. Each gets a permanent id (`SQ-n`, `CQ-n`);
   the bank's type, blocking flag, options and default come from the file, never from the model.
   `factory.py clarify draft` refuses a draft that skips a bank question. You answer with
   `clarify answer SQ-001="..." --by <you>` (a permission prompt). `set clarified` waits for every blocking
   answer. Project-wide answers (sign-in, tenancy, stack, ...) carry into later runs.
2. **Ask, don't guess.** Research, architect and designer raise a question (`PQ-n`, triggers T1–T7 in
   `clarify-triggers.md`) instead of assuming. An open `PQ` blocks mockup approval.
3. **Client decision paper.** `options-pack.md` lists only the pending blocking questions in plain words, with
   options and a recommendation, plus what is already decided and by whom. Publish it for a client.
4. **Proposal.** Must name every decided and every open question by id. Screens have permanent `SCR-n` ids.
5. **Mockup brief.** `mockup/brief.md` maps each screen to its anchor in the mockup and its ACs, with review
   points a person checks by looking. Every `[UI]` AC must be on a screen; vague review points are refused.
6. **Approval binds to what you saw.** `set proposed --url` fingerprints the proposal, the mockup and each
   screen, and keeps a snapshot of that version. `mock_approved` refuses if anything changed since, or if a
   question is still open, and writes `approval.md`.
7. **UI review.** After the build you sign each screen against its review points (`ui-review sign`);
   `set done` waits for it. Approved files are frozen by the guard; only a human can
`factory.py reopen proposal|tests`. Tell the factory how to run your tests once:
`factory.py tests-config --preset dotnet --target tests/App.Tests` and `--preset playwright --dir web`.

### The living mockup

A requirement has **one mockup and one link**, from the first draft to the signed UI. People keep the link
they were sent; it always shows the current version.

```mermaid
flowchart LR
    shown["proposed<br/>vN at the link"] -->|"mockup reject<br/>FB-n per screen"| revise["designer edits<br/>index.html in place"]
    revise -->|"mockup stamp<br/>same link"| shown
    shown -->|"set mock_approved"| plan["plan, tests, build"]
    plan -->|"mockup change"| shown
    plan -->|"mockup conflict"| decide{"you decide"}
    decide -->|"change"| shown
    decide -->|"deviation / keep"| plan
    plan -->|"ui-review: accept-built"| plan
```

- **Asking for changes.** `factory.py mockup reject --by <you> --screen SCR-2 --text "…"` records each note as
  `FB-n` in `feedback.md`; screens you did not mention are marked OK in that version. The designer edits
  `mockup/index.html` in place and answers every note in `brief.md` (`ADDRESSES`, or `DECLINED` with a
  reason). `mockup stamp` puts a revision banner at the top of the page: the version, each note and its
  answer, and any screen that changed without being asked. The gate refuses a note with no answer, or a
  screen marked addressed that did not change; a screen nobody asked about that changed only warns.
- **Per-screen fingerprints.** Each screen's part of the page (its anchor, its state anchors, and the shared
  styles and tokens) is hashed. That is how the factory knows which screens changed between versions.
- **Approve, and the run continues** to planning without asking again. The third rejection of the same
  screen logs a `revision-loop` incident and suggests a call or a clarify question.
- **Changing your mind later.** `mockup change` works from approval up to `pr_ready`. It unfreezes only the
  proposal, research and mockup, does not count as a build loop, and replays only the UI tasks of screens
  whose mockup changed. Sign-offs of other screens stay.
- **The build finds a screen cannot be built as drawn.** The developer stops with `mockup_infeasible`; the
  factory records `mockup conflict` and you choose: change the mockup, accept a **deviation** for that screen
  (fidelity is reported, not enforced, and the UI review shows it), or keep it and retry.
- **You prefer what was built.** At the UI review, `mockup accept-built SCR-n` makes the designer update only
  that screen from the built screenshots; the version goes up and you sign it again.
- **Fix tasks.** Findings from verify, review or the user test become tasks: `task add --fix P1-2 --file …
  --acs AC-3`. `set verifying` waits for them, and a P0/P1 counts as closed only when its fix task is done.
- **Stale approvals.** A decision changed after approval (`clarify answer --change`) makes the approval stale;
  the next gate asks you to `mockup reconfirm` or ask for a change. A UI signature goes stale when a task on
  that screen is finished after it.

## Rules the factory enforces with code, not prompts

| Rule | Where |
| --- | --- |
| No build before a human approves the plan | `factory.py set approved --by <human>` |
| No review without a passing verify report; no PR without a review report | `--evidence` checks |
| At most 3 build/verify loops, then park and ask | `MAX_BUILD_LOOPS` |
| Destructive commands denied; push, PR and deploy ask a human | `guard.py` R1, R2 |
| Secrets never read or written, by tool or shell | `guard.py` R3 |
| Reviewer and test-engineer cannot edit source | `guard.py` R5, using the hook's `agent_type` |
| Writes outside the in-progress task's `Files:` are denied for a subagent and warned for the main session (`guard-config` can make them ask, deny or off) | `guard.py` R6 |
| Untrusted intake text is fenced, scanned, and never gets the ops lane | `factory.py intake` |
| No proposal without cited, versioned research; no mockup with an inspector FAIL | `checks.py` |
| Path first: in a plan of four waves or more, the first route and the first screen exist within the first third of the waves, unless a person accepts a late one with a reason | `checks.py tasks`, `set tasks_ready --ack-late-entry --by` |
| An API or browser test is mapped to a task that can reach the route or the screen it tests | `checks.py testplan` |
| A code task touches one non-test file; a setup task (`config`, `setup`, `scaffold`, `docs`) up to `setup_files` (4), and then under the line budget | `checks.py tasks`, `task done` |
| Page-level locators of the red browser tests are counted in the approved mockup before the freeze (reported; `"locator_check": "refuse"` stops the gate on a double match) | `locators.py`, `locators.mjs`, `set tests_red` |
| Tasks are micro: one behaviour in **one non-test file**, a `Kind:`, AC-covered, no cycles or wave collisions | `checks.py tasks` |
| One-file tasks connect through contracts: each `Provides:` has one owner, each `Uses:` resolves to a task it depends on (or `existing:`), and the provided symbol exists at done | `checks.py tasks`, `task done` |
| A fresh-context plan critic reviews every task; an open P0 or a critique older than tasks.md stops `tasks_ready` | `checks.py critique` |
| A task changes at most 60 non-test lines (setup, config, scaffold, migration exempt), measured from git at done | `build.done_problems` |
| The developer works from a context pack only the factory writes (its file, ACs, tests, contracts with snippets, screen, library notes, lessons, earlier attempts) | `task start`, guard R10 |
| Failures climb a ladder: retry with the failure, then split or best-of-3 in worktrees, then a human | `task retry/split/bestofn`, `task reset` (human gate) |
| One commit per task on a run branch `factory/<slug>` (never main); a human can revert one task | `task done`, `task rollback` (human gate) |
| A later wave starts only after a checkpoint: the app boots and every test of the work done so far still passes | `factory.py checkpoint`, `task start` |
| No PR while the review has an open P0/P1, asks for changes, or lacks two independent passes | `set pr_ready` |
| Tests exist before code, fail first **for the right reason** (not a compile error, failed import, refused connection or broken fixture), and are frozen afterwards | `set tests_red`, guard R7 |
| Tests that change result between runs are refused as flaky (3 runs at red and review; Playwright retries 0) | `test_results.flaky` |
| Tests with no assertion, constant asserts, fixed sleeps or `.only`/`.skip` are refused | `quality.py testlint` |
| `[RULE]` ACs need a property test; every non-public endpoint needs 401/403 rows, and other-tenant rows when the proposal mentions tenants | `checks.py testplan` |
| A task's own unit tests are frozen when it is done | `task done` |
| A task is done only when its mapped tests pass; review only when every planned test passes | `task done`, `set review` |
| Review needs changed-line coverage, a mutation score, clean SARIF scans and a revert check, once configured; the gates freeze with the tests | `quality_gate`, `quality-config` |
| A test-quality tool that is installed (Stryker, mutmut, `@axe-core/playwright`, `@lhci/cli`) must have its gate before tests are red | `detect_tools`, `set tests_red` |
| A mockup comes with W3C design tokens and uses only them; UI code uses only them too (no raw hex, px spacing or fonts) | `ui.py tokens/rawlint`, `set proposed`, `task done` |
| Words a person can act on: no bare "Submit", "Click here", "Something went wrong", Title Case or placeholder text in the mockup or UI tasks | `ui.py copy` |
| Every screen declares its empty, loading and error states (or says why not); each state has an e2e or visual test, each screen a keyboard test | `checks.py brief/testplan` |
| Review needs a fresh `ui-check`: each built screen matches the approved mockup at 1440/768/390 (text, actions, layout; floor 0.8) and the inspector finds 0 FAIL | `factory.py ui-check`, `ui_gate` |
| Review needs axe results with no serious/critical violation per screen, and the Lighthouse budget, once configured | `quality_gate` |
| A black-box user-tester uses the built app; it can never read the code, and its open P0/P1 stop review | guard R11, `ui_gate` |
| Signing every screen freezes the Playwright screenshot baselines | `ui-review sign` |
| The PR carries an evidence pack the factory wrote from what it ran: per AC its tasks, commits, tests, results and screens | `set pr_ready` → `evidence.md` |
| A change request rebuilds only what it touches: done tasks of changed ACs or edge cases reopen, kept work must stay green | `reopen proposal`, `set tasks_ready/tests_red` |
| A task cannot be started again once it is done (only a person rolls it back) | `task start` |
| A lesson broken twice can become a lint a person approves; every later task done runs it | `learn enforce --pattern`, `task done` |
| Every mistake is logged; a lesson is active only after a human approves it; a run is not done while a mistake has no lesson | `factory.py learn`, `set done` |
| Only the factory writes the lesson stores | `guard.py` R4 |
| A human gate passes only through Claude Code's permission prompt: the guard asks the person, denies subagents, and `factory.py` refuses a gate the prompt never showed; `--by` must be a person (and on the `approvers` list when set) | `guard.py` R8, `human_gate.py` |
| Gates judge only tests the script ran itself; hand-fed `--results` are refused inside Claude Code | `guard.py` R8, `results_for` |
| Frozen files are hashed when frozen; a change by any means (interpreter, editor, script) stops the next gate or task | `freeze_hashes`, `check_frozen` |
| Writes hidden in `python -c`, `node -e` or `[IO.File]::` one-liners go through the same write rules | `guard.py` shell parsing |
| Parallel `task done` and lesson ids never lose or share an update (mkdir lock, optimistic run writes, retried replace) | `statelock.py` |
| Every open run stays frozen, not just the current one | `guard.py` `open_runs` |
| Every standard question is judged; blocking ones are answered by a named person before research; agent questions block approval | `clarify.py`, `set clarified`, `set mock_approved` |
| An approval covers exactly the version shown; screens, review points and the UI sign-off are checked by script | `checks.py brief`, `signoff.py` |
| Rendered records (clarifications, decisions, options pack, approval, UI review) are never edited by hand | `guard.py` R10 |
| Every task has a test, except `Kind: config/setup/scaffold/docs` | `checks.py testplan`, `task done` |
| Injection text in research or the proposal stops its gate until a human accepts it | `doc_flags`, `--ack-flags` |
| The main session does not write code while a full run is open (denied with the reason: dispatch a developer task) | `guard.py` orchestrator rule |
| Claude Code settings, `.mcp.json` and git hooks (which could switch the guard off) ask a human | `guard.py` R9 |
| Grep cannot read secrets; `init --harden` adds Claude Code `permissions.deny` rules as a second layer | `guard.py` R3, `factory.py init` |
| Files no task declares are reported at `task done` (a warning, not a block) | `scope_drift` |

## Learning loop

The factory keeps a traceable log of what went wrong and what it learned, so a mistake is fixed once and
not made again.

1. **Incident.** `factory.py` logs one by itself when it refuses a state change, a task's tests fail, the
   build loops back, the human asks for a revision, or approved work is reopened. The orchestrator logs
   the rest (guard denials, mistakes the human points out, an agent's `Self-fixed:` lines):
   `learn incident --kind … --message …`.
2. **Self-fix.** The orchestrator fixes the cause itself within the retry limits.
3. **Proposed lesson.** One imperative rule with what went wrong, the root cause, the fix, the agents it
   applies to and the incidents it came from: `learn propose …`. The script refuses secrets, injected
   instructions, and near-duplicates (those are recorded as `learn repeat L-n` instead).
4. **Human approval.** The orchestrator asks you (approve, approve with your wording, or reject). Only
   `learn approve L-n --by <name>` makes a lesson active.
5. **Applied.** When a factory agent starts, the SubagentStart hook (`hooks/subagent_start.py`) adds its
   approved lessons to its context and logs the hand-off against the run (`learn rules --for <agent>`
   prints the same list).
6. **Broken again?** `learn repeat` counts it, and the lesson is flagged to become a scripted check
   (guard rule or gate): `learn enforce L-n --check … --by <name>`. If a line pattern catches the mistake,
   the lesson becomes a lint: `--pattern "<regex>" --files "<glob>" --message "<how to fix it>"`, run by
   every later `task done` (and by `learn lint <file>`).

## Seeing progress and proof

- **Proofline Tracker** (`.factory/tracker.html`, one per project): published once at setup and kept live
  from then on.
  - **Who writes it:** `factory.py` rewrites it after every change, and the agent hooks rewrite it when an
    agent starts and stops. The orchestrator republishes it from disk when a hook says it changed, and the open
    page updates by itself, keeping your tab and filters.
  - **Project home:** setup, every run, totals, standalone work and what needs you, each with the exact
    command.
  - **A run:** a progress line with its gates, then tabs:
    - Timeline: each phase's time and cost;
    - Agents: model, tokens, cost and result for each agent;
    - Build: the waves;
    - Quality;
    - What happened: the journal of issues, accuracy misses, wins and notes;
    - Control: gates, guard decisions, questions and lessons;
    - Traceability.
  - **Commands:** `factory.py tracker` rewrites it, `tracker --show` prints its link, and `factory.py note`
    adds a journal line. It replaces Mission Control (`mission` is an alias).
- **Evidence pack** (`specs/<change>/evidence.md`, written at `set pr_ready`): what each AC is proven by.
- **Scorecard** (`factory.py scorecard`, `.factory/scorecard.md`): first-try pass rate, escalations,
  splits, lines per task, rework, coverage, mutation, accessibility, fidelity, user-test findings and cost
  per AC for every full run, and the latest run against the earlier average.
- **Change requests**: `factory.py impact` shows what an edited proposal changes and which done tasks it
  reopens.

| Store | Ids | Scope |
| --- | --- | --- |
| `.factory/learnings.jsonl`, `.factory/incidents.jsonl`, `.factory/LEARNINGS.md` | `L-n`, `I-n` | this project |
| `~/.claude/proofline/learnings.jsonl` + `LEARNINGS.md` (or `$PROOFLINE_HOME`; the pre-1.6 `~/.claude/fde-factory/` is still read) | `G-n` | every project |

Both logs are append-only; `LEARNINGS.md` is regenerated from them on every change.
`F set done` refuses while the run has an incident with no lesson, repeat or dismissal, or a lesson waiting
for you. Only you dismiss an incident (`learn dismiss I-n[,I-m] --reason … --by <you>`). Refusals while a
document is being drafted close themselves when that gate passes, and the same refusal repeated in a run
is counted on one incident. Commands: `learn open | list | show L-n | approve | reject | retire | dismiss`.

## Headless runs (`claude -p`) need an allow-list

In print mode any tool call that needs approval is simply denied, so the run stops at its first
`factory.py` call. Allow the shells and agent tools explicitly. On Windows, include **PowerShell** as well
as Bash, because Claude may pick either:

```powershell
claude -p "/proofline:factory <requirement>" --permission-mode acceptEdits `
  --allowedTools "Bash,PowerShell,Read,Write,Edit,Glob,Grep,Agent,Skill,WebSearch,WebFetch,mcp__claude_ai_Context7__resolve-library-id,mcp__claude_ai_Context7__query-docs" `
  --max-budget-usd 15 --output-format json
```

The guard still runs on every call, so destructive commands, secrets and frozen files stay blocked. A
headless run stops at every human gate by design: the guard's "ask" is a denial under `-p`, so nobody can
approve a mockup, a lesson or `done` from print mode. Approve from an interactive session or your own
terminal, then resume.

## Known gaps (stated, not hidden)

- **The locator check sees only what the mockup shows and only calls on `page`.** A locator behind a helper
  or a page object, stored in a variable or chained is reported as not checked. An element that exists
  only in the built app cannot be counted. It reports by default and does not refuse.
- **The hooks call `python`.** A machine with only `python3` on PATH (common on macOS and Linux) runs no
  guard until `python` resolves; `factory.py doctor` reports it with the fix. There is no launcher yet.
- **Standalone phases have no human gates.** A `/proofline:propose` or `/proofline:review` with no run open
  writes drafts to `specs/adhoc-<slug>/`; nothing there is approved, frozen or signed. Approval happens only
  in a run.
- **The bundled design skill adds 2.5 MB** to every install and is updated from upstream by hand.
- **The tracker updates only while the Claude Code session runs.** The orchestrator republishes it; once the
  session closes, the page stays at its last version and says the session is not running. While the
  orchestrator waits on a foreground agent, the page file is current but is republished only at the next tool
  call.
- **The tracker shows the journal to everyone the artifact is shared with.** Journal text is screened for
  secrets and injection, but issues and notes are written in plain words. Share the link only with people who
  may read them.
- **The name.** An unrelated AI pull-request review product is also called Proofline (proofline.sh).
- **Native Windows has no Claude Code sandbox.** The guard parses tool calls; it cannot see what a program
  does once it runs. An agent that writes a script file and then runs it, or builds a command from string
  pieces, is not stopped by parsing. What still holds: frozen-file hashes (any change stops the next
  gate), the human-gate record (a gate the prompt never showed is refused), the audit log, and the
  reviewer. For unattended runs use WSL2 or a devcontainer with the sandbox on.
- **An agent that evades the parser *and* clears `CLAUDECODE` from its environment** can pass a human
  gate. The guard denies the plain ways to clear it; the rest needs OS isolation.
- **The prompt record is per gate and name, valid 15 minutes, used once.** If you decline the prompt, the
  record stays for that window.
- **Grep over a folder** may still read a `.env` inside it; the guard checks the path and the glob only.
- **Change-request impact compares words, by id.** Rewording an AC counts as a change and reopens its
  tasks; moving a behaviour to a new AC id counts as one removed and one added. A change to the data model
  or design with no AC or edge-case change reopens nothing: reopen tasks by hand (`task rollback`).
- **Screen fingerprints follow anchors.** A screen's hash covers its anchor element, its state anchors and the
  shared styles, so a change to a shared token marks every screen changed, and markup outside any anchor is
  not tracked per screen. The designer explains such changes with `CHANGED:` lines.
- **Overlap between runs only warns.** Two open runs showing the same screen title or route get a warning at
  `set proposed` and `set mock_approved`; nothing orders them. `ui-config` routes are project-wide, so two
  runs that change the same route share one route map.
- **Comments on the published mockup are read, not synced.** The orchestrator reads them with the artifact
  comment tool and records only what the person confirms; a comment nobody confirms is not a feedback item.
- **The scorecard counts only what the factory recorded.** Cost per AC needs the ledger hooks; runs from
  before 1.5 have no task stats. It compares runs of different sizes as they are.
- **Lesson lints match one line at a time** with a regular expression; a mistake spread over lines needs a
  guard rule or gate instead.
  `factory.py init --harden` adds `Read(./.env*)` deny rules, which Claude Code applies best-effort to
  Grep and Glob.
- **Best-of-N and the revert check use git worktrees without `node_modules` or build output.** When the
  project's test commands cannot run there, the revert check is skipped with a warning (not a pass), and
  every best-of-N attempt fails its tests, so none wins and the task goes to a person. Give such projects a
  test command that installs or links dependencies first.
- **"Wrong reason" is a list of patterns** (compile, import, connection, browser, fixture). A harness failure
  with an unusual message can still pass as red; the test lint and the reviewer are the second line.
- **Fidelity is a structural score, not a pixel diff.** It matches visible text, actions by role and name,
  and where blocks sit. It does not judge colour or spacing; the token lint, the inspector and the person
  signing the UI review do. It compares each screen's default state only.
- **The taste inspector cannot sign in.** Screens behind sign-in are checked by fidelity (which loads a
  Playwright storage state) but the inspector sees the sign-in page; set `ui-config --inspector off` for such
  apps and the gate warns instead.
- **The user-tester's black box is best effort.** The guard denies Read, Grep and cat-style shell reads outside
  `specs/`; a script it writes and runs could still read files. Its findings are still checked by people.
- **The token and microcopy lints are pattern-based.** They read CSS, HTML and JSX text, not computed styles;
  a value built at runtime passes them.
- **Quality gates are opt-in per project.** Until `quality-config` records them, coverage, mutation and
  security are warnings in the PR, not passes.
- **The smoke URL mode stops the app with `taskkill /T` on Windows** and a process group kill elsewhere; an
  app that detaches from its parent may keep running.
- **Hook failures fail open, loudly, outside factory projects.** Inside a factory project the guard
  denies write and shell calls on an internal error. If `python` itself is missing the hook cannot run at
  all; Claude Code 2.1.295+ supports `"onFailure": "block"` on the hook for teams that prefer a hard stop
  (not set by default, because the plugin is installed for every project).

## Known limits (MVP)

- The ledger needs session persistence; `claude -p --no-session-persistence` leaves no transcript to read.
- Shell write detection is best effort (redirects, tee, cp/mv, sed -i, PowerShell writers). Use
  `scope_mode: "deny"` in `.factory/config.json` for stricter runs.
- Haiku 5.5 bills prompts over 100k tokens at a higher rate; `config/prices.json` uses the base rate.
- One current run per project (`current_run`); other open runs stay frozen and in scope, and `intake`
  warns about them. Parallelism is inside a run (waves).
