---
name: setup
description: Set up Proofline on this machine and in this project - checks what the machine has and lacks (python, git, the plugin hooks, gh, Node 22, a browser, SpecClaw, MCP servers) with the exact fix for each, enables the factory with a named approver, and records the project's test command. Works for a new or an existing project. Use when the user says /proofline:setup, has just installed Proofline, or asks how to start using it.
argument-hint: "[--harden]"
---

# Proofline: setup

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`

1. **Check the machine.** Run `F doctor`, then show the person the table as it is.
   - Exit 1 means a required item is missing (python, git, or the plugin hooks). Tell them that item's fix and
     stop; once it is fixed they run `/proofline:setup` again.
     - If `python` itself is missing, `F` cannot run at all. In that case doctor never prints: tell them to
       install Python 3.10 or later and put it on PATH as `python` (on macOS or Linux, alias `python3`), then
       restart Claude Code.
     - If the plugin hooks are missing, it usually means Claude Code has not restarted since the install.
   - Optional items are not blockers. Say in one line which phases wait for them, for example "No Node 22:
     mockups and ui-check will not run until it is installed."
2. **Pick the approver.** Ask with AskUserQuestion: who approves this project's gates (proposal, UI sign-off,
   done)? It must be a person's name. A team, a company or "Claude" is refused.
3. **Enable the factory.**
   - Run `F init --approver "<their name>"`, adding `--harden` when they asked for it or when the repo is shared.
     The guard shows them a permission prompt; that prompt is their approval.
   - If `.factory/` already exists, init keeps the runs and only updates the settings. Say so.
   - Tell them in one line what will ask them: human gates, and any push, PR or deploy. Policy checks answer the
     agents without a prompt (`F guard-config --show` lists the modes; a person changes them with `--by`).
4. **Record the tests.**
   - Detect the stack from the repo root:
     - `package.json` with `@playwright/test` → `--preset playwright --dir <folder>`;
     - with `vitest` or `jest` → that preset;
     - `*.csproj` or `*.sln` with a test project → `--preset dotnet --target <test project>`;
     - `pyproject.toml`, `requirements.txt` or `pytest.ini` → `--preset pytest`.
   - Offer the matching `F tests-config --preset …` and run it once they agree.
   - Offer the cheap checks too, once they agree:
     - `check_cmd`: a typecheck or build that proves a task with no tests (`npm run typecheck`,
       `npx tsc --noEmit`, `dotnet build`, `python -m compileall -q .`). Record it with
       `F tests-config --check-cmd "<command>"`.
     - smoke: the command that starts the app, with its health URL when it has one:
       `F smoke-config --cmd "<start command>" --url http://localhost:<port>/health`.
   - Browser test commands (api, e2e, visual) run once per wave at `F checkpoint`, not at every task. A command
     that can take the selected tests gets `{files}` (the task's test files) or `{ids}` (its test ids, joined by
     `|`) and `{port}` (a free port, also `$PROOFLINE_PORT`).
   - A preset already selects a task's tests by id. For a command of their own, add `--select "<arguments>"`
     and, where the tool can exclude by exact name, `--skip "<arguments>"`, using `{ids_re}`, `{not_ids_re}`,
     `{ids_dotnet}` or `{ids_k}`.
   - When `F doctor` warns that a command "runs whole at every task done" or is a duplicate, offer to record
     it again with its preset. Test commands cannot change while a run's tests are frozen: do it between runs.
   - A new project with no code yet skips this step. The test-engineer sets the harness up in the first run.
5. **Publish the tracker.**
   - `F tracker` writes `.factory/tracker.html`, the project's live Proofline Tracker. It shows setup now, then
     every run.
   - Publish that file as a new artifact with `publish_files`: `.factory/tracker.html` as `index.html`, titled
     "Proofline Tracker - <project folder name>".
   - Then run `F tracker --url <link> --slug <slug>`, so later runs keep the same link up to date.
   - If `F tracker --show` already has a link, republish to that slug instead.
   - Give the person the link in one line. If publishing is not available, give them the file path; it opens
     offline.
6. **Say what is next,** in at most five lines:
   - "Ready. Give me a requirement: `/proofline:factory <requirement>` (or `#<issue>`, or a path to a brief)."
   - One phase at a time: `/proofline:clarify`, `research`, `propose`, `plan`, `tests`, `verify`, `review`,
     `ship`. These also work on existing code without a run.
   - SpecClaw: if it was missing in step 1, add that the code-change lane needs it.

Never edit `.factory/` by hand, and never answer the approver question for the person.
