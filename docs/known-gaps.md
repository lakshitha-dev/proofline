---
title: Known gaps and limits
nav_order: 8
---

# Known gaps and limits

This page lists what Proofline does not do, or does only in part. The gaps are stated, not hidden.

## Guard and security

- **Native Windows has no Claude Code sandbox.** The guard parses tool calls. It cannot see what a program does once it runs. An agent that writes a script file and then runs it, or builds a command from string pieces, is not stopped by parsing. What still holds: the frozen-file hashes (any change stops the next gate), the human-gate record (a gate the prompt never showed is refused), the audit log, and the reviewer. For unattended runs, use WSL2 or a devcontainer with the sandbox on.
- **An agent that evades the parser and also clears `CLAUDECODE` from its environment can pass a human gate.** The guard denies the plain ways to clear it. The rest needs OS isolation.
- **The prompt record is per gate and name, valid 15 minutes, used once.** If you decline the prompt, the record stays for that window.
- **Grep over a folder may still read a `.env` inside it.** The guard checks the path and the glob only. `factory.py init --harden` adds `Read(./.env*)` deny rules, which Claude Code applies best-effort to Grep and Glob.
- **Shell write detection is best effort.** It covers redirects, tee, cp, mv, `sed -i` and PowerShell writers. Use `scope_mode: "deny"` for stricter runs.
- **The hooks call `python`.** A machine with only `python3` on PATH, which is common on macOS and Linux, runs no guard until `python` resolves. `factory.py doctor` reports it with the fix. There is no launcher yet.
- **Hook failures fail open, loudly, outside factory projects.** Inside a factory project, the guard denies write and shell calls on an internal error. If `python` itself is missing, the hook cannot run at all. Claude Code 2.1.295 and later supports `"onFailure": "block"` on the hook for teams that prefer a hard stop. It is not set by default, because the plugin is installed for every project.
- **The user-tester's black box is best effort.** The guard denies Read, Grep and cat-style shell reads outside `specs/`. A script it writes and runs could still read files. Its findings are still checked by people.

## Mockup and UI checks

- **Fidelity is a structural score, not a pixel diff.** It matches visible text, actions by role and name, and where blocks sit. It does not judge colour or spacing. The token lint, the inspector and the person who signs the UI review do. It compares each screen's default state only.
- **The design inspector cannot sign in.** Screens behind sign-in are checked by fidelity, which loads a Playwright storage state. The inspector sees the sign-in page. Set `ui-config --inspector off` for such apps, and the gate warns instead.
- **Screen fingerprints follow anchors.** A screen's hash covers its anchor element, its state anchors and the shared styles. A change to a shared token marks every screen as changed. Markup outside any anchor is not tracked per screen.
- **The locator check sees only what the mockup shows, and only calls on `page`.** A locator behind a helper or a page object, stored in a variable or chained, is reported as not checked. An element that exists only in the built app cannot be counted. The check reports by default and does not refuse.
- **The token and microcopy lints are pattern-based.** They read CSS, HTML and JSX text, not computed styles. A value built at runtime passes them.
- **Comments on the published mockup are read, not synced.** The orchestrator reads them and records only what the person confirms.
- **Overlap between runs only warns.** Two open runs that show the same screen title or route get a warning. Nothing orders them. `ui-config` routes are project-wide, so two runs that change the same route share one route map.

## Tests and quality

- **Quality gates are opt-in per project.** Until `quality-config` records them, coverage, mutation and security are warnings in the pull request, not passes.
- **"Wrong reason" is a list of patterns:** compile, import, connection, browser, fixture. A harness failure with an unusual message can still pass as red. The test lint and the reviewer are the second line.
- **Best-of-N and the revert check use git worktrees without `node_modules` or build output.** When the project's test commands cannot run there, the revert check is skipped with a warning, not a pass. Every best-of-N attempt then fails its tests, so none wins and the task goes to a person. Give such projects a test command that installs or links dependencies first.
- **The smoke URL mode stops the app with `taskkill /T` on Windows** and a process group kill elsewhere. An app that detaches from its parent may keep running.
- **Lesson lints match one line at a time** with a regular expression. A mistake spread over several lines needs a guard rule or a gate instead.

## Runs and change requests

- **One current run per project.** Other open runs stay frozen and in scope, and intake warns about them. Parallelism is inside a run, in waves.
- **Standalone phases have no human gates.** A `/proofline:propose` or `/proofline:review` with no run open writes drafts to `specs/adhoc-<slug>/`. Nothing there is approved, frozen or signed. Approval happens only in a run.
- **Change-request impact compares words, by id.** Rewording an acceptance criterion counts as a change and reopens its tasks. Moving a behaviour to a new id counts as one removed and one added. A change to the data model or design with no change to an acceptance criterion or edge case reopens nothing. Reopen such tasks by hand with `task rollback`.
- **The ops lane is never executed.** The factory produces a runbook and the exact commands, then hands them to a person.

## Tracker, scorecard and cost

- **The tracker updates only while the Claude Code session runs.** Once the session closes, the page stays at its last version and says the session is not running. While the orchestrator waits on a foreground agent, the page file is current but is republished only at the next tool call.
- **The tracker shows the journal to everyone the page is shared with.** Journal text is screened for secrets and injection, but issues and notes are written in plain words. Share the link only with people who may read them.
- **The scorecard counts only what the factory recorded.** Cost per acceptance criterion needs the ledger hooks. Runs from before 1.5 have no task stats. It compares runs of different sizes as they are.
- **The ledger needs session persistence.** `claude -p --no-session-persistence` leaves no transcript to read.
- **Prices use the base rate.** A model that bills long prompts at a higher rate is still costed at the base rate in `config/prices.json`.

## Packaging

- **The bundled design skill adds 2.5 MB** to every install and is updated from upstream by hand.
- **The name.** An unrelated AI pull-request review product is also called Proofline (proofline.sh).
