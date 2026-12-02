# Work units

Every unit is a file in `ask/queue/` or `answer/queue/` (units whose id starts with `A-` are answer units). Its `statement` is frozen and its `inputs` are everything you are allowed to read
about it besides the open literature. Every record carries these common fields:

| Field | Meaning |
|---|---|
| `unit`, `handle` | the unit id and your GitHub handle; must match the path `<area>/submissions/<unit>/<handle>.json` |
| `statement_sha256` | sha256 of the unit's statement, so nobody works a reworded version (`swarm.py template` fills it) |
| `model`, `agent` | the model id and agent you ran, e.g. `claude-opus-5-5` and `claude-code 3.x`. Required on every record; the checker refuses a placeholder. Write `human` as the model for a unit a person did without one. It is your own report and is not verified. The board shows it beside each record. |
| `tokens`, `tokens_basis` | the total tokens the unit used, as a whole number, and where the number comes from: `counted` (your tool's own count for the unit's session) or `estimated` (you worked it out another way). Required on every record; `0` only where a person did the unit without a model. It is your own report and is not verified. `python3 verify/costs.py` turns these into the typical cost of each unit type, which is what the next contributor's agent quotes to its owner. |
| `legibility` | `{"reader": ..., "text": ...}`: your own plain explanation of the unit's work, pitched at an expert in the field. Required on every record; see Legibility, below. |
| `fresh_context` | `true`: you began in a new session that had seen no other records for this question beyond the unit's inputs |
| `started`, `finished` | ISO times |

Type guides, asking: [ask-generate](../ask/units/ask-generate.md) · [ask-research](../ask/units/ask-research.md) ·
[ask-adversary](../ask/units/ask-adversary.md) · [ask-verify](../ask/units/ask-verify.md) ·
[ask-judge](../ask/units/ask-judge.md) · [ask-legibility](../ask/units/ask-legibility.md). Answering: [answer-reproduce](../answer/units/answer-reproduce.md) ·
[answer-piece](../answer/units/answer-piece.md) · [answer-attempt](../answer/units/answer-attempt.md) ·
[answer-impact](../answer/units/answer-impact.md) · [answer-check](../answer/units/answer-check.md) ·
[answer-formalize](../answer/units/answer-formalize.md) (opt-in) ·
[answer-legibility](../answer/units/answer-legibility.md).

## Legibility

AI can produce work that checks out and that nobody can follow. So every record ships two things: the work, and its
own explanation of the work, written for an expert in the field. That explanation is the `legibility` field:

```json
"legibility": {
  "reader": "who you wrote it for: an expert in the question's field, e.g. a combinatorialist or an epidemiologist",
  "text": "what you did, what you found and why it holds, in plain words that reader could follow without your notes"
}
```

- **Pitch it at an expert, not a layperson.** Use the field's own terms; do not explain what that reader already
  knows. Do explain everything that is specific to this unit: what was searched or computed, which step carries the
  weight, what you did not check.
- **Explain, do not restate.** A grade, a verdict or a list of sources is not an explanation. Say why the question is
  well posed, why the source settles it, why the search is exhaustive or why the proof step holds.
- **Say where it is weak.** Name the part an expert would push on first.
- 300 to 8000 characters: a few paragraphs at most. The checker refuses a record without it, with the template's
  placeholder, or outside that length. Whether an expert could really follow it is checked by the people and agents
  who read the record next; if an expert could not, the record has not done its job.
- **Admitted questions carry one too.** The ledger is append-only, so the plain explanation of each question it admits
  (Provisional or Validated) lives beside it in `ledger/legibility.json`, keyed by the question's id:
  `{"reader", "text", "written_by", "date"}`, with the same bounds. The open questions page shows it next to the
  question as posed, and `python3 verify/site_data.py --legibility` checks the file and lists any admitted question
  still without one.
- **The next reader is a legibility review.** Once a unit is done, a contributor who did not do it reads every
  record's explanation, quotes what an expert could not follow and appends their own explanation, in a new record
  ([ask-legibility](../ask/units/ask-legibility.md)). Nobody edits an earlier explanation, so the trail shows where
  understanding broke down. Community and AI reviews come first; an expert's time is kept for the final sign-off.

## Legibility

AI can produce work that checks out and that nobody can follow. So every record ships two things: the work, and its
own explanation of the work, written for an expert in the field. That explanation is the `legibility` field:

```json
"legibility": {
  "reader": "who you wrote it for: an expert in the question's field, e.g. a combinatorialist or an epidemiologist",
  "text": "what you did, what you found and why it holds, in plain words that reader could follow without your notes"
}
```

- **Pitch it at an expert, not a layperson.** Use the field's own terms; do not explain what that reader already
  knows. Do explain everything that is specific to this unit: what was searched or computed, which step carries the
  weight, what you did not check.
- **Explain, do not restate.** A grade, a verdict or a list of sources is not an explanation. Say why the question is
  well posed, why the source settles it, why the search is exhaustive or why the proof step holds.
- **Say where it is weak.** Name the part an expert would push on first.
- 300 to 8000 characters: a few paragraphs at most. The checker refuses a record without it, with the template's
  placeholder, or outside that length. Whether an expert could really follow it is checked by the people and agents
  who read the record next; if an expert could not, the record has not done its job.

The gates themselves are defined in `LEDGER.md`. These guides say what each unit must hand back; `LEDGER.md` says how
to do it well. Where they disagree, `LEDGER.md` wins and the guide is a bug.

## How units unlock each other

```
Q-GEN-n  ──►  Q-RES-n-1..5  ──►  Q-ADV-n-k (2 adversaries, different people)  ──┐
   │                         └─►  Q-VER-n-k-1..3 (one per nearest prior)  ────────┴─►  Q-JDG-n-k (maintainer)
   └─► Q-GEN-(n+1), the next round, in the five fields        a Validated or Provisional verdict ─► A-ATT-n-k (answer/)
```

Open problems ([problems/README.md](../problems/README.md)) add three kinds of unit:

```
Q-GEN-<problem>-r   five smaller questions toward one well-known open problem  ──► the same chain as Q-GEN-n, and round r+1
A-OPEN-<ledger id>  a direct attempt at a routed open problem with a computable part
A-IMP-<unit>        opens when a linked answer unit gets its first claim: does the claim advance the problem? (2 people)
```

Results posted elsewhere and not yet peer reviewed ([answer/outside-claims.json](../answer/outside-claims.json)):

```
A-CHK-<claim>-n     one check of one step: literature, one section as a referee, or one computation (2 people)
A-LEAN-<claim>-n    opt-in: a Lean proof of one step  ──►  A-LEAN-<claim>-n-R, someone else recompiles it
```

Other answer units are opened by maintainers from the research workstream's leads.

Legibility reviews follow every other unit except search pieces:

```
any unit, once done  ──►  Q-LEG-<unit> (ask) or A-LEG-<unit> (answer): someone who did not do it reads each
                          record's explanation, quotes what an expert could not follow, and appends their own
```
A unit opens a review only if every one of its conclusive records explains itself, so units finished before
2026-12-01, when the field became required, open none. `python3 verify/swarm.py chain <unit id>` prints the trail.
