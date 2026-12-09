---
title: Running one phase at a time
parent: Guides
nav_order: 4
---

# Running one phase at a time

This page shows how to run a single step of the factory, such as a review or a mockup, without a full run.
Each step of the factory is also its own command.

## Two modes

A phase command works in one of two modes. A script decides which one: `factory.py phase <name>`.

- **With a run open,** the command moves that run one step. If the run is at another stage, the command refuses and names the right command.
- **With no run open,** the command works on existing work and writes to `specs/adhoc-<slug>/`. This is *standalone mode*.

{: .warning }
Standalone mode has no human gates. Nothing it makes counts as approved, frozen or signed. Approval happens only in a run.

## The phase commands

| Command | On an open run, the run must be at | With no run |
| --- | --- | --- |
| `/proofline:clarify` | `intake` | Numbered questions and decisions for any requirement |
| `/proofline:research` | `clarified` | Cited research on any topic |
| `/proofline:propose` | `researched` or `proposed` | A proposal and a clickable mockup for a brief, published but not approved |
| `/proofline:plan` | `mock_approved` | Atomic tasks and a task critique for a spec or issue, checked by `checks.py` |
| `/proofline:tests` | `tasks_ready` | Tests for existing code, linted and run |
| `/proofline:build` | `tests_red` or `building` | Not available. Start a run with `/proofline:factory` |
| `/proofline:verify` | `building` (all tasks done) or `verifying` | Tests and quality gates on the current branch, with a report |
| `/proofline:review` | `verifying` or `review` | Two reviewer passes on any branch or pull request, merged into one report |
| `/proofline:ship` | `review` or `pr_ready` | A PR body and docs for the current branch. It asks before any push |

The words in the middle column are run states. See [The pipeline and its phases]({{ site.baseurl }}{% link concepts/pipeline.md %}).

A run on the simple pipeline has no research, plan or tests phase.

## Examples with no run open

```text
/proofline:review                          # review the current branch against main
/proofline:tests src/billing/invoice.ts    # write and run tests for existing code
/proofline:propose a self-service leave request screen for staff
/proofline:research Next.js 16 caching for per-tenant data
```

## What each standalone phase writes

| Command | Files in `specs/adhoc-<slug>/` |
| --- | --- |
| `/proofline:clarify` | `questions.md`: one row per question, with its answer or default and who decided |
| `/proofline:research` | `research.md` |
| `/proofline:propose` | `proposal.md` and `mockup/` (`tokens.json`, `index.html`, `brief.md`) |
| `/proofline:plan` | `tasks.md` and `task-critique.md` |
| `/proofline:tests` | `testplan.md`. The tests themselves go in your project's test folders |
| `/proofline:verify` | `verify-report.md`, and `user-test.md` when the app has a UI that can be started |
| `/proofline:review` | `review.diff`, `review-pass-1.md`, `review-pass-2.md` and `review-report.md` |
| `/proofline:ship` | `pr-body.md` |

A standalone verify is advice. It does not mark anything as verified.
A standalone review never posts comments on a pull request unless you ask.

## Why build has no standalone mode

A build is judged against approved tasks and frozen failing tests.
Without a run, there is nothing to judge it against.
Start a run with `/proofline:factory <requirement>`. Small changes take the simple pipeline.

## The same steps as the full run

Each phase command follows the same text as the full run.
The text for a phase lives in one file, `skills/factory/references/phase-<name>.md`, so the two never drift.
