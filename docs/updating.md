---
title: Updating
nav_order: 10
---

# Updating

This page shows how to move to a newer version of Proofline, and how to move from the older `fde-factory` plugin.

## Update to the newest version

1. Run this command in Claude Code:

   ```text
   /plugin marketplace update proofline
   ```

2. Restart Claude Code.
3. Type `/plugin`. It shows the new version. The current version is 1.9.1.

Your `.factory/` settings, runs and lessons carry over.

## If the commands are missing after an update

Run the update command again, then restart Claude Code:

```text
/plugin marketplace update proofline
```

## What to check after an update

- Read the [Changelog]({{ site.baseurl }}{% link changelog.md %}) for the versions you skipped. Each release says whether anything must change in a project.
- If a tool is missing for a new feature, the machine check names it. See [Troubleshooting]({{ site.baseurl }}{% link troubleshooting.md %}).

A project that was set up before 1.8 has no tracker link yet. The factory publishes the tracker the next time it is used and gives you the link once.

## Upgrading from `fde-factory` (before 1.6)

The plugin used to be called `fde-factory`. Remove the old one and install Proofline:

```text
/plugin uninstall fde-factory@fde-factory
/plugin marketplace remove fde-factory
/plugin marketplace add lakshitha-dev/proofline
/plugin install proofline@proofline
```

What changes:

- Commands are now `/proofline:<name>`.
- Agents are now `proofline:<role>`.

What stays:

- Projects keep their `.factory/` folder and their open runs unchanged.
- Factory-wide lessons in `~/.claude/fde-factory/` are still read, with a warning, until you move the folder to `~/.claude/proofline/`.

## Uninstall

```text
/plugin uninstall proofline@proofline
/plugin marketplace remove proofline
```

Your lessons stay in `~/.claude/proofline/` and in each project's `.factory/` folder.
