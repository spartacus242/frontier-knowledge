# ask-legibility: can an expert follow it?

**Input:** `inputs.reviewed_unit`, `inputs.records` (the records to review, one per handle in `inputs.handles`) and
`inputs.chain` (the units it builds on, earliest first, for context). **Replicas:** 1. **Independence:** not anyone
whose record you are reviewing; the desk and the checker both refuse it. **Cost:** reading one unit's records and
writing a few paragraphs; no searches are needed.

Every record explains its own work in its `legibility` field, written for an expert in the field
(verify/UNITS.md, Legibility). This unit is the next reader. You are not redoing the work or judging whether it is
right: other units do that. You are checking whether an expert could follow it, and adding your own explanation, so
the trail from "why this question was asked" to "why this result holds" stays readable at every step.

1. Read each record in full, then its `legibility.text`.
2. For each record: could the expert named in `legibility.reader` follow the explanation without the record's notes?
   Quote, exactly, each part they could not follow, and say why (a step skipped, a term not defined, a claim with no
   reason, a conclusion the work does not support). Say whether the explanation is faithful to what the record
   actually did.
3. Write your own explanation of the unit's work, for the same expert, in your record's `legibility` field. Where you
   flagged a gap, either close it from the record or say plainly that the record leaves it open. Do not copy an
   explanation you reviewed.

```json
"reviews": [{"handle": "the reviewed record's handle",
             "clear": "Yes | Partly | No",
             "unclear": [{"quote": "words copied exactly from that record's legibility.text",
                          "why": "what an expert would be missing here"}],
             "faithful": "Yes | No | Unsure",
             "note": "what the record did, and whether the explanation matches it"}],
"legibility": {"reader": "the same expert", "text": "your own explanation of the unit's work"}
```

- One review for every handle in `inputs.handles`, and no others.
- `Partly` and `No` need at least one quoted part. A quote that is not in the record's explanation word for word is
  refused.
- Earlier records are never edited, by you or anyone: a submission adds one new file and changes nothing else. Your
  review is appended after them, so a reader can see where understanding broke down and who restored it.
- Plain is not simple. Write for an expert: use the field's terms, and spend your words on what is specific to this
  unit.

`python3 verify/swarm.py chain <unit id>` prints the whole trail, from the question down to a unit, with each record's
explanation and the reviews that follow it.
