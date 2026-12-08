# Standard question bank

**Bank version:** 1

<!--
  Read by scripts/clarify.py (it splices Type, Blocking, Scope, Options and Proposed default into
  clarifications.md verbatim) and by the intake-analyst (it judges Applicability and writes the
  Finding / Why it matters for this requirement).

  Every entry has a permanent SQ-NNN id, assigned here, never per project: SQ-002 means "sign-in and
  access" in every project. New entries take the next free number. A retired entry stays as a
  tombstone heading ("## SQ-00N — withdrawn <date>, superseded by SQ-0NN") and is never renumbered.

  Scope: project  - the answer holds for the whole project. Once a named person decides it, later
                    runs reuse the decision (shown as "decided in run R by N on D") and do not ask again.
          run      - asked for each requirement.

  Entry format (parsed line by line; keep it exact):

  ## SQ-NNN — <short title>
  - **Type:** DECISION | DATA | SCOPE | DEFECT | GAP | CONFLICT
  - **Blocking:** yes | no
  - **Scope:** project | run
  - **Question:** <generic wording; the analyst words it for this requirement in the Finding>
  - **Options:**
    1. <option>
    2. <option>
  - **Proposed default:** <option number with a reason, or "unknown — ask explicitly">
  - **Applicability:** <when it applies; what "not applicable" looks like>

  The bank never names a product, vendor or framework as an option. Options that need one say
  "(state which)", and the research step supplies the candidates for this requirement.
-->

## SQ-001 — Users and roles

- **Type:** SCOPE
- **Blocking:** yes
- **Scope:** run
- **Question:** Who uses this, and which roles see or do different things?
- **Options:**
  1. One kind of user; everyone sees and does the same.
  2. Several roles with different permissions (name each role and what it may do).
  3. Public visitors plus staff who manage what the visitors submit.
- **Proposed default:** unknown — ask explicitly.
- **Applicability:** Always applicable. Even an internal tool has users, and the roles drive the screens, the sign-in and the access tests.

## SQ-002 — Sign-in and access

- **Type:** DECISION
- **Blocking:** yes
- **Scope:** project
- **Question:** How do people sign in, and is anything open without signing in?
- **Options:**
  1. Reuse the sign-in the existing app already has.
  2. Add sign-in with the organisation's identity provider (state which).
  3. No sign-in: the feature is public.
- **Proposed default:** 1 when the project already has sign-in; otherwise unknown — ask explicitly.
- **Applicability:** Always applicable. "No sign-in" is an answer that has to be made on purpose, never assumed.

## SQ-003 — Where it lives

- **Type:** DECISION
- **Blocking:** yes
- **Scope:** run
- **Question:** Where does this live: inside an existing app, as a new app, or on a public website?
- **Options:**
  1. Inside the existing app (state the area or menu).
  2. A new standalone app.
  3. A page on the public website.
- **Proposed default:** 1 when the request names an existing app; otherwise unknown — ask explicitly.
- **Applicability:** Always applicable.

## SQ-004 — Data it starts with

- **Type:** SCOPE
- **Blocking:** yes
- **Scope:** run
- **Question:** Does it start empty, import existing data, or read live data from another system?
- **Options:**
  1. Starts empty.
  2. One-off import of existing data (state from where and roughly how much).
  3. Reads live from another system (state which).
- **Proposed default:** 1 (starts empty), unless the request mentions existing records.
- **Applicability:** Applicable whenever the feature stores or shows records. Not applicable to a pure calculation or a static page.

## SQ-005 — Other systems it talks to

- **Type:** SCOPE
- **Blocking:** yes
- **Scope:** run
- **Question:** Does it send to or receive from another system (email, CRM, payments, files, an API)?
- **Options:**
  1. No other systems.
  2. Yes (name each system and what goes each way).
  3. Later: build without it now and plan the integration as a follow-up.
- **Proposed default:** 1 (no other systems), unless the request names one.
- **Applicability:** Always applicable. An integration found late is the most common cause of a re-plan.

## SQ-006 — Personal or sensitive data

- **Type:** DECISION
- **Blocking:** yes
- **Scope:** run
- **Question:** Does it handle personal or sensitive data, and who may see it and for how long?
- **Options:**
  1. No personal data.
  2. Personal data (state which fields, who may see them and how long they are kept).
  3. Regulated data (state the rule that applies).
