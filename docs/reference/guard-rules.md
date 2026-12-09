---
title: Guard rules
parent: Reference
nav_order: 5
---

# Guard rules

This page lists what the guard denies, what it asks you about, and why.

The *guard* is `hooks/guard.py`. Claude Code runs it before every Write, Edit, MultiEdit, NotebookEdit, Read, Grep, Bash and PowerShell call.
It is plain Python, so a prompt cannot argue with it.

## Three answers

| Answer | What happens |
| --- | --- |
| **Deny** | The call does not run. The agent gets the reason and must change its approach |
| **Ask** | You see a permission prompt. The call runs only if you allow it |
| **Defer** | The guard has no opinion. Claude Code's normal permissions apply |

The guard asks you only for decisions that belong to a person: human gates, outward-facing commands, and changes to settings or hooks.
Policy checks answer the agent with a reason. A run is not stopped for them.

## The rules, in order

The first rule that matches wins.

| Rule | What it covers | Answer |
| --- | --- | --- |
| R1 | Destructive shell commands | Deny |
| R8 | A `factory.py` command that passes a human gate | Ask in the main session. Deny in a subagent |
| R8 | Hand-fed test results (`--results`), and clearing `CLAUDECODE` from the environment | Deny |
| R2 | Outward-facing shell commands, such as push, pull request and deploy | Ask |
| R3 | Secret files, by Read, Grep, a write or a shell command | Deny |
| R4 | Writes to `.factory/` and to the factory-wide lesson store, by anything except `factory.py` | Deny |
| R10 | Hand edits to the records that `factory.py` renders | Deny |
| R11 | The user-tester reading anything outside `specs/` | Deny |
| R9 | Claude Code settings, `.mcp.json` and git hooks | Ask |
| R5 | Frozen files of every open run. Writes outside an agent's role. The main session writing code while a full run is open | Deny |
| R6 | During a build, writes outside the in-progress task's `Files:` list | Deny for a subagent. Warn for the main session |
| R7 | Everything else | Defer |

## R1: destructive commands are denied

| Command | Reason |
| --- | --- |
| `rm -r` on a root, home, parent or wildcard path, and recursive `Remove-Item` or `rmdir /s` | Recursive delete |
| `git push --force`, `git push -f`, a push with a `+refspec` | A force push rewrites shared history. `--force-with-lease` is not in this rule |
| `gh pr merge` | The factory never merges. A person merges |
| `gh repo delete` | Repository deletion |
| SQL `DROP DATABASE`, `DROP SCHEMA`, `DROP TABLE`, `TRUNCATE` | Data loss |
| `az ... delete` for groups, resources, key vaults, databases, storage accounts, web apps; `azd down` | Cloud resource deletion |
| `terraform destroy`, `kubectl delete`, `vercel rm`, `pac ... delete` | Infrastructure deletion |
| `mkfs`, `format <drive>:`, `diskpart`, `dd` to a device | Disk formatting or a raw disk write |
| A download piped into a shell or into `Invoke-Expression` | Running unknown code |
| `chmod -R 777 /` | A world-writable root |
| A fork bomb | It stops the machine |
| `git config core.hooksPath`, `--no-verify` | Redirecting or skipping git hooks |
| `claude --dangerously-skip-permissions` | It would start a Claude session with no guard |

## R2: outward-facing commands ask you

| Command | Reason |
| --- | --- |
| `git push` | A push leaves this machine |
| `gh pr create`, `edit`, `close`, `comment`, `review` | A pull request action is outward-facing |
| `gh issue` or `gh release` with `create`, `edit`, `close`, `comment`, `delete` | A GitHub write |
| `gh api` with POST, PUT, PATCH or DELETE | A GitHub API write |
| `vercel deploy`, `vercel --prod`, `vercel promote` | A deployment |
| `azd up`, `azd deploy`, `azd provision`, `az deployment ... create` | An Azure deployment |
| `terraform apply` | An infrastructure change |
| `git reset --hard` | It discards uncommitted work |
| `git clean -f` | It deletes untracked files |
| `git checkout .`, `git restore .` | It discards working-tree changes |
| `git branch -D` | It force-deletes a branch |
| `npm publish`, `pnpm publish`, `yarn publish`, `dotnet nuget push`, `twine upload` | A package publish |

