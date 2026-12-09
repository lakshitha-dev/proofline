---
title: The living mockup
parent: Concepts
nav_order: 3
---

# The living mockup

This page explains how the mockup works: one page at one link, and a recorded path for every way it can change.

## One mockup, one link

A requirement has **one mockup and one link**, from the first draft to the signed UI.
People keep the link they were sent. It always shows the current version.

The mockup is a clickable HTML page, `mockup/index.html`.
It is published as a Claude artifact, which is a page hosted by Claude at a link you can share.
Every version you were shown is also kept privately in `.factory/runs/<id>/mockup/v<N>/`.

```mermaid
flowchart LR
    shown["proposed<br/>vN at the link"] -->|"mockup reject<br/>FB-n per screen"| revise["designer edits<br/>index.html in place"]
    revise -->|"mockup stamp<br/>same link"| shown
    shown -->|"set mock_approved"| plan["plan, tests, build"]
    plan -->|"mockup change"| shown
    plan -->|"mockup conflict"| decide{"you decide"}
    decide -->|"change"| shown
    decide -->|"deviation / keep"| plan
    plan -->|"ui-review: accept-built"| plan
```

## What comes with the mockup

- **Screens with permanent ids.** Each screen has an id such as `SCR-1`.
- **A mockup brief.** `mockup/brief.md` maps each screen to its anchor in the page and to its acceptance criteria. It also lists review points, which are things a person checks by looking. Every acceptance criterion marked `[UI]` must be on a screen.
- **States.** Every screen declares its empty, loading and error states, or says why it has none.
- **Design tokens.** `mockup/tokens.json` holds the colours, spacing and fonts. The mockup uses only those tokens.
- **An inspector report.** The mockup is inspected until `mockup/inspect/report.json` has 0 FAIL.
- **Words a person can act on.** A bare "Submit", "Click here", "Something went wrong", Title Case or placeholder text is refused.

## Asking for changes before you approve

Say what to change, screen by screen. The factory records each note:

```bash
F mockup reject --by "<you>" --screen SCR-2 --text "<what to change>"
```

- Each note becomes an item `FB-n` in `feedback.md`.
- Screens you did not mention are marked OK in that version.
- The designer edits `mockup/index.html` in place and answers every note in `brief.md`. An answer is `ADDRESSES`, or `DECLINED` with a reason.
- `mockup stamp` puts a revision banner at the top of the page. The banner shows the version, each note and its answer, and any screen that changed without being asked.
- The page is published again to the same link.

The gate refuses a note with no answer. It also refuses a screen marked addressed that did not change.
A screen nobody asked about that changed only causes a warning.

The third rejection of the same screen is logged. The factory then suggests a short call or a clarify question.

## Approving

Say "approve". A permission prompt records that you approved this exact version.
The run then continues to planning without asking again.

## How the factory knows which screens changed

Each screen's part of the page is hashed. The hash covers the screen's anchor, its state anchors, and the shared styles and tokens.
The factory compares the hashes between versions.

## Changing your mind after approval

`mockup change` works from approval up to `pr_ready`:

```bash
F mockup change --by "<you>" --screen SCR-2 --text "<what to change>"
```

- It unfreezes only the proposal, the research and the mockup.
- It does not count as a build loop.
- It replays only the UI tasks of screens whose mockup changed.
- Sign-offs of other screens stay.

## When a screen cannot be built as drawn

The developer stops and reports that the mockup is not feasible. The factory records a `mockup conflict`.
You choose one of three ways:

1. **Change the mockup** for that screen.
2. **Accept a deviation** for that screen. Fidelity on that screen is then reported, not enforced, and the UI review shows the deviation.
3. **Keep the mockup** and retry the task.

The run cannot move to verify until every conflict is decided.

## When you prefer what was built

At the UI review, you can say the built screen is right:

```bash
F mockup accept-built SCR-2 --by "<you>"
```

The designer updates only that screen from the built screenshots.
The version goes up, no task is replayed, and you sign the screen again.

## Signing the built screens

After the build, `F ui-review page` writes a page that shows each built screen side by side with its mockup.
You sign each screen against its review points:

```bash
F ui-review sign SCR-1 --by "<you>"
```

Use `all` to sign every screen. Use `--not-ok --note "<what differs>"` when a screen is wrong.
`set done` waits until every screen is signed.
Signing every screen freezes the Playwright screenshot baselines.

## Comments on the published page

If someone leaves comments on the published mockup, the orchestrator reads them back to you.
It records only what you confirm. A comment nobody confirms is not a feedback item.

## Limits

Screen fingerprints follow anchors. A change to a shared token marks every screen as changed.
See [Known gaps and limits]({{ site.baseurl }}{% link known-gaps.md %}).
