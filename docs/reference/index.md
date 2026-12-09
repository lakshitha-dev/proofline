---
title: Reference
nav_order: 5
has_children: true
---

# Reference

These pages are for looking things up. Each one is a complete list of one kind of thing.

| Page | What it lists |
| --- | --- |
| [Commands]({{ site.baseurl }}{% link reference/commands.md %}) | The slash commands you type in Claude Code. |
| [`factory.py` CLI reference]({{ site.baseurl }}{% link reference/cli.md %}) | Every subcommand of the command-line tool, with its flags and an example. |
| [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}) | The settings in `.factory/config.json` and the command that writes each one. |
| [Agents]({{ site.baseurl }}{% link reference/agents.md %}) | The 11 role agents, what each one does and what it may write. |
| [Guard rules]({{ site.baseurl }}{% link reference/guard-rules.md %}) | What the guard denies, what it asks you about, and why. |
| [Enforced rules]({{ site.baseurl }}{% link reference/enforced-rules.md %}) | Every rule the factory enforces with code, and where. |
| [Files the factory writes]({{ site.baseurl }}{% link reference/files.md %}) | The files in `specs/`, `.factory/` and your home folder. |

## `F` on these pages

`F` is short for:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"
```

Inside Claude Code, the orchestrator runs these commands for you. You can also say a command in chat.
