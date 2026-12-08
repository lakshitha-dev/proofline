# Phase: Proposal + mockup, gate 1 (human)

Run mode of `/proofline:propose`, and step 3 of the full `/proofline:factory` run. The run is at `researched or proposed`.
`F` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/factory.py"` · `C` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/checks.py"`. The rules at the top of the factory skill (dispatch and wait, a script decides, human gates are the human's) apply here too.

1. **proofline:architect** writes `proposal.md` (FR, Given/When/Then AC with `[UI]` marks, EC, data
   model, screens with permanent `SCR-n` ids, every decided question under *Decisions and answers* and every
   open one under *Open questions*) and runs `C proposal`.
2. **proofline:designer** writes the design tokens (`mockup/tokens.json`, W3C format), builds
   `mockup/index.html` with design-taste-frontend (app-screen mode) using only those tokens, writes
   `mockup/brief.md` (per screen: the ACs it shows, an `id` anchor, review points a person can check by
   looking, and `STATE` lines for empty, loading and error; `templates/mockup-brief.md`) and inspects the
   mockup until `mockup/inspect/report.json` has 0 FAIL. `set proposed` also refuses values that are not
   tokens and words a person cannot act on ("Submit", "Click here", "Something went wrong", Title Case).
   Steps 1 and 2 can run in parallel once the architect has listed the screens; send the designer the
   screen list. Raise both agents' `open_questions` (1b.5).
3. Publish the mockup for review. There is **one mockup and one link** for the requirement: load the
   `artifact-design` skill once and publish `specs/<c>/mockup/index.html` itself. Never copy it to
   `v<N>.html`; the script keeps every version as a private snapshot in `.factory/runs/<id>/mockup/v<N>/`.
   Then `F set proposed --url <link>`. The script fingerprints the page and each screen, saves the snapshot,
   records the link on the first publish (and warns if a later one differs), and writes `approval.md` (one
   row per screen with its status, plus the version history).
4. Show the human: the outcome, the ACs as a short list, the screens, the open questions, the estimate,
   and the link. Ask open blocking/raised questions first (`F clarify answer …`), then ask them to approve
   or to request changes. If the person or the client left comments on the published page, read them with
   the ArtifactComments tool, read them back to the person, and record only what they confirm.
   - **Changes** → record them: `F mockup reject --by "<their name>" --screen SCR-n --text "<what to change>"`
     (repeat `--screen`/`--text` per item; `ALL` for every screen). Each becomes an item FB-n in
     `specs/<c>/feedback.md`; screens with no item are recorded as OK in this version. Then:
     1. if an item changes what an AC says, **proofline:architect** updates `proposal.md` (or raises a T7
        question when it contradicts an AC or a decision);
     2. **proofline:designer** in revise mode edits `mockup/index.html` in place and answers every open
        item in `brief.md` (`ADDRESSES: FB-n | …`, `DECLINED: FB-n | why`, and `CHANGED: SCR-n | why` for
        any other screen that moved); `F mockup diff` shows what changed and what is still unanswered;
     3. `F mockup stamp` writes the revision banner at the top of the page (version, each item and its
        answer, screens that changed unasked). The banner never changes the fingerprint;
     4. publish `index.html` again **to the same link**, then `F set proposed --url <link>`. The gate
        refuses an unanswered item, an "addressed" screen that did not change, and a banner from an older
        version; a screen that changed without a request only warns.
     When the same screen comes back a third time, the script logs a `revision-loop` incident and suggests
     a short call or a clarify question: offer that before a fourth version.
   - **Approved** → `F set mock_approved --by "<their name>"`. It refuses while a blocking or raised
     question is open and when anything changed after the version they saw (show it again). It closes the
     answered feedback, freezes the proposal, research and mockup, records who approved which version, and
     prints `next`. **Go straight on to the plan steps** (`phase-plan.md`); do not ask again.
