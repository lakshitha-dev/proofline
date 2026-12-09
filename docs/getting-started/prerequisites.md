---
title: Prerequisites
parent: Getting started
nav_order: 1
---

# Prerequisites

This page lists the tools Proofline needs and how to install each one.
You do not need to check the list by hand: setup checks every row and prints the exact fix for anything missing.

## Required tools

| Tool | Why | Windows | macOS | Ubuntu or Debian |
| --- | --- | --- | --- | --- |
| Claude Code | Proofline is a Claude Code plugin | `npm i -g @anthropic-ai/claude-code` or the desktop app | same | same |
| Python 3.10 or later, reachable as `python` | Every hook and `factory.py` run on it | `winget install Python.Python.3.12` (tick "Add to PATH") | `brew install python`, then link `python` | `sudo apt install python3 python-is-python3` |
| git | The build makes one commit per task | `winget install Git.Git` | `xcode-select --install` | `sudo apt install git` |

{: .important }
The hooks call `python`, not `python3`. On macOS and Linux, make sure the command `python` resolves. See [Troubleshooting]({{ site.baseurl }}{% link troubleshooting.md %}).

The scripts use only the Python standard library.
There is no `pip install` and no virtual environment.

## Optional tools

Each optional tool unlocks a part of the factory. Without it, that part waits.

| Tool | Needed for | Windows | macOS | Ubuntu or Debian |
| --- | --- | --- | --- | --- |
| GitHub CLI `gh` | Reading a GitHub issue as the requirement, and pull requests | `winget install GitHub.cli` | `brew install gh` | `sudo apt install gh` |
| Node.js 22 or later, and Edge, Chrome or Chromium | The mockup inspector, the UI check and fidelity | `winget install OpenJS.NodeJS.LTS` (Edge is built in) | `brew install node` | nodesource or `nvm install 22` |
| jq and the SpecClaw plugin | The code-change lane through SpecClaw | `winget install jqlang.jq` | `brew install jq` | `sudo apt install jq` |
| Context7 MCP | Research with live library documentation | connect in Claude Code with `/mcp` | same | same |

*Fidelity* is the check that a built screen matches the approved mockup.
Without Context7, the researcher uses web search alone.

## Check the machine at any time

Setup runs the machine check for you. The check is the `doctor` command of `factory.py`, the script behind every Proofline command.
Inside Claude Code, the script lives in the plugin folder:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" doctor
```

You can also say it in chat: "run the Proofline doctor".
The command prints each item with its status and its fix.
It exits with code 1 while a required item is missing.

Next: [Install the plugin]({{ site.baseurl }}{% link getting-started/install.md %}).
