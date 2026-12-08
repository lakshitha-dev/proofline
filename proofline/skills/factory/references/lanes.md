# Factory lanes

`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"`. Every lane passes gate 1 (approval) before
work starts and gate 2 (human hand-off) before anything leaves the machine.

## code-change
**Size M or L → the full pipeline** in `SKILL.md`: research → proposal + mockup (gate 1) → atomic tasks →
red tests → build per task → verify → review → hand-off (gate 2). Work lives in `specs/<NNN-slug>/`.

**Size S (a typo, a label, a one-line fix) → the simple pipeline:**

| Step | Who | What |
| --- | --- | --- |
| propose | orchestrator | a short change note with the AC, `F set proposed` |
| gate 1 | human | `F set approved --by <name>` |
| build | proofline:developer | `F set building`; one task, test first |
| verify | proofline:test-engineer | `F set verifying`; verify report |
| review | proofline:reviewer | `F set review --evidence …/verify-report.md`; review report |
| hand-off | proofline:release-docs | `F set pr_ready --evidence …/review-report.md`; human opens the PR |

SpecClaw stays available for teams that already use it (`/specclaw:propose` … `/specclaw:pr`); the
factory's scope guard reads SpecClaw's `tasks.md` too.

## prototype
1. Architect writes a one-page UI brief (screens, states, fake data) under `docs/prototypes/<slug>.md`.
2. **proofline:designer** builds a single-file HTML prototype with synthetic data only, using
   design-taste-frontend, and inspects it to 0 FAIL.
3. Test-engineer captures desktop and mobile screenshots with Playwright and checks every button
   changes real state (no toast-only buttons).
4. Commit each iteration to git; never keep `-v2` or `.before-*` copies.

## screenshot
1. Test-engineer writes or reuses a Playwright script (`e2e/*.mjs` or `shots/*.mjs`) that signs in
   the real way and visits each screen in a list.
2. Output to `shots/<date>/<screen>.png` at the agreed sizes; record the commit hash in a manifest.

## deck
1. Researcher or analyst drafts the storyline (one message per slide) from the sources given.
2. Use the account's slide-deck artifact type when available; otherwise the `pptx` skill.
3. Reviewer checks every number against its source before hand-off.

## research
1. Researcher runs the brief; for broad questions, several researchers in parallel, one per area.
2. Orchestrator merges into a Claude Doc (`docs` skill) with a cited comparison table.
3. Gate 2 is the human reading it; there is no PR.

## doc
1. Analyst outlines; researcher fills facts with sources; release-docs writes.
2. Output to a Claude Doc unless the user asks for a file format.

## ops
Never executed by the factory in the MVP. Produce a runbook (`docs/runbooks/<slug>.md`) and the exact
commands, IaC diff or pipeline change, then hand them to the human. The guard asks before any deploy
and denies destructive infrastructure commands.
