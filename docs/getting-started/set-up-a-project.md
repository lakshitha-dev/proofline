---
title: Set up a project
parent: Getting started
nav_order: 3
---

# Set up a project

This page shows how to enable Proofline in one project. You do this once per project.

## Run setup

The project must be a git repository. Run `git init` first if it is new.

```bash
cd path/to/your-project
claude
```

Then type:

```text
/proofline:setup
```

To also write Claude Code deny rules, which is useful on a shared repository, type:

```text
/proofline:setup --harden
```

## What setup does

1. **It checks the machine.** It runs `factory.py doctor` and prints a table of what is present and what is missing, with the fix for each item. If a required item is missing, setup stops. Fix the item, then run `/proofline:setup` again.
2. **It asks who approves this project's gates.** This must be a person's name. A team, a company or "Claude" is refused.
3. **It enables the factory.** It runs `factory.py init --approver "<name>"`. You see a permission prompt. Your click is the approval. This creates a `.factory/` folder and leaves your code alone.
4. **It records the test command.** It detects your stack and proposes a matching preset. It runs the command once you agree.
5. **It publishes the tracker.** The *Proofline Tracker* is one live page per project that shows every run. Setup gives you its link. If publishing is not available, you get the file path instead. The file opens offline.
6. **It tells you what to do next.**

If `.factory/` already exists, setup keeps the runs and only updates the settings.

## How setup detects the test command

| It finds | It proposes |
| --- | --- |
| `package.json` with `@playwright/test` | `tests-config --preset playwright --dir <folder>` |
| `package.json` with `vitest` or `jest` | `tests-config --preset vitest` or `--preset jest` |
| `*.csproj` or `*.sln` with a test project | `tests-config --preset dotnet --target <test project>` |
| `pyproject.toml`, `requirements.txt` or `pytest.ini` | `tests-config --preset pytest` |

A new project with no code skips this step. The test-engineer sets up the test harness during the first run.

Setup can also record two cheap checks, once you agree:

- A **check command**: a typecheck or build that proves a task with no tests, such as `npx tsc --noEmit` or `dotnet build`.
- A **smoke command**: the command that starts the app, with its health URL when it has one.

See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}) for every setting.

## What `--harden` adds

`--harden` adds these `permissions.deny` rules to `.claude/settings.json`:

```text
Read(./.env)
Read(./.env.*)
Read(./**/.env)
Read(./**/.env.*)
Read(./**/*.pem)
Read(./**/*.key)
Read(./**/secrets.json)
Read(./**/credentials.json)
Edit(./.factory/**)
```

These rules are Claude Code's own permission layer. They are a second layer under the guard.

## What will ask you from now on

- Human gates, such as approving a mockup.
- Any push, pull request or deploy.

Policy checks answer the agents without a prompt.
See [Guard rules]({{ site.baseurl }}{% link reference/guard-rules.md %}).

Next: [Check it worked]({{ site.baseurl }}{% link getting-started/check-it-worked.md %}).
