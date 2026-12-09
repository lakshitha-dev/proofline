---
title: Guides
nav_order: 3
has_children: true
---

# Guides

These guides show how to do one job from start to finish.
Each guide assumes you have finished [Getting started]({{ site.baseurl }}{% link getting-started/index.md %}).

| Guide | Use it when |
| --- | --- |
| [Start a new project]({{ site.baseurl }}{% link guides/new-project.md %}) | The folder is empty or contains only a README. |
| [Use it on an existing project]({{ site.baseurl }}{% link guides/existing-project.md %}) | You already have code, tests and an app that runs. |
| [A worked example, end to end]({{ site.baseurl }}{% link guides/worked-example.md %}) | You want to see every step of one feature. |
| [Running one phase at a time]({{ site.baseurl }}{% link guides/one-phase-at-a-time.md %}) | You want one step, such as a review, without a full run. |
| [Headless runs]({{ site.baseurl }}{% link guides/headless-runs.md %}) | You want to run Proofline with `claude -p`, with nobody at the keyboard. |

## A note on `F`

Many commands on this site start with `F`. It is short for:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"
```

`factory.py` is the command-line tool behind Proofline.
Inside Claude Code, the orchestrator runs these commands for you. The *orchestrator* is the main Claude Code session that runs `/proofline:factory`.
You can also simply say a command in chat.
