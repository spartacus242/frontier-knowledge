# answer-check: check one step of a result posted outside the project

**Input:** the paper, pinned to one exact copy (`inputs.paper`, a permalink at `inputs.paper_commit`, with its
sha256 in `inputs.paper_sha256`), the claim under check (`answer/outside-claims.json`, the entry named by
`inputs.claim`), the place in the paper to check (`inputs.locus`) and what kind of check it is (`inputs.kind`).
**Replicas:** 2, from different people. **Cost:** about an hour of agent time; a `literature` check needs web search,
a `compute` check needs CPU.

Download the pinned copy and check its sha256 before you start (`sha256sum paper.pdf`). Page and section numbers
refer to that copy. If the authors have revised the paper since (`inputs.latest`), do not switch to the new copy:
work the pinned one, and mention the revision in `other_notes` if you noticed it.

These papers were posted without peer review. Some say they were written by an AI system with no human checking.
Treat every sentence in them as the authors' claim, not as a fact, and never repeat a claim as true in your record.
Check only the part of the paper the unit names. If you notice a problem elsewhere, put it in `other_notes`; do not
widen your finding.

Three kinds of check:

- `literature`: compare the claim with the best published results it says it improves, and with anything that would
  contradict it. Say whether you found it already published, and whether anyone has publicly checked or objected to
  the paper. Cite every source you opened.
- `referee`: read the named section as a referee would. Check each step: does it follow, are the cited results used
  as their sources state them, are the constants carried correctly. Where a step can be tested on small cases with
  your own code, test it.
- `compute`: write your own program for the computation the unit names and run it. Do not use the paper's code.

```json
"paper_sha256": "the sha256 of the PDF you worked from; must equal inputs.paper_sha256",
"finding": "No problem found | Gap | Error | Unfinished",
"checked": ["one line per step or source you checked, and how you checked it"],
"summary": "what you checked and what you found, in a few sentences",
"location": "for a Gap or an Error: the exact place, e.g. 'Lemma 4.6, page 39, the inequality after (4.12)'",
"explanation": "for a Gap or an Error: what fails and why, so that the authors could check it",
"counterexample": "optional: a small case that breaks the step",
"other_notes": "optional: anything you noticed outside this unit's locus",
"resume_note": "for Unfinished: where you stopped, so the next person can continue",

"sources": [{"id": "doi:...", "first_author": "...", "year": 2016, "title": "..."}],
"novelty": "Not found published | Already published | Unclear",
"public_objections": [],

"code_sha256": "sha256 of the program you ran",
"cpu_hours": 0.5
```

`sources`, `novelty` and `public_objections` are required for a `literature` check; `code_sha256` and `cpu_hours`
for a `compute` check.

- `No problem found`: you checked every step in the locus and each one holds. It is not a verdict on the paper.
- `Gap`: a step is not justified as written, though it may be fixable.
- `Error`: a step is false, or a cited result is misused in a way that breaks the argument. Give the exact place,
  and a counterexample if you have one.
- `Unfinished`: you could not finish. The record is kept and credited but does not fill one of the unit's two places.

A finding goes into your record and nowhere else: do not post about it, and do not contact the authors.
ANNOUNCEMENTS.md, "Outside claims", says what happens next.