- **Proposed default:** unknown — ask explicitly.
- **Applicability:** Applicable whenever the feature stores or shows information about people. Not applicable when it handles none.

## SQ-007 — Whose data each user sees

- **Type:** DECISION
- **Blocking:** yes
- **Scope:** project
- **Question:** Is there one organisation, or several whose data must stay apart?
- **Options:**
  1. One organisation; every user works on the same data.
  2. Several organisations; each sees only its own data.
  3. Several organisations with some shared data (state what is shared).
- **Proposed default:** 1 unless the project already separates tenants, in which case 2.
- **Applicability:** Applicable whenever data is stored. Not applicable to a stateless page.

## SQ-008 — Notifications

- **Type:** SCOPE
- **Blocking:** no
- **Scope:** run
- **Question:** Should anyone be told when something happens (submitted, approved, overdue)?
- **Options:**
  1. No notifications.
  2. Email (state who gets which message).
  3. In-app only.
- **Proposed default:** 1 (no notifications); a follow-up can add them.
- **Applicability:** Applicable when the feature has a status that changes or a hand-off between people. Not applicable otherwise.

## SQ-009 — Volume and speed

- **Type:** DECISION
- **Blocking:** no
- **Scope:** project
- **Question:** Roughly how many users and records, and how fast must it feel?
- **Options:**
  1. Small: under a few hundred users and tens of thousands of records; normal page speed.
  2. Larger: paging, search indexes or caching are needed from the start (state the numbers).
  3. Not known yet: build for option 1 and measure.
- **Proposed default:** 3.
- **Applicability:** Always applicable.

## SQ-010 — Devices, browsers and accessibility

- **Type:** DECISION
- **Blocking:** no
- **Scope:** project
- **Question:** Which devices and browsers must it work on, and what accessibility level?
- **Options:**
  1. Current desktop and mobile browsers, WCAG 2.2 AA.
  2. A wider list (state which browsers, devices or assistive tech).
  3. Desktop only, WCAG 2.2 AA.
- **Proposed default:** 1.
- **Applicability:** Applicable whenever there is a screen. Not applicable to an API or a background job.

## SQ-011 — Look and feel

- **Type:** DECISION
- **Blocking:** no
- **Scope:** project
- **Question:** Should the screens follow the existing app's look, a brand guide, or a new direction?
- **Options:**
  1. Follow the existing app exactly.
  2. Follow a brand guide (state where it is).
  3. A new direction, chosen in the mockup.
- **Proposed default:** 1 when there is an existing app; otherwise 3.
- **Applicability:** Applicable whenever there is a screen.

## SQ-012 — Technology stack

- **Type:** DECISION
- **Blocking:** yes
- **Scope:** project
- **Question:** Which language, framework and database will the new app use?
- **Options:**
  1. Adopt the research recommendation (named with versions in research.md).
  2. A stack the client or team requires (state which).
  3. The same stack as another app the team runs (state which).
- **Proposed default:** 1, once research.md names it; before research, unknown.
- **Applicability:** Applicable only to a new app (SQ-003 option 2 or 3 with no existing code). Not applicable inside an existing app: its stack is already decided.

## SQ-013 — Reports and exports

- **Type:** SCOPE
- **Blocking:** no
- **Scope:** run
- **Question:** Are reports, exports, printouts or PDF letters part of this?
- **Options:**
  1. None in this requirement.
  2. Yes (state each one and its format).
  3. Later, as a follow-up.
- **Proposed default:** 1.
- **Applicability:** Applicable when the request mentions reports, exports, printing, letters or downloads. Not applicable otherwise.

## SQ-014 — Languages, dates and money

- **Type:** DECISION
- **Blocking:** no
- **Scope:** project
- **Question:** Which languages, date formats, time zones and currencies does it use?
- **Options:**
  1. One language, the organisation's local date format, time zone and currency (state which).
  2. Several (state each).
  3. Follow each user's browser settings.
- **Proposed default:** 1.
- **Applicability:** Applicable whenever the feature shows dates, times or amounts, or text to people in more than one country.

## SQ-015 — First release

- **Type:** SCOPE
- **Blocking:** no
- **Scope:** run
- **Question:** What must the first release include, and is there a date?
- **Options:**
  1. Everything in the proposal, no fixed date.
  2. A smaller first slice by a date (state the slice and the date).
  3. Everything by a date (state the date).
- **Proposed default:** 1.
- **Applicability:** Applicable to every requirement of size M or L. Not applicable to size S.
