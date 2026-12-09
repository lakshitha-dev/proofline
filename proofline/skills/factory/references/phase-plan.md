# Phase: Atomic tasks

Run mode of `/proofline:plan`, and step 4 of the full `/proofline:factory` run. The run is at `mock_approved`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

1. **proofline:architect** writes `tasks.md` by `references/atomic-tasks.md`: one behaviour in **one
   non-test file**, a `Kind:`, and `Provides:` / `Uses:` contracts that tie the one-file tasks together.
2. **proofline:task-critic** (fresh context, never the architect) reviews it and writes
   `specs/<c>/task-critique.md`: every task named, a `Verdict:` line, findings ranked P0/P1/P2. A P0 goes back
   to the architect; mark it `(resolved: …)` only once tasks.md is fixed, then run the critic again.
3. `F set tasks_ready`. The script refuses tasks that are not atomic, contracts that do not resolve, and a
   critique that is missing, out of date, skips a task or has an open P0. Show the human the task count and
   waves. Ask for approval only if the run is size L or Task 0 adds new dependencies; otherwise continue.
   **Path first.** The script also refuses a plan of four waves or more whose first route or first `ui` task
   comes after the first third of the waves (rule 11): send that back to the architect for the two path
   tasks. Only when the change cannot have an early path does a person accept it:
   `F set tasks_ready --ack-late-entry --by <name> --reason "<why>"` (a human gate; never pass it yourself).