## R3: secrets are never read or written

The guard denies any read or write of a file whose name matches one of these patterns:

```text
.env   .env.*   *.pem   *.key   *.pfx   *.p12   id_rsa*   id_ed25519*
.credentials.json   credentials.json   secrets.json   *.secrets.json
.npmrc   .pypirc   .netrc   .git-credentials   *.kdbx
```

These names are allowed, because they hold no secrets:

```text
.env.example   .env.sample   .env.template   *.example   *.pub
```

The rule covers the Read and Grep tools, writes, and shell commands that touch such a file.

## R4 and R10: only the factory writes its records

- **R4.** `.factory/` holds run state. The factory-wide lesson store is `~/.claude/proofline/`, or the folder in `PROOFLINE_HOME`. Only `factory.py` writes them.
- **R10.** `factory.py` renders some files in `specs/<change>/` from its own state. A hand edit would show a decision or a sign-off that nobody made. These files are `clarifications.md`, `decisions.md`, `options-pack.md`, `approval.md`, `feedback.md`, `ui-review.md`, `ui-review.html`, `evidence.md`, and the folders `packs/` and `ui/`.

## R5: frozen files and role writes

- **Frozen files.** Approved files are frozen: the proposal, the research and the mockup after gate 1, then the tasks, the tests and the test plan. The files of every open run stay frozen, not just the current run.
- **Role writes.** Each agent may write only its own files. See [Agents]({{ site.baseurl }}{% link reference/agents.md %}).
- **The main session.** While a full run is open, the main session may write only specs, docs and Markdown. A write to code is denied with the reason: dispatch a developer task instead.

Frozen files are also hashed when they are frozen. `factory.py` checks the hashes at every later gate and task. This catches a write that the guard missed.

## R6: the scope guard

During a build, a write outside the in-progress tasks' `Files:` lists is out of scope.

| `scope_mode` | A subagent | The main session |
| --- | --- | --- |
| `auto` (default) | Denied with the reason | Allowed, with a warning you can see |
| `ask` | You are asked | You are asked |
| `deny` | Denied | Denied |
| `off` | No check | No check |

Change the mode with `F guard-config`. See [Configuration]({{ site.baseurl }}{% link reference/configuration.md %}).

Files that no task declares are also reported at `task done`. That report is a warning, not a block.

## R8: human gates

A command that passes a human gate asks you in the main session. It is denied in a subagent.
The guard records the prompt, and `factory.py` checks that record.
See [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}) for the full list of gate commands.

## R9: files that could switch the guard off

Writes to these files ask you first:

```text
.claude/settings.json   .claude/settings.local.json   .claude/hooks/**   .mcp.json
.git/hooks/**   .git/config   .claude-plugin/**   **/hooks/hooks.json
```

## R11: the user-tester is a black box

The user-tester reads the spec and its own notes in `specs/`. It never reads the code.
The guard denies it Read, Grep and cat-style shell reads outside `specs/`.

## Writes hidden in shell commands

The guard also parses shell commands for writes. These go through the same rules R3 to R6:

- redirects (`>`, `>>`) and `tee`;
- `Set-Content`, `Add-Content`, `Out-File`, `cp`, `mv`, `sed -i`;
- `[IO.File]::Write*`;
- paths inside `python -c` or `node -e` style one-liners that write.

This parsing is best effort. The frozen-file hashes are the second line.

## When the guard itself fails

- **Outside a factory project,** an internal error lets the call through with a visible warning.
- **Inside a factory project,** an internal error denies write and shell calls. There, the gates rely on the guard.
- **If `python` is missing,** the hook cannot run at all. `factory.py doctor` reports this.

## The audit log

Inside a factory project, the guard logs its decisions to `.factory/audit.jsonl`.
The tracker's Control tab shows the guard decisions of a run.

## What the guard cannot do

The guard parses tool calls. It cannot see what a program does once it runs.
See [Known gaps and limits]({{ site.baseurl }}{% link known-gaps.md %}).
