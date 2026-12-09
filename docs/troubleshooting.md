---
title: Troubleshooting and FAQ
nav_order: 7
---

# Troubleshooting and FAQ

This page lists common problems with their fixes, then answers common questions.

Start with the machine check. It names each missing item and its fix:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" doctor
```

Inside Claude Code you can say "run the Proofline doctor", or run `/proofline:setup` again.

## Install and setup

| Problem | Fix |
| --- | --- |
| `marketplace add` fails with a clone error | Check that git is installed and that the machine can reach github.com. |
| Doctor says **plugin hooks MISSING** | Restart Claude Code once. If that does not fix it, check that `/plugin` shows proofline as enabled. |
| Doctor says only `python3` is on PATH | Make `python` resolve. On Debian or Ubuntu, install `python-is-python3`. On macOS or Linux, you can add a symlink: `sudo ln -s "$(command -v python3)" /usr/local/bin/python`. Then restart Claude Code. |
| Doctor never prints anything | `python` itself is missing, so the script cannot run. Install Python 3.10 or later, put it on PATH as `python`, then restart Claude Code. |
| Doctor says Python is old | Install Python 3.10 or later and put it first on PATH. |
| `/proofline:` commands are missing after an update | Run `/plugin marketplace update proofline`, then restart. |
| Setup refuses the approver name | The approver must be a person's name. A team, a company or "Claude" is refused. |
| Doctor says the browser is missing | Install Microsoft Edge, Google Chrome or Chromium, or set `CHROME_PATH` to its executable. |
| Doctor says Node is missing or old | Install Node.js 22 LTS or later. Until then, mockups and the UI check do not run. |
| Doctor says another test run is active | One test run happens at a time on the machine. This project's runs wait for it. It ends by itself. |

## During a run

| Problem | Fix |
| --- | --- |
| The guard denied a call | Read the reason. The agent must change its approach. Retrying the same call does not help. |
| A phase command refuses and names another command | The run is at another stage. Use the command it names, or check with `/proofline:factory status`. |
| A frozen file needs to change | Only a person can reopen it: `F reopen proposal --by "<you>" --reason "<why>"`, or `reopen tests`. |
| "frozen files changed after they were approved" | Something edited a frozen file outside the guard. Restore it with `git checkout -- <file>`, or reopen it as above. |
| `research.md` or `proposal.md` is flagged for injection | Look at the flagged lines. Remove them, or accept them as a person: `F set <state> --ack-flags --by "<you>"`. |
| An agent reports that a write was out of scope | The file is not in the task's `Files:` list. The orchestrator adds the file to a task or splits the task. |
| A task keeps failing | The ladder handles it: retry, then split or three attempts, then you. You decide with `F task reset <T> --by "<you>" --reason "<why>"`. |
| `set mock_approved` refuses | A blocking or raised question is still open, or something changed after the version you saw. Answer the question, or look at the mockup again. |
| `set tests_red` warns about locators | A locator matches more than one element, or none, in the mockup. The test-engineer fixes the tests and the gate runs again. |
| `set tests_red` refuses a red test | The test fails for the wrong reason, such as a compile error, a failed import, a refused connection or a broken fixture. Or the test is flaky. |
| `set review` refuses on quality | It lists surviving mutants or tests that prove nothing. Reopen the tests as a person, and the test-engineer adds tests. |
| `ui-check` fails | It lists what is missing or moved. The run goes back to building with a fix task. |
| The build went back to building three times | The loop limit is 3. The run is parked and you are asked. |
| `set done` refuses | A screen is unsigned or its signature is stale, or an incident has no lesson, or a lesson waits for you. Run `F learn open`. |
| You were not asked, but the run stopped in `claude -p` | A headless run stops at every human gate. Approve from an interactive session, then resume. See [Headless runs]({{ site.baseurl }}{% link guides/headless-runs.md %}). |
| The tracker page does not update | It updates only while the Claude Code session runs. `F tracker --show` prints its link. `F tracker` rewrites the page. |
| Research says the Context7 quota is used up | The researcher carries on with web search. A free key at context7.com lifts the quota. |
| A session was closed in the middle of a run | Open Claude Code in the project again. The session-start hook prints the open run. Continue with `/proofline:factory status`. |

## Questions

### Do I need to install Python packages?

No. The scripts use only the Python standard library. There is no `pip install` and no virtual environment.

### Does Proofline change my code during setup?

No. Setup creates a `.factory/` folder and leaves your code alone.
With `--harden`, it also adds deny rules to `.claude/settings.json`.

### Does it commit to `main`?

No. Work happens on the branch `factory/<slug>`, with one commit per task. It never commits to `main` and never merges.

### Can the model approve its own work?

No. Every approval is Claude Code's permission prompt, naming the gate and the person. A subagent cannot approve, and `factory.py` refuses a gate that the prompt never showed.
See [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}).

### Will it push or open a pull request by itself?

No. The guard asks you before any push, pull request or deploy. It denies `gh pr merge`.

### Can I use one part without a full run?

Yes. Each phase is its own command and works on existing code.
See [Running one phase at a time]({{ site.baseurl }}{% link guides/one-phase-at-a-time.md %}).

### Can I run two requirements at once?

Only one run is current per project. Other open runs stay frozen until you switch back to them.
Work runs in parallel inside a run, in waves.

### How do I pause or stop a run?

```bash
F set parked
F set abandoned --by "<you>"
```

A parked run can resume where it was, or earlier.

### How do I change something I already approved?

For the mockup, say what to change. This records a `mockup change`, and only the changed screens' tasks are rebuilt.
For the proposal, reopen it, then check the impact:

```bash
F reopen proposal --by "<you>" --reason "<why>"
F impact
```

### What does a run cost?

The tracker shows the cost so far, per phase and per agent. `F report` prints the cost table for a run.
For a headless run, `--max-budget-usd` sets a limit.

### Where are my lessons kept when I uninstall?

They stay in `~/.claude/proofline/` and in each project's `.factory/` folder.

### Which other plugins or services does it use?

- **Context7**, optional, for live library documentation in research.
- **The GitHub CLI**, optional, for issues and pull requests.
- **SpecClaw**, optional, for teams that already use it for the code-change lane.
- **Claude artifacts**, to publish the mockup, the UI review page and the tracker.
