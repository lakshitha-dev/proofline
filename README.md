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

This page is the short version. **Everything else is in the [documentation](https://lakshitha-dev.github.io/proofline/).**

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img alt="Proofline architecture: you, the Claude Code session with the orchestrator and role agents, the guard hooks, the deterministic scripts, repo state, live knowledge and outside systems" src="docs/images/architecture.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/requirement-to-pr-dark.png">
  <img alt="Pipeline swimlanes across ten stages, from clarify to hand-off, with two human gates: approve the mockup and sign the UI and PR" src="docs/images/requirement-to-pr.png">
</picture>

A requirement goes through intake, clarify, research, a proposal with a clickable mockup, small one-file
tasks, tests written first, the build, verify, review and hand-off. Each stage moves on only when a script
accepts its evidence. You decide twice: at **Gate 1** you approve the mockup, and at **Gate 2** you sign the
built screens and open the pull request.

Read more: [the pipeline and its phases](https://lakshitha-dev.github.io/proofline/concepts/pipeline/) · [human gates](https://lakshitha-dev.github.io/proofline/concepts/human-gates/) ·
[architecture](https://lakshitha-dev.github.io/proofline/architecture-overview/)

## Quick start

You need Claude Code, Python 3.10 or later (reachable as `python`) and git. The
[prerequisites page](https://lakshitha-dev.github.io/proofline/getting-started/prerequisites/) lists the optional tools.

1. **Install the plugin**, inside Claude Code:

   ```text
   /plugin marketplace add lakshitha-dev/proofline
   /plugin install proofline@proofline
   ```

2. **Restart Claude Code** once so the hooks load.

3. **Set up your project.** Open Claude Code in the project folder (it must be a git repo) and run:

   ```text
   /proofline:setup
   ```

   Setup checks the machine, asks who approves this project's gates, creates a `.factory/` folder and
   records how to run your tests. It leaves your code alone.

4. **Give it a requirement:**

   ```text
   /proofline:factory Staff request leave; their manager approves or rejects it; HR sees the totals
   ```

   Proofline asks its questions, shows you a mockup to approve, builds and tests the change, and asks you
   before it opens the pull request.

Full steps and fixes for common problems: [getting started](https://lakshitha-dev.github.io/proofline/getting-started/) ·
[troubleshooting](https://lakshitha-dev.github.io/proofline/troubleshooting/)

## Where to go next

| You want to | Read |
| --- | --- |
| Start a new project | [Start a new project](https://lakshitha-dev.github.io/proofline/guides/new-project/) |
| Add it to a project that already has code and tests | [Use it on an existing project](https://lakshitha-dev.github.io/proofline/guides/existing-project/) |
| See one feature from request to pull request | [A worked example](https://lakshitha-dev.github.io/proofline/guides/worked-example/) |
| Run a single phase, with no gates | [Running one phase at a time](https://lakshitha-dev.github.io/proofline/guides/one-phase-at-a-time/) |
| Look up a command or a `factory.py` flag | [Commands](https://lakshitha-dev.github.io/proofline/reference/commands/) · [CLI reference](https://lakshitha-dev.github.io/proofline/reference/cli/) |
| Change a setting in `.factory/` | [Configuration](https://lakshitha-dev.github.io/proofline/reference/configuration/) |
| Know what the guard blocks or asks about | [Guard rules](https://lakshitha-dev.github.io/proofline/reference/guard-rules/) · [Enforced rules](https://lakshitha-dev.github.io/proofline/reference/enforced-rules/) |
| Know what it does not do yet | [Known gaps and limits](https://lakshitha-dev.github.io/proofline/known-gaps/) |
| Update to a new version | [Updating](https://lakshitha-dev.github.io/proofline/updating/) · [Changelog](CHANGELOG.md) |

## Update and uninstall

- **Update:** `/plugin marketplace update proofline`, then restart Claude Code. Your `.factory/` settings,
  runs and lessons carry over.
- **Uninstall:** `/plugin uninstall proofline@proofline` and `/plugin marketplace remove proofline`.

## Licence

See [LICENSE](LICENSE).
