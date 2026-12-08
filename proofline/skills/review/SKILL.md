---
name: review
description: Proofline review phase: two independent reviewer passes over a diff (file order, then reverse order), merged into one report that keeps only findings with a file:line. On an open run it runs the factory's review step; with no run it reviews any branch or PR into specs/adhoc-<slug>/review-report.md. Use when the user says /proofline:review or asks to review a branch or pull request.
argument-hint: "[<branch> | <PR number>]"
---

# Proofline: review

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`

1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py" phase review` and read its JSON (`mode`, `ok`, `why`,
   `next`). A script decides which mode you are in; do not guess it.
2. **`mode: run` and `ok: true`**: Read `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/phase-review.md` and
   follow it exactly for the open run, together with the rules at the top of the factory skill
   (`${CLAUDE_PLUGIN_ROOT}/skills/factory/SKILL.md`: dispatch and wait, every state change through `F`, human
   gates are the human's, and its *Tracker (always live)* section: journal each agent's result and republish the
   tracker when told). Stop where it stops.
3. **`mode: run` and `ok: false`**: tell the person `why` in one line and suggest `next`. Do nothing else; never
   move the run to make the phase fit.
4. **`mode: standalone`**: follow *Standalone* below on the branch or pull request the person named.
5. End with one line: what was written (paths), and the `next` command.

## Standalone (no open run)
Work in `specs/adhoc-<slug>/`, where `<slug>` is a short kebab-case name for the work (ask if it is unclear).
Standalone mode creates no run, never edits `.factory/` itself, and never passes a human gate: approval, UI sign-off
and done exist only in a run (`/proofline:factory`). Wait for every agent you dispatch before you end your turn.
In a factory-enabled project, record the finished work on the project tracker with one line:
`F note --kind note --text "/proofline:<phase>: <what was written, with paths>"` (factory.py writes it).

1. Get the diff: `gh pr diff <n>` for a pull request, otherwise `git diff <base>...HEAD` (base =
   the default branch). Save it to `specs/adhoc-<slug>/review.diff` so both passes read the same text.
2. Dispatch **proofline:reviewer** twice, each in a fresh context, in one message: pass 1 reads the diff in file
   order and writes `specs/adhoc-<slug>/review-pass-1.md`; pass 2 reads it in reverse file order and writes
   `review-pass-2.md`.
3. Dispatch **proofline:reviewer** once more to merge them into `specs/adhoc-<slug>/review-report.md`, keeping
   only findings with a `file:line` that it can confirm, ranked P0/P1/P2, with a `Verdict:` line.
4. Any open P0 or P1 means the change is not ready: list them first. Never post comments on the pull request
   unless the person asks.
