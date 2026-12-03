# ask-conjecture-judge: the verdict (maintainers only)

Opens when a conjecture's research record is merged and, if it recommended Proceed, both adversary records. A
maintainer weighs the records under `CONJECTURES.md` and appends the entry to `ledger/conjectures.md`, crediting every
contributor by handle.

```json
"status": "Standing | Rejected | Routed",
"reason": "...",
"strongest_remaining_objection": "..."
```
Standing needs every test passed and both adversaries recommending Standing. Routed means a published conjecture was
found; the maintainer adds it to the open problems by the usual route.
