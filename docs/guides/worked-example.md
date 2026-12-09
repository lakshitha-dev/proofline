---
title: A worked example, end to end
parent: Guides
nav_order: 3
---

# A worked example, end to end

This page follows one feature from the first command to the closed run.
It shows each thing you type and what you see in return.

The example adds **"Leave requests with manager approval"** to an existing .NET and React app.
The app has already been set up, as in steps 1 and 2 of [Use it on an existing project]({{ site.baseurl }}{% link guides/existing-project.md %}).

## Step by step

| # | You type or do | What happens | What you see |
| --- | --- | --- | --- |
| 1 | `/proofline:factory Staff request leave; their manager approves or rejects it; HR sees the totals` | Intake reads the request, checks it for injected instructions, and puts it in the code lane on the full pipeline | A short brief: the outcome, draft acceptance criteria and assumptions |
| 2 | Answer the questions in chat, for example "managers are the employee's line manager; take the recommendation for the rest" | Each answer is recorded with your name through a permission prompt. Sign-in and tenancy are already known from earlier runs | Numbered questions (`SQ-n`, `CQ-n`), each with options and a recommendation |
| 3 | Nothing | The researcher checks the current docs for your libraries and cites the versions | `research.md` |
| 4 | Open the mockup link | The architect writes the proposal. The designer builds a clickable mockup with screens `SCR-1` (my requests), `SCR-2` (new request) and `SCR-3` (approvals) | The proposal, with Given/When/Then criteria and edge cases, and one mockup link |
| 5 | "On SCR-3, show the remaining balance next to each request" | Your note is recorded as `FB-1`, and the designer edits the **same** mockup | The same link, now with a banner showing FB-1 on SCR-3 and how it was addressed |
| 6 | "Approve" | A permission prompt records that you approved this exact version | The run goes straight on to planning |
| 7 | Watch the tracker | The architect splits the work into one-file tasks and the task critic checks them. The test-engineer writes failing tests first. Then developers build in waves, one commit each | A live page showing waves, tasks, tests passing and the cost so far |
| 8 | Nothing, or answer if asked | A failing task is retried, then split. Between waves the app must boot and all tests, including your existing ones, must pass | Progress on the tracker, with each agent's result in the journal. You are asked only if a task fails at every rung of the ladder |
| 9 | Open the UI review page and sign each screen | Verify runs: tests, accessibility, fidelity to the mockup at three widths, and the black-box user-tester. The UX critic adds notes | Each built screen side by side with its mockup. You sign with `ui-review sign SCR-1` (or `all`) |
| 10 | Nothing | Two review passes run on another model. Each P0 or P1 becomes a fix task that is built and verified like any other task | The review report |
| 11 | Open the PR when asked | Release-docs writes the PR body, the evidence pack and the cost report. The guard asks before the push | `evidence.md`: each criterion traced to its tasks, commits, tests and screens |
| 12 | Merge, then close the run | `set done` waits until every mistake in the run has a lesson you decided on | Lessons to approve or reject. Approved lessons reach every later run |

## Terms used in the table

- **Acceptance criterion (AC).** One testable statement of what the change must do, written as Given, When, Then.
- **`SQ-n`, `CQ-n`.** Question ids. `SQ` is a standard question from a fixed list. `CQ` is a question about this requirement.
- **`SCR-n`.** The permanent id of a screen.
- **`FB-n`.** The id of one change you asked for on the mockup.
- **P0, P1.** The two most serious levels of a finding. An open P0 or P1 stops the run from moving on.
- **The ladder.** The fixed steps a failing task climbs: retry, then split or three parallel attempts, then a person.

## If you change your mind after approving

Say so. For example:

```text
make SCR-2 a dialog instead of a page
```

This records a `mockup change`. Only that screen's tasks are rebuilt. The other screens keep their sign-off.

## Read more

- [Human gates]({{ site.baseurl }}{% link concepts/human-gates.md %}) explains steps 2, 6, 9 and 12.
- [The living mockup]({{ site.baseurl }}{% link concepts/living-mockup.md %}) explains steps 4 to 6.
- [Atomic tasks and tests first]({{ site.baseurl }}{% link concepts/atomic-tasks.md %}) explains steps 7 and 8.
- [Evidence]({{ site.baseurl }}{% link concepts/evidence.md %}) explains the tracker and `evidence.md`.
