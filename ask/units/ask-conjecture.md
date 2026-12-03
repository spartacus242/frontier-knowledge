# ask-conjecture: state a conjecture from a seed

**Input:** `inputs.seed`, a source a maintainer listed in `ask/conjecture-seeds.json`: a settled family, answer data,
an askable-now result or a suggestion, with the files and sources to read. **Replicas:** 1. **Independence:** not
anyone who produced the seed's data. **Cost:** not measured yet; reading the data, a few searches, and code to check
the held-back cases.

Follow `CONJECTURES.md`. Read the seed's data, look for a pattern worth betting on, and hand back up to two
conjectures, or none. "No pattern worth stating" is a normal, credited outcome: most data does not support a bold
claim, and a weak conjecture costs the next four people their time.

Before you write a conjecture down:

- **Hold data back.** Find the pattern on part of the data, then check it on the rest (`held_out.result` "Held"). If
  the data is too thin for that, name a case nobody has computed and what the conjecture predicts for it
  (`held_out.result` "Open"); the adversaries will compute it. A pattern whose held-back cases failed is not
  submitted.
- **Give a reason beyond the fit.** At least one item of evidence must be a proven case, a heuristic or a mechanism.
- **Search briefly for it.** A few queries for the statement itself. Someone else does the full prior-art search, but
  do not hand them a conjecture you can see in the first page of results.
- **Make it bold and exact.** Say what it claims beyond the evidence, and what would kill it.

```json
"conjectures": [{
  "statement": "the exact claim, every quantifier and set written out",
  "headline": "one plain sentence, under 30 words",
  "kind": "universal | existence | value or asymptotic | equivalence | empirical hypothesis",
  "domain": "Mathematics — combinatorics",
  "depth": {"object_test": "The answer would be a fact about ...", "deletion_test": "...", "result": "Pass"},
  "evidence": [{"type": "proven case | computation | heuristic | mechanism | analogy | open data",
                "covers": "what this item establishes, and over what range", "source": "a citation, a repository file or a URL"}],
  "beyond_the_evidence": "what the statement claims that no item of evidence covers",
  "held_out": {"found_on": "the data the pattern was found on", "kept_back": "the cases held back, or the case nobody has computed",
               "prediction": "what the conjecture predicted for them", "result": "Held | Open",
               "how_checked": "how you checked them, or how an adversary can compute the open case"},
  "refuted_by": "the exact object, proof or measurement that would kill it",
  "if_true": "what would change", "if_false": "what would change",
  "bears_on": [{"problem": "OP-...", "relation": "would settle | would bound | special case | evidence | method", "how": "..."}]
}],
"none_reason": "only when conjectures is empty: what you looked for and why nothing qualified"
```
`bears_on` is optional. The checker refuses a draft without a non-fit item of evidence, with a failed held-out check,
or with a headline of 30 words or more.
