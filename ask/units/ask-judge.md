# ask-judge: Gate 5, the verdict (maintainers only)

Opens when a candidate's research record, both adversaries and every source check are merged. A maintainer weighs the
records under `LEDGER.md` Gate 5 and appends the ledger entry, crediting every contributor by handle.
For a question admitted as Provisional or Validated, the maintainer also adds its plain explanation for an expert in
its field to `ledger/legibility.json` (verify/UNITS.md, Legibility), written from the ledger entry and saying what
the question asks, what would count as an answer, why it looks unasked and where it is weakest. The open questions
page shows it beside the question as posed.

```json
"status": "Validated | Provisional | Rejected",
"reason": "...",
"strongest_remaining_objection": "...",
"promotion_condition": "for Provisional: exactly what would promote it"
```
