# Mockup brief: {{title}}

<!--
  Written by the designer next to mockup/index.html, ported from SpecClaw's prototype brief.
  The prose is for people. The Directives section at the end is for factory.py, which reads it line by
  line at `set proposed` and nowhere else. A screen with no SCREEN line does not exist for the approval,
  the approval record (approval.md) or the UI review after the build (ui-review.md).

  Rules factory.py checks:
  - every [UI] AC appears on at least one SCREEN line
  - every SCREEN id is also in the proposal's Screens section, and its #anchor is an id="…" in index.html
  - every SCREEN has at least one REVIEW-POINT, each naming the AC or EC it protects
  - a review point is one statement a person confirms by looking at the screen
      good: "A submitted request shows as Pending at the top of My leave"     (protects AC-1)
      good: "The end date picker refuses a date before the start date"       (protects EC-1)
      bad:  "Layout is correct"              (nothing to check)
      bad:  "Uses the shared table component" (an implementation note, not something a person sees)
  - a screen keeps its id in every later version; a new screen takes a new id
  - PROVISIONAL cites a question in the clarify record; the screen cannot be approved while it is open
  - every SCREEN declares its empty, loading and error states with an anchor in index.html, or waives one with
    `n/a | <why>`; each declared state gets an e2e or visual test named SCR-n/<state>
  - mockup/tokens.json (W3C design tokens) holds every colour, spacing, radius and font the mockup uses
  - words: buttons name the action, links name where they go, errors say what to do next, sentence case
-->

## What this mockup is for

{{purpose}}

## Screens

### SCR-1 — {{screen name}}

- **Shows:** AC-1, AC-2
- **Roles:** who can open it and what each role sees
- **Data:** the fields, each from an AC, FR or the data model
- **States:** filled, empty, loading, error, validation (each with its own anchor)
- **Behaviour the ACs do not state:** none, or `PQ-n` (raised, never decided here)

## Directives

```
SCREEN: SCR-1 | <screen name> | #<anchor id in index.html> | AC-1,AC-2
REVIEW-POINT: SCR-1 | AC-1 | <what a person sees on this screen when AC-1 holds>
PROVISIONAL: SCR-1 | PQ-001
STATE: SCR-1 | empty | #<anchor of the empty state>
STATE: SCR-1 | loading | #<anchor of the loading state>
STATE: SCR-1 | error | #<anchor of the error state>
STATE: SCR-1 | long-text | n/a | <why this screen has no such state>
```
