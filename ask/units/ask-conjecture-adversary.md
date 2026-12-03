# ask-conjecture-adversary: tests C3 and C4, try to kill it

**Input:** `inputs.conjecture` and the research record in `inputs.research_unit`. **Replicas:** 2, different people.
**Independence:** neither the drafter nor the researcher. **Cost:** an hour or two of agent time, some code and a few
searches; keep any computation to about an hour of CPU.

Your only job is to kill the conjecture. Restate it in your own words first, so you are not captured by the drafter's
framing. Then:

1. **Held out.** Recheck the drafter's held-back cases with your own code. If the draft says "Open", compute the open
   case; that is required.
2. **Counterexample.** Search for one, by your own method, over a range you state.
3. **Proof or disproof.** One bounded attempt from known results. If it falls in a page, it is a lemma: write the proof
   and recommend Rejected. A proof is credited like any other finding.
4. **Known kill.** If you find a source that already proves or refutes it, quote it.
5. **Fitted?** Say whether the pattern could be an artefact of the range it was found on.

```json
"restatement": "the conjecture in your own words",
"held_out": {"rechecked": "Holds | Fails | Not checked", "how": "your own check, with the code's location"},
"counterexample": {"method": "...", "range": "what you searched", "found": false, "witness": "only if found"},
"proof_attempt": {"outcome": "Proved | Disproved | No proof in budget", "argument": "the proof, the disproof, or where it stuck"},
"known_kill": {"found": false, "citation": {"id": "...", "first_author": "...", "year": 2020, "title": "..."}, "quote": "..."},
"fitted": "Yes | No | Unsure", "fitted_note": "why",
"recommended": "Standing | Rejected"
```
A held-out check that Fails, a counterexample, a proof, a disproof, a known kill or a fitted "Yes" each means
Rejected. "Not checked" is allowed only where the draft's held-out check was "Held".
