# Ask, don't guess

Ported from SpecClaw's pending-questions buffer. When an agent would otherwise have to assume an answer,
it raises a question instead. The question gets a permanent id (`PQ-n`), shows up in `clarifications.md`
and `options-pack.md`, and **blocks the mockup approval until a named person answers it**. An undecided
behaviour question means nobody agreed to that behaviour, whoever signs the screens off.

## When to raise one (these triggers, and only these)

| Trigger | When |
|---|---|
| T1 | a control, field or format the ACs and the intake do not define |
| T2 | two sources contradict each other (intake, research, existing code, docs) |
| T3 | a rule with more than one plausible reading and nothing that settles it |
| T4 | the request asks for something that looks like a defect or a contradiction |
| T5 | a capability nothing in the stack or the research provides |
| T6 | an order, default value or message users will see that nobody specified |
| T7 | the mockup or design changes or adds behaviour the ACs do not state |

Anything else you cannot cite is left out or marked as an assumption, not asked.

## How

Agents have no factory.py access for this. Put each question in your JSON block's `open_questions`:

```json
{"title": "Does a rejected request need a reason?", "type": "DECISION", "trigger": "T7",
 "source": "designer", "blocks": ["AC-3", "SCR-2"],
 "finding": "The reject dialog in the mockup has a reason box; no AC mentions a reason",
 "options": ["Reason required", "Reason optional", "No reason box"],
 "default": "1, the manager's reason is what the employee needs to re-apply",
 "candidates": "required / optional / none"}
```

- `blocks` names every id the question holds up (AC-n, FR-n, SCR-n).
- `default` is a real proposed default with a one-line reason. "Unknown — needs a human answer" is
  allowed as a last resort; an empty default is not.
- Check `clarifications.md` first. If a question already covers it, cite that id instead of a duplicate.
- Never write the assumed answer into the proposal, the mockup or the brief as if it were decided. Build
  the proposed default, label it, and (designer) add `PROVISIONAL: SCR-n | PQ-n` to the brief.

The orchestrator records them: `factory.py clarify raise --from <file.json>` (a list of these objects).
