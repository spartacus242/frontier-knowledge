# Conjecture pilot, 2026-12-03

The first trial of the conjecture stage (`CONJECTURES.md`), run on three seeds, one from each of the first three seed
sources. It ran in a throwaway copy of the repository (`run.py`), so no unit opened on the live queue, no issue was
opened, and nothing shows on the site. Each unit was done by a separate agent with a fresh context that had not seen
the other units' work.

## Outcome

| Seed | Source | Drafting unit | Next step | Recommended verdict |
|---|---|---|---|---|
| BLR-TABLE1 | settled family (the k = 3 rows of Brown, Landman and Robertson's Table 1) | one conjecture | research: Reject at C5 (ambition 1) | **Rejected**, C5 |
| A304884 | answer data (a stand-in, see below) | none: "no pattern worth stating" | none | none needed |
| OMEGA-94 | askable now (the 9/4 bound on the matrix multiplication exponent) | none: "no pattern worth stating" | none | none needed |

The verdict is the judge's, and the judge unit is for maintainers only. `Q-CJJ-BLR-TABLE1-1-1` is open in the pilot
copy with no record. Nothing is in `ledger/conjectures.md` until a maintainer decides it.

### BLR-TABLE1: the one conjecture

**Statement, in short.** For s = 6, 7 and 8, w*(3;s) < w1(3,s). Here w* is Brown, Landman and Robertson's function for
colourings in which no 3-term progression has colours that are constant or in progression. So every 6-colouring of
[1,112], every 7-colouring of [1,192] and every 8-colouring of [1,237] has such a triple. That would break the fourth link of the chain
G ≤ w ≤ M ≤ w1 ≤ w* ≤ w(3;s), which BLR conjectured in arXiv:0706.4420 and which holds at every s ≤ 5.

**Why the drafter believed it.** The lower bound w*(3;s) ≥ W(3; r3(s)) stays at 76 for s = 5 to 8, because r3(s) = 4 there.
Meanwhile w1 climbs from 73 to 238. A calibrated local search stalls at about 79 to 83 for s = 6, 95 to 100 for s = 7 and
110 to 130 for s = 8.

**Research (C0, C1, C2, C5).**
- **C0 and C1 pass.** The claim reduces to three finite statements, and one explicit colouring kills it.
- **C2: Not found, after 18 queries.** The nearest source is BLR's own preprint, which conjectures the opposite. The
  journal version (JCTA 2008) drops w* and the chain. No values of w*(3;r) for r ≥ 6 were found anywhere.
  - Gaps: the Landman–Robertson book could not be read, and OEIS refused direct term searches, so OEIS was searched only
    through the web index.
- **C5: ambition 1.** Either answer only reorders a small-values table and settles one link of a little-known preprint
  conjecture. **Reject.**
- **Weakness noted:** the evidence for s = 7 and 8 is much thinner than for s = 6.

No adversaries ran, because research did not recommend Proceed.

**Side finds, not claims.** These are unverified and not entered anywhere:
- The drafter proved a short lemma, w*(3;r) ≤ M(3,2r−1). The researcher did not find it in print, but thinks it follows
  almost at once from BLR's Proposition 3.3.
- With the project's witnesses, the lemma gives M(3,9) ≥ 76 and M(3,11) ≥ 83.
- Anyone who wants these as results should take them through the usual claim path.

### A304884 and OMEGA-94: nothing stated

Both drafters examined five or six candidates each and handed back none. Their reasons are in their records.

**A304884.** Every candidate pattern either rested on a handful of points with no reason behind it, could not be tested,
or was already false in the published data.

**OMEGA-94.** The natural strengthening was the rectangular exponents. It turned out to be stated and claimed proved by
V. Vassilevska Williams (2026), conditional on OpenAI's claimed matching lower bound, so C2 would have rejected it as a
known theorem.

The OMEGA-94 drafter also reported that an OpenAI preprint of 24 November 2026 claims ω = 9/4 exactly over every
field, and that press reports list it as unverified. This pilot did not check that claim.

## What it cost

Counted by the harness, per unit:

| Unit | Tokens |
|---|---|
| Q-CJ-BLR-TABLE1-1 (drafting) | 245,043 |
| Q-CJ-A304884-1 (drafting) | 197,328 |
| Q-CJ-OMEGA-94-1 (drafting) | 211,177 |
| Q-CJR-BLR-TABLE1-1-1 (research) | 233,406 |
| **Total** | **886,954** |

A conjecture that reached Standing would add two adversary units and a judge. At about 200,000 to 250,000 tokens each,
that is roughly 1.3 to 1.5 million tokens per Standing conjecture, plus the legibility reviews.

## Lessons

1. **The default Reject held.** Three seeds gave one draft, and research rejected it.
   - The drafters dropped about ten candidates themselves before any test ran, one of them because it was already
     claimed as a theorem.
   - Nothing in the pilot would have reached the site.
2. **Settled-family seeds produce small-value conjectures, and C5 rejects them.** This fits the maintainer's worry that
   small-value table work takes effort from important problems.
   - The fix may belong upstream: add a settled-family seed only when the family is tied to a known open problem, or
     drop that seed source.
3. **Research could check ambition first.** C5 needs no literature search, and here it alone decided the verdict.
   - Scoring ambition before the C2 search would have saved most of the research unit's cost.
   - This is a suggested change to `ask/units/ask-conjecture-research.md`, not made here.
4. **There is no real answer data yet.** No admitted ledger question has answer records, so A304884, a research
   workstream result, stood in for seed source 2. That source has still not been tried as designed.
5. **Not exercised by agents:** the adversary and judge units, and the Route path. The checker's tests for them
   (`verify/selftest.py`) pass, but no agent has worked one yet.
6. **Self-estimated token counts were far off.** One drafter estimated 1.8 million against 245,043 counted. Every
   figure above is the counted one.
7. **Duplicate section in `verify/UNITS.md`.** The researcher found that the "Legibility" section appears twice. The
   second copy is an older, shorter version, left over from an earlier merge on main and unrelated to this stage.
   It is not fixed here.

## Files

- `seeds.json`: the three seeds. They are not in `ask/conjecture-seeds.json`.
- `run.py`: copies the repository to a temporary directory, adds the seeds and a pilot judge, places each record and
  runs `verify/check.py`. `run.py unit ID` prints a unit as the pipeline would open it.
- `records/<unit>/<handle>.json`: the four records. All four are ACCEPTED by the checker.
- `work/<unit>/`: the drafters' code and logs. Compiled binaries were removed; the C sources are kept.
