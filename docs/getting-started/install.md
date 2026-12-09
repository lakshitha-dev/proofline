---
title: Install
parent: Getting started
nav_order: 2
---

# Install the plugin

This page shows how to install Proofline, how to try it without installing, and how to remove it.

## Install inside Claude Code

Type these two commands in Claude Code:

```text
/plugin marketplace add lakshitha-dev/proofline
/plugin install proofline@proofline
```

## Install from a terminal

```bash
claude plugin marketplace add lakshitha-dev/proofline
claude plugin install proofline@proofline
```

## Restart Claude Code

Restart Claude Code once so the hooks load.

## What the install changes

The plugin installs for your user, so every project can use it.

- In every project, the guard denies destructive commands and secret reads. The *guard* is the hook that checks every tool call.
- The factory rules apply only in projects you set up.

## Try it without installing

Clone the repository and start Claude Code with the plugin folder for one session:

```bash
git clone https://github.com/lakshitha-dev/proofline
claude --plugin-dir proofline/proofline
```

## Uninstall

```text
/plugin uninstall proofline@proofline
/plugin marketplace remove proofline
```

Your lessons stay in `~/.claude/proofline/` and in each project's `.factory/` folder.

Next: [Set up a project]({{ site.baseurl }}{% link getting-started/set-up-a-project.md %}).
To move to a newer version later, see [Updating]({{ site.baseurl }}{% link updating.md %}).
