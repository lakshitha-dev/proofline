---
title: Headless runs
parent: Guides
nav_order: 5
---

# Headless runs (`claude -p`)

This page shows how to run Proofline in print mode, with nobody at the keyboard, and what such a run can and cannot do.
*Print mode* is `claude -p`: Claude Code runs one prompt and exits.

## Allow the tools explicitly

In print mode, any tool call that needs approval is simply denied.
Without an allow-list, the run stops at its first `factory.py` call.

Allow the shells and the agent tools explicitly.
On Windows, include **PowerShell** as well as Bash, because Claude may pick either.

```powershell
claude -p "/proofline:factory <requirement>" --permission-mode acceptEdits `
  --allowedTools "Bash,PowerShell,Read,Write,Edit,Glob,Grep,Agent,Skill,WebSearch,WebFetch,mcp__claude_ai_Context7__resolve-library-id,mcp__claude_ai_Context7__query-docs" `
  --max-budget-usd 15 --output-format json
```

## What still holds

The guard still runs on every call.
Destructive commands, secrets and frozen files stay blocked.

## A headless run stops at every human gate

This is by design.
The guard's "ask" is a denial under `-p`, so nobody can approve a mockup, a lesson or `done` from print mode.

To continue:

1. Approve from an interactive session or from your own terminal.
2. Resume the run.

See [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}) for the list of gates.

## Limits to know

- The cost ledger needs session persistence. `claude -p --no-session-persistence` leaves no transcript to read, so the run has no cost record.
- Native Windows has no Claude Code sandbox. For unattended runs, use WSL2 or a devcontainer with the sandbox on. See [Known gaps and limits]({{ site.baseurl }}{% link known-gaps.md %}).
