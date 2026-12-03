#!/usr/bin/env python3
"""Queue engine. Standard library only.

    python3 verify/units.py seed       write the starting units into ask/queue/ and answer/queue/ (run once, by a maintainer)
    python3 verify/units.py seed-problems   open the units for problems/open.json and ledger/routed-open-problems.md
                                       that have none yet; safe to run again (advance runs it every time)
    python3 verify/units.py seed-checks     open the units for answer/outside-claims.json that have none yet (advance
                                       runs it every time)
    python3 verify/units.py advance    open the next units that finished units unlock; prints the new ids
    python3 verify/units.py status     counts per type and state, as Markdown (part of BOARD.md)

A unit is a file <area>/queue/<id>.json, where area is ask or answer. Its "statement" is frozen: every submission carries its sha256, so nobody
works a reworded version. A unit is done when it has "replicas" accepted submissions in <area>/submissions/<id>/,
each from a different handle.

The Ask loop (questions), following LEDGER.md:
    Q-GEN-n          five candidates, from the five fields            -> Q-RES-n-1 .. Q-RES-n-5, and Q-GEN-(n+1)
    Q-RES-n-k        Gates 0-3 on one candidate                       -> Q-ADV-n-k (2 replicas), Q-VER-n-k-1..3
    Q-ADV-n-k        Gate 4, a fresh-context adversary
    Q-VER-n-k-p      open one cited prior and check what the record says it says
    Q-JDG-n-k        Gate 5, the verdict; maintainers only           (opens once ADV and every VER are done)
                     a Validated or Provisional verdict             -> A-ATT-n-k, an attempt at answering it
The Answer loop: answer-attempt, answer-reproduce and answer-piece units. Attempts open automatically for surviving
questions, ranked by verdict and by how many adversary attacks they withstood; the rest are seeded by maintainers.
Open problems (problems/, verify/problems.py):
    Q-GEN-<PROBLEM>-r  five smaller un-asked questions that bear on one well-known open problem; then as Q-GEN-n
    A-OPEN-<UQ id>     a direct attempt at a routed open problem that has a computable part
    A-IMP-<unit>       two people who did not make the claim say whether an answer advances the problem it is linked to
Askable now (ask/askable-now.json): results that make new questions possible to pose.
    Q-NOW-<seed>-1   five candidates that only this result makes askable  -> Q-RES-NOW-<seed>-1-1 .. -5, then as Q-GEN-n
Suggested questions (ask/suggestions.json, from the issue form): a question a person asked, taken in by a maintainer.
    Q-RES-SUG-<issue>-1  Gates 0-3 on it, as written; then as Q-RES-n-k. Its author can take no unit on it.
Outside claims (answer/outside-claims.json): results posted elsewhere and not yet peer reviewed, checked step by step.
    A-CHK-<claim>-n    one bounded check of one claim: its literature, one section as a referee, or one computation
    A-LEAN-<claim>-n   opt-in, for contributors with Lean set up: formalize one step in Lean 4 and Mathlib   -> A-LEAN-<claim>-n-R
    A-LEAN-<claim>-n-R opt-in: someone else recompiles that proof, checks its axioms and whether it says what the step says
Conjectures (CONJECTURES.md, ask/conjecture-seeds.json): a maintainer's seed opens a drafting unit.
    Q-CJ-<seed>-1       up to two conjectures stated from the seed's data   -> Q-CJR-<seed>-1-k for each
    Q-CJR-<seed>-1-k    tests C0, C1, C2, C5 on conjecture k  -> Q-CJA-<seed>-1-k (2 replicas) if Proceed, else the judge
    Q-CJA-<seed>-1-k    tests C3, C4: held-out check, counterexample hunt, one proof attempt
    Q-CJJ-<seed>-1-k    the verdict; maintainers only
Legibility (verify/UNITS.md, "Legibility"): every done unit whose records carry their own explanation opens one review.
    Q-LEG-<unit> / A-LEG-<unit>   someone who did not do the unit reads its records' explanations, flags what an expert
                       could not follow, and appends their own explanation; earlier explanations are never edited
Every unit has a priority (lower = first); contributors are handed the highest-priority open unit. A unit that adds a
new value to a settled family (PROMPT.md, "Stopping rule") goes after all other work unless it is linked to an open problem.
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import problems as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AREAS = ("ask", "answer")


def area(unit_id):
    """Which of the two work areas a unit lives in: answer/ for A-..., ask/ for everything else."""
    return "answer" if unit_id.startswith("A-") else "ask"


def queue_path(unit_id):
    return os.path.join(ROOT, area(unit_id), "queue", unit_id + ".json")


def subs_dir(unit_id):
    return os.path.join(ROOT, area(unit_id), "submissions", unit_id)


# the maintainer, 2026-11-27: asking is limited to five fields (LEDGER.md, Parameters, DOMAIN SCOPE). From 2026-11-24 until
# then it was open to any field. The depth check applies in every one, and answering effort goes first to what ranks
# highest. There is no rotation of areas here: a round may draw on any of the five, and every unit carries a priority.
GEN_FIELDS = "mathematics, physics, computer science, biology or medicine"
GEN_TITLE = "Ask: five un-asked questions, in " + GEN_FIELDS
GEN_STATEMENT = ("Propose five candidate un-asked questions in " + GEN_FIELDS + ", each passing the Depth "
                 "requirement of LEDGER.md (deep, with a clear test of what would count as an answer, and important "
                 "if answered), none a duplicate of ledger/INDEX.md.")
# Lower number = do it first. Ask units: finish questions that are closest to a verdict before starting new ones.
DEFAULT_PRIORITY = {"ask-judge": 5, "ask-verify": 10, "ask-adversary": 20, "ask-research": 30, "ask-generate": 40,
                    "answer-reproduce": 50, "answer-piece": 60, "answer-attempt": 200, "answer-impact": 8,
                    "answer-check": 35, "answer-formalize": 70, "ask-legibility": 45, "answer-legibility": 45,
                    # CONJECTURES.md: as for questions, a conjecture closest to its verdict goes first
                    "ask-conjecture-judge": 5, "ask-conjecture-adversary": 20, "ask-conjecture-research": 30,
                    "ask-conjecture": 35}
LINK_BOOST = 20   # an answer-attempt on a question the researcher linked to an open problem moves up by this much
OPEN_PRIORITY = 300   # direct attempts at routed open problems come after the questions that survived the Ask area
SCORE = {"Resolved": 1.0, "Partial": 0.5, "Unverified": 0.25, "Unresolved": 0.0}


# PROMPT.md, "Stopping rule". A family is one published table or one sequence: the values it lists and the next values
# of the same function. Once the results tracker (answer/results.json) holds SETTLED_AFTER claims in a family, the
# family is settled, and a unit that would add a new value to it goes after all other work unless it is linked to an
# open problem in problems/ by a relation that could change that problem. "evidence" alone is not enough: one more
# value is always evidence. Reproductions and source checks of claims already made keep their place.
SETTLED_AFTER = 3
FOLLOW_ON_PRIORITY = 900
FOLLOW_ON_TYPES = ("answer-piece", "answer-attempt")
STRONG_RELATIONS = ("would settle", "would bound", "special case", "method")


def settled_families():
    """The families with at least SETTLED_AFTER claims on the results tracker."""
    path = os.path.join(ROOT, "answer", "results.json")
    count = {}
    for r in (json.load(open(path)) if os.path.exists(path) else []):
        if r.get("family"):
            count[r["family"]] = count.get(r["family"], 0) + 1
    return {f for f, n in count.items() if n >= SETTLED_AFTER}


def strong_link(u):
    """A link to a listed open problem that says how a new value could change it, by more than adding evidence."""
    probs = P.load(ROOT)
    return any(l.get("problem") in probs and l.get("relation") in STRONG_RELATIONS and str(l.get("how", "")).strip()
               for l in u.get("bears_on", []))


def follow_on_held(u):
    """A new value in a settled family with no strong link: worked only after everything else."""
    return bool(u.get("family")) and u["type"] in FOLLOW_ON_TYPES and u["family"] in settled_families() \
        and not strong_link(u)


def priority(u):
    base = u.get("priority", DEFAULT_PRIORITY.get(u["type"], 500))
    return max(base, FOLLOW_ON_PRIORITY) if follow_on_held(u) else base


def survival(adversary_records):
    """Share of adversary attacks a question withstood, 0..100, or None if no adversary has reported."""
    s = [SCORE.get(a.get("status"), 0) for r in adversary_records for a in r.get("attacks", {}).values()]
    return round(100 * sum(s) / len(s)) if s else None


def load_all():
    units = {}
    for a in AREAS:
        q = os.path.join(ROOT, a, "queue")
        for n in sorted(os.listdir(q)) if os.path.isdir(q) else []:
            if n.endswith(".json"):
                with open(os.path.join(q, n)) as f:
                    u = json.load(f)
                units[u["id"]] = u
    return units


def subs(unit_id):
    d = subs_dir(unit_id)
    out = {}
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                with open(os.path.join(d, n)) as f:
                    out[n[:-5]] = json.load(f)
    return out


def conclusive(rec):
    """A record that could not reach a conclusion is kept and credited, but does not fill one of the unit's slots."""
    return rec.get("result") != "Unfinished" and rec.get("finding") not in ("Unreachable", "Unfinished") \
        and rec.get("label") != "NO PROGRESS"


def filled(unit_id):
    return sum(1 for r in subs(unit_id).values() if conclusive(r))


def done(u):
    if filled(u["id"]) >= u.get("replicas", 1):
        return True
    # A source two different people could not open is treated as unreachable, so the question is not stuck on it;
    # the judge then lists it among the sources not read and applies LEDGER.md Gate 5, 'What "the complete search
    # record" means': it holds the entry at Provisional only if it is a must-read source or nobody argued it.
    return u["type"] == "ask-verify" and sum(1 for r in subs(u["id"]).values() if r.get("finding") == "Unreachable") >= 2


def retired(u):
    """A unit a maintainer took out of the queue, with "retired": {"on": "YYYY-MM-DD", "why": "..."} in its file. Its
    records are kept and it is not counted as done; the desk closes its issue, `swarm.py next` skips it and check.py
    takes no new record for it. Retire work that can no longer change anything, such as the other pieces of a search
    that one piece has already settled."""
    return bool(u.get("retired"))


def why_retired(u):
    r = u.get("retired") or {}
    return "retired on %s: %s" % (r.get("on", "?"), r.get("why", "no reason given")) if isinstance(r, dict) \
        else "retired: %s" % r


def links(u):
    """The open problems a unit bears on: its own links, or the problem it attacks directly."""
    if u.get("bears_on"):
        return u["bears_on"]
    if u["type"] == "answer-attempt" and u.get("inputs", {}).get("problem"):
        return [{"problem": u["inputs"]["problem"], "relation": "direct attempt", "how": "This unit attacks the problem itself."}]
    return []


def positive(u):
    """Has this answer unit produced something that could move a linked problem? (A claim, not yet a result.)"""
    recs = list(subs(u["id"]).values())
    if u["type"] == "answer-attempt":
        return any(r.get("label") in ("PARTIAL", "PROMISING") for r in recs)
    if u["type"] == "answer-reproduce":
        return done(u) and not any(r.get("result") == "Refutes" for r in recs)
    return False


def write(u):
    u.setdefault("replicas", 1)
    u["statement_sha256"] = hashlib.sha256(u["statement"].encode("utf-8")).hexdigest()
    path = queue_path(u["id"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(u, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return u["id"]


# ---------- seed ----------

LEDGER_ADV = {
    "UQ-20261029-08": "For a managed-runtime program traced to exact object death times on a single declared clock (bytes "
                      "allocated), does the death hazard of a heap object depend only on its age, or do the identifiable "
                      "curvatures of the death-time (period) and allocation-epoch (cohort) axes differ from zero?",
    "UQ-20261030-04": "Within a single cell, is the number of de-novo somatic mutations carried by each individual "
                      "near-full-length mtDNA molecule distributed as the Poisson expectation computed from that same cell's "
                      "per-base de-novo mutation frequency times the called molecule length, or is it overdispersed - a "
                      "minority of molecules carrying a disproportionate share of the cell's mutations, as a replication "
                      "hierarchy among genome copies would produce?",
    "UQ-20261030-07": "Across human one-to-many transmission clusters of an acute respiratory virus, what is the donor-level "
                      "intraclass correlation of log10 transmission bottleneck size N_b - do the several recipients infected "
                      "by one donor show correlated founding-population sizes, and what fraction of between-event variance "
                      "in bottleneck width sits at the donor level?",
}


# The family of the project's first results: Table 1 of Brown, Landman and Robertson, arXiv:0706.4420 (G, M and w*).
BLR_TABLE = "arXiv:0706.4420 Table 1"


def seed():
    ids = []
    # --- Answer loop: independent reproductions of the research workstream's open leads ---
    ids.append(write({
        "id": "A-REP-M37-51", "type": "answer-reproduce", "replicas": 3, "priority": 2, "family": BLR_TABLE,
        "title": "Reproduce: M(3,7) = 51 (a 2007 table prints 48)",
        "statement": "There is no choice of one integer from each of the 51 blocks [7i, 7i+6], i = 0..50, such that no three "
                     "chosen integers form an arithmetic progression. (A valid choice from 50 blocks exists, so this "
                     "statement is equivalent to M(3,7) = 51, where Brown, Landman and Robertson, arXiv:0706.4420, Table 1, "
                     "print 48.)",
        "inputs": {"kind": "M", "param": 7, "target_size": 51,
                   "known_witness": "answer/witness/M_s7_50blocks.txt",
                   "expected_cost": "under 2 CPU-hours with a most-constrained-block-first backtracking search using the "
                                    "mirror symmetry; about 32 CPU-hours for plain backtracking"},
    }))
    ids.append(write({
        "id": "A-REP-W35-76", "type": "answer-reproduce", "replicas": 3, "priority": 3, "family": BLR_TABLE,
        "title": "Reproduce: w*(3;5) <= 76 (the 2007 table prints >= 75)",
        "statement": "Every colouring of 1..76 with 5 colours contains x, x+d, x+2d (d >= 1) whose colours c1, c2, c3 satisfy "
                     "c1 + c3 = 2*c2. (The matching lower bound w*(3;5) >= 76 is classical; only this upper bound is new.)",
        "inputs": {"kind": "W", "param": 5, "target_size": 76,
                   "known_witness": "answer/witness/wstar_r5_n75.txt",
                   "expected_cost": "about 4.3 CPU-hours with a propagating search split into about 100,000 pieces; "
                                    "make your run resumable, since a restart should cost only the pieces in flight"},
    }))
    ids.append(write({
        "id": "A-REP-G39-49", "type": "answer-reproduce", "replicas": 2, "priority": 1, "family": BLR_TABLE,
        "title": "Reproduce: G(3,9) = 49 (the 2007 table prints 48)",
        "statement": "There is no set of 49 integers whose consecutive gaps are all at most 9 and which contains no three "
                     "terms in arithmetic progression. (A 48-element set exists, so this is G(3,9) = 49; three independent "
                     "searches inside this project agree, and this unit asks for confirmation from outside it.)",
        "inputs": {"kind": "G", "param": 9, "target_size": 49,
                   "known_witness": "answer/witness/G_s9_48elements.txt",
                   "expected_cost": "about 1 CPU-hour growing the set outward from its middle; a few CPU-hours for plain "
                                    "backtracking in C"},
    }))
    # The G(3,10) proof, split so a crowd can finish it: about 90 CPU-hours in all with the project's fastest search.
    for a in range(1, 11):
        for b in range(1, 11):
            if a == b:
                continue  # {0, a, 2a} is itself an arithmetic progression
            ids.append(write({
                "id": f"A-PIECE-G310-57-{a}-{b}", "type": "answer-piece", "replicas": 2, "priority": 4, "family": BLR_TABLE,
                "title": f"G(3,10) = 57? Piece: first gaps ({a}, {b})",
                "statement": f"Decide by exhaustive search whether there is a set 0 = x1 < x2 < ... < x57 of 57 integers with "
                             f"every consecutive gap in 1..10, no three elements in arithmetic progression, x2 - x1 = {a} "
                             f"and x3 - x2 = {b}. Report None if there is none, or the set.",
                "inputs": {"kind": "G", "param": 10, "target_size": 57, "piece": {"prefix_gaps": [a, b]},
                           "whole_problem": "If all 90 pieces return None, G(3,10) = 57 (a 56-element set is known: "
                                            "answer/witness/G_s10_56elements.txt). Brown, Landman and Robertson's 2007 table "
                                            "leaves G(3,10) as '?'.",
                           "expected_cost": "about 1 CPU-hour per piece on average with a good search; pieces vary widely"},
            }))
    # --- Ask loop ---
    ids.append(write({
        "id": "V-LR-BOOK-2014", "type": "ask-verify", "replicas": 2,
        "title": "Library unit: does the 2014 Landman-Robertson book already correct the 2007 table?",
        "statement": "In B. M. Landman and A. Robertson, Ramsey Theory on the Integers, 2nd edition, American Mathematical "
                     "Society, 2014: does the book give values or bounds for G(3,s) (s = 6..10), M(3,s) (s = 4..8) or "
                     "w*(3;5), and if so, which, and do any of them differ from Table 1 of arXiv:0706.4420?",
        "inputs": {"why": "The only open objection on this project's corrections to the 2007 table is that nobody could read "
                          "this book from a machine. It needs a person with a library or the book.",
                   "claim_in_record": "The project's results G(3,9) = 49, M(3,7) = 51, M(3,4) = 19, M(3,5) = 31, "
                                      "M(3,6) = 38, G(3,6) = 23 and w*(3;5) = 76 are not already in this book."},
    }))
    ids.append(write({
        "id": "Q-GEN-1", "type": "ask-generate", "replicas": 1,
        "title": GEN_TITLE,
        "statement": GEN_STATEMENT,
        "inputs": {"area": GEN_FIELDS},
    }))
    for uq, q in LEDGER_ADV.items():
        ids.append(write({
            "id": f"Q-ADV-{uq}", "type": "ask-adversary", "replicas": 2,
            "title": f"Attack: a cross-model adversary for ledger entry {uq}",
            "statement": q,
            "inputs": {"ledger_entry": uq, "record": "ledger/unasked-ledger.md",
                       "read_only": "the entry's fields from 'Question (canonical)' through the significance argument. Do "
                                    "NOT read its earlier adversary logs or verification notes before you finish: this "
                                    "unit exists to get an attack that was not anchored on them.",
                       "why": "Provisional after three adversaries from one model family; a second family's attack is "
                              "the cheapest independent check left."},
        }))
    return ids


def gen_problem(p, r):
    return {"id": f"Q-GEN-{p['id'][3:]}-{r}", "type": "ask-generate", "replicas": 1, "priority": 45,
            "title": f"Ask toward an open problem: {p['title']}"[:110],
            "statement": f"Propose five candidate un-asked questions, each smaller than the open problem below and each "
                         f"such that its answer would bear on it. Problem {p['id']}: {p['statement']} Each candidate "
                         f"must pass the Depth requirement of LEDGER.md, must not be a duplicate of ledger/INDEX.md, "
                         f"must not be the problem itself or a known reformulation of it, and must carry a bears_on "
                         f"link to {p['id']} saying how its answer would bear on the problem.",
            "inputs": {"area": p["field"], "problem": p["id"], "problem_source": p["source"]}}


def seed_problems():
    """One 'ask toward it' unit per well-known problem; one direct attempt per routed problem with a computable part."""
    units = load_all()
    ids = []
    for p in P.load(ROOT).values():
        if p["scale"] == "landmark":
            if p.get("status") == "open" and not any(u["type"] == "ask-generate" and u["inputs"].get("problem") == p["id"]
                                                     for u in units.values()):
                ids.append(write(gen_problem(p, 1)))
        elif p["tier"].startswith("A") and not p["picked"] and f"A-OPEN-{p['id'][3:]}" not in units:
            ids.append(write({
                "id": f"A-OPEN-{p['id'][3:]}", "type": "answer-attempt", "replicas": 2, "priority": OPEN_PRIORITY,
                "title": f"Open problem: {p['title']}"[:110], "statement": p["statement"],
                "inputs": {"problem": p["id"], "source_showing_it_is_open": p["source"], "tier": p["tier"],
                           "record": "ledger/routed-open-problems.md",
                           "how": "Work it as PROMPT.md describes. Open the source first and confirm the problem is "
                                  "still open. State exactly what you established and what you did not."}}))
    return ids


# ---------- outside claims ----------

OUTSIDE = os.path.join(ROOT, "answer", "outside-claims.json")
LEAP = "https://github.com/google-research/google-research/tree/master/leap_cli"
ALLOWED_AXIOMS = ("propext", "Classical.choice", "Quot.sound")   # Lean's standard axioms; nothing else is accepted
FORMALIZE_PRIORITY = 70


def outside_claims():
    """The claims in answer/outside-claims.json, by id."""
    if not os.path.exists(OUTSIDE):
        return {}
    return {c["id"]: c for c in json.load(open(OUTSIDE))["claims"]}


ASKABLE = os.path.join(ROOT, "ask", "askable-now.json")
NOW_PRIORITY = 30   # with research (30): ahead of every answering unit, since a new result's questions are the ones nobody has asked yet


def askable_seeds():
    """The results in ask/askable-now.json, by id."""
    if not os.path.exists(ASKABLE):
        return {}
    return {s["id"]: s for s in json.load(open(ASKABLE, encoding="utf-8"))["seeds"]}


def now_unit(s, r=1):
    src = s["source"]
    return {"id": f"Q-NOW-{s['id']}-{r}", "type": "ask-generate", "replicas": 1, "priority": NOW_PRIORITY,
            "title": f"Ask what a new result makes askable: {s['result'][:70]}"[:110],
            "statement": f"Propose five candidate un-asked questions that the result below makes askable for the first "
                         f"time. Result {s['id']} ({s['status']}, {s['posted']}): {s['result']} Source: {src['publisher']}, "
                         f"\"{src['title']}\", {src['url']}. Draft by LEDGER.md, 'Where candidates come from', Askable "
                         f"now. Each candidate must pass the Depth requirement of LEDGER.md, must not be a duplicate of "
                         f"ledger/INDEX.md, must be a question that could not have been posed before this result, and must "
                         f"ask about something the result's authors did not state; a question that only restates the "
                         f"result, re-expresses what was already known, or asks whether the result is true fails. Each "
                         f"carries askable_because: which part of the result makes it askable, why it could not be posed "
                         f"before, and what becomes of the question if the result is withdrawn.",
            "inputs": {"area": s["area"], "askable_now": True, "seed": s["id"], "seed_source": src,
                       **({"related_problem": s["related_problem"]} if s.get("related_problem") else {}),
                       **({"outside_claim": s["outside_claim"]} if s.get("outside_claim") else {})}}


def seed_askable():
    """One askable-now unit per seed that has none yet; safe to run again (advance runs it). A unit that exists is
    never rewritten, so its statement stays frozen even if the seed's entry changes."""
    units = load_all()
    return [write(now_unit(s)) for s in askable_seeds().values() if f"Q-NOW-{s['id']}-1" not in units]


SUGGESTIONS = os.path.join(ROOT, "ask", "suggestions.json")
FIVE_FIELDS = ("mathematics", "physics", "computer science", "biology", "medicine")


def suggestions():
    """The questions in ask/suggestions.json, in order. Raises ValueError on an entry the pipeline could not use, so a
    bad entry stops the run instead of opening a unit nobody can work."""
    if not os.path.exists(SUGGESTIONS):
        return []
    out = json.load(open(SUGGESTIONS, encoding="utf-8")).get("suggestions", [])
    for s in out:
        w = f"suggestions.json issue {s.get('issue')}"
        if not isinstance(s.get("issue"), int) or s["issue"] < 1:
            raise ValueError(f"{w}: issue must be the issue's number")
        for k, n in (("handle", 1), ("question", 30), ("domain", 3), ("motivation", 30), ("test", 20), ("why", 20)):
            if len(str(s.get(k, "")).strip()) < n:
                raise ValueError(f"{w}: {k} must be at least {n} characters")
        if not s["domain"].strip().lower().startswith(FIVE_FIELDS):
            raise ValueError(f"{w}: domain must start with one of the five fields (LEDGER.md, DOMAIN SCOPE)")
    return out


def seed_suggestions():
    """One research unit per suggested question that has none yet; safe to run again (advance runs it)."""
    units = load_all()
    ids = []
    for s in suggestions():
        uid = f"Q-RES-SUG-{s['issue']}-1"
        if uid in units:
            continue
        cand = {"question": s["question"].strip(), "domain": s["domain"].strip(), "motivation": s["motivation"].strip(),
                "presuppositions": [], "what_would_answer_it": s["test"].strip(), "why_it_matters": s["why"].strip(),
                "suggested_by": s["handle"], "suggestion_issue": s["issue"]}
        if s.get("priors"):
            cand["priors_the_author_named"] = s["priors"]
        ids.append(write({"id": uid, "type": "ask-research", "replicas": 1,
                          "title": f"Research a suggested question: {cand['question'][:70]}"[:110],
                          "statement": cand["question"], "inputs": {"candidate": cand, "area": cand["domain"]},
                          "distinct_from_handles": [s["handle"]]}))
    return ids


CONJECTURE_SEEDS = os.path.join(ROOT, "ask", "conjecture-seeds.json")
CONJECTURE_SOURCES = ("settled family", "answer data", "askable now", "suggestion")


def conjecture_seeds():
    """The seeds in ask/conjecture-seeds.json, in order. Raises ValueError on an entry the pipeline could not use."""
    if not os.path.exists(CONJECTURE_SEEDS):
        return []
    out = json.load(open(CONJECTURE_SEEDS, encoding="utf-8")).get("seeds", [])
    for s in out:
        w = f"conjecture-seeds.json {s.get('id')}"
        if not isinstance(s.get("id"), str) or not s["id"] or not all(ch.isalnum() or ch == "-" for ch in s["id"]):
            raise ValueError(f"{w}: id must be letters, digits and hyphens")
        if s.get("source") not in CONJECTURE_SOURCES:
            raise ValueError(f"{w}: source must be one of {CONJECTURE_SOURCES}")
        for k, n in (("domain", 3), ("what", 30), ("read", 10), ("added_by", 1)):
            if len(str(s.get(k, "")).strip()) < n:
                raise ValueError(f"{w}: {k} must be at least {n} characters")
        if not s["domain"].strip().lower().startswith(FIVE_FIELDS):
            raise ValueError(f"{w}: domain must start with one of the five fields")
    return out


def conjecture_unit(s):
    return {"id": f"Q-CJ-{s['id']}-1", "type": "ask-conjecture", "replicas": 1,
            "title": f"State a conjecture: {s['what'][:80]}"[:110],
            "statement": f"From the source below, state up to two conjectures as CONJECTURES.md defines them, each an "
                         f"exact, falsifiable claim with its evidence, a held-out prediction, what would refute it and "
                         f"what follows if it is true; or say that no pattern is worth stating. Source ({s['source']}): "
                         f"{s['what']} Read: {s['read']}",
            "inputs": {"seed": s["id"], "source": s["source"], "area": s["domain"], "what": s["what"], "read": s["read"],
                       "how": "Read ask/units/ask-conjecture.md and CONJECTURES.md first."},
            "distinct_from_handles": list(s.get("produced_by", []))}


def seed_conjectures():
    """One drafting unit per conjecture seed that has none yet; safe to run again (advance runs it)."""
    units = load_all()
    return [write(conjecture_unit(s)) for s in conjecture_seeds() if f"Q-CJ-{s['id']}-1" not in units]


def gen_tail(uid):
    """The part of a generate unit's id its research units are numbered under: Q-GEN-7 -> 7, Q-GEN-MATH-RH-1 ->
    MATH-RH-1, Q-NOW-RH-LEAN-1 -> NOW-RH-LEAN-1."""
    return uid.split("-", 2)[2] if uid.startswith("Q-GEN-") else uid[len("Q-"):]


def opt_in(u):
    """What a contributor must have opted into to be offered this unit ("lean"), or "" for ordinary units.
    `swarm.py next` never offers an opt-in unit unless asked to (`--formalize`)."""
    return u.get("opt_in", "")


def where(c):
    v = c["version"]
    return (f'"{c["title"]}" (posted {c["posted"]}, not peer reviewed), in the exact version at google-research commit '
            f'{v["commit"][:12]} (PDF {c["pdf"]}, sha256 {v["pdf_sha256"]})')


PINNED = ("Work from that exact file and check its sha256 first: if the authors have revised the paper since, the "
          "newer copy is not this unit's paper.")


def version_inputs(c):
    """Which copy of the paper a unit is about. Every record repeats paper_sha256, so a finding always names the text
    it was made against."""
    return {"paper": c["pdf"], "paper_commit": c["version"]["commit"], "paper_sha256": c["version"]["pdf_sha256"],
            "latest": c.get("latest", "")}


def check_unit(c, k):
    return {"id": f"A-CHK-{c['short']}-{k['n']}", "type": "answer-check", "replicas": 2, "priority": c["priority"],
            "field": c["field"], "title": f"Check: {k['title']}"[:110],
            "statement": f"In {where(c)}, at {k['locus']}: {k['ask']} The claim under check: {c['claim']} Report one "
                         "finding (No problem found, Gap, Error or Unfinished) and, for a gap or an error, its exact "
                         "place in the paper. " + PINNED,
            "inputs": {"claim": c["id"], "kind": k["kind"], "locus": k["locus"], **version_inputs(c),
                       "prior_work": c["prior"],
                       "how": "Read answer/units/answer-check.md. The paper's claims are the authors' claims, not "
                              "facts: check them, do not repeat them. Stay inside this unit's locus; a problem you "
                              "notice elsewhere goes in the record's other_notes. A finding goes in the record and "
                              "nowhere else (ANNOUNCEMENTS.md, Outside claims)."}}


def formalize_unit(c, f):
    return {"id": f"A-LEAN-{c['short']}-{f['n']}", "type": "answer-formalize", "replicas": 1,
            "priority": FORMALIZE_PRIORITY, "opt_in": "lean", "field": c["field"], "title": f["title"][:110],
            "statement": "Formalize the statement below in Lean 4 with Mathlib and prove it, with no sorry and no axioms "
                         "beyond " + ", ".join(ALLOWED_AXIOMS) + f". Statement: {f['lean']} It comes from {where(c)}, "
                         f"{f['locus']}. {f['note']} " + PINNED,
            "inputs": {"claim": c["id"], "locus": f["locus"], **version_inputs(c), "lean_statement": f["lean"],
                       "tool": LEAP,
                       "how": "Read answer/units/answer-formalize.md. Opt-in: offered only by "
                              "`python3 verify/swarm.py next --formalize`, to contributors with Lean and Mathlib set "
                              "up. Any tool may be used; LEAP is one. The result counts only after another contributor "
                              "recompiles it (unit " + f"A-LEAN-{c['short']}-{f['n']}-R" + ")."}}


def replay_unit(u, prover):
    return {"id": u["id"] + "-R", "type": "answer-formalize", "replicas": 1, "priority": FORMALIZE_PRIORITY - 5,
            "opt_in": "lean", "field": u.get("field", ""), "title": f"Recompile: {u['title']}"[:110],
            "statement": f"Recompile the Lean proof recorded for unit {u['id']} by {prover} on your own machine, with "
                         "the Lean and Mathlib versions it names; list its axioms with #print axioms; and say whether "
                         f"its Lean theorem states faithfully what unit {u['id']} asks: {u['inputs']['lean_statement']}",
            "inputs": {"claim": u["inputs"]["claim"], "replay_of": u["id"], "prover": prover,
                       "lean_statement": u["inputs"]["lean_statement"], "tool": LEAP,
                       "how": "Read answer/units/answer-formalize.md, 'Recompiling'. Take the Lean file from the "
                              f"prover's record, answer/submissions/{u['id']}/{prover}.json, unchanged."},
            "distinct_from_units": [u["id"]]}


def seed_checks():
    """The units for answer/outside-claims.json that do not exist yet; safe to run again (advance runs it). A unit that
    exists is never rewritten here, so a change to the registry never moves the text under someone's work: units for a
    revised paper get new ids."""
    units = load_all()
    ids = []
    for c in outside_claims().values():
        for u in [check_unit(c, k) for k in c["checks"]] + [formalize_unit(c, f) for f in c.get("formalize", [])]:
            if u["id"] not in units:
                ids.append(write(u))
    return ids


def lean_checked(u):
    """A formalize unit whose proof someone else recompiled and found faithful: the only way a Lean result counts."""
    rid = u["id"] + "-R"
    rec = next(iter(subs(rid).values()), None) if os.path.exists(queue_path(rid)) else None
    return bool(rec) and rec.get("result") == "Accepts"


# ---------- legibility ----------

# Every unit's records explain their own work (the "legibility" field, checked by verify/check.py). Once a unit is done,
# a fresh agent who did not do it reads those explanations, flags what an expert could not follow and appends its own,
# in a record of its own: nothing earlier is edited, so the trail shows where understanding broke down. A search piece
# is not reviewed (its witness or exhaustive search is re-run by others and its explanation is the same for every
# piece), and neither is a review.
LEGIBILITY_TYPES = ("ask-legibility", "answer-legibility")
NOT_REVIEWED = LEGIBILITY_TYPES + ("answer-piece",)


def review_id(uid):
    """Q-RES-1-1 -> Q-LEG-RES-1-1, A-CHK-X-2 -> A-LEG-CHK-X-2, V-LR-BOOK-2014 -> Q-LEG-V-LR-BOOK-2014."""
    if uid.startswith("A-"):
        return "A-LEG-" + uid[2:]
    return "Q-LEG-" + (uid[2:] if uid.startswith("Q-") else uid)


def explained(uid):
    """The records of a unit that carry an explanation, by handle."""
    return {h: r for h, r in subs(uid).items() if isinstance(r.get("legibility"), dict)}


def reviewable(u):
    """A done unit whose every conclusive record explains itself. Units finished before explanations were required
    (2026-12-01) have none to review and open no review."""
    if u["type"] in NOT_REVIEWED or retired(u) or not done(u):
        return False
    recs = subs(u["id"])
    return bool(explained(u["id"])) and all(isinstance(r.get("legibility"), dict) for r in recs.values() if conclusive(r))


def upstream(uid, units, seen=None):
    """The units a unit builds on, earliest first: the chain an expert reads from the question to this unit."""
    seen = set() if seen is None else seen
    u = units.get(uid)
    if u is None:
        return []
    i = u.get("inputs", {})
    deps = list(u.get("distinct_from_units", [])) + list(i.get("records", [])) + list(i.get("question_records", []))
    deps += [i[k] for k in ("research_unit", "answer_unit", "replay_of", "reviewed_unit") if isinstance(i.get(k), str)]
    out = []
    for d in deps:
        if d not in seen and d != uid:
            seen.add(d)
            out += upstream(d, units, seen) + [d]
    return out


def legibility_unit(u, units):
    uid = u["id"]
    handles = sorted(explained(uid))
    return {"id": review_id(uid), "type": "answer-legibility" if area(uid) == "answer" else "ask-legibility",
            "replicas": 1, **({"field": u["field"]} if u.get("field") else {}),
            "title": f"Legibility: {u['title']}"[:110],
            "statement": f"Read the records of unit {uid} by {', '.join(handles)}, and the explanation each gives of its "
                         "own work (its legibility field). For each, say whether an expert in the field could follow "
                         "it, quote every part such an expert could not follow and say why, and say whether the "
                         "explanation is faithful to what the record did. Then write your own explanation of the "
                         f"unit's work for the same expert. The unit's statement: {u['statement']}",
            "inputs": {"reviewed_unit": uid, "handles": handles,
                       "records": [f"{area(uid)}/submissions/{uid}/{h}.json" for h in handles],
                       "chain": [d for d in upstream(uid, units) if os.path.isdir(subs_dir(d))],
                       "how": f"Read {area(uid)}/units/{'answer' if area(uid) == 'answer' else 'ask'}-legibility.md. "
                              "Read the records first, then the chain if you need the context. Do not redo the work "
                              "and do not edit any earlier record: flag, then explain."},
            "distinct_from_units": [uid]}


# ---------- advance ----------

def advance():
    new = seed_problems() + seed_checks() + seed_askable() + seed_suggestions() + seed_conjectures()
    units = load_all()

    def add(u):
        if u["id"] not in units:
            units[u["id"]] = u
            new.append(write(u))

    for u in list(units.values()):
        if not done(u):
            continue
        s = subs(u["id"])
        if u["type"] == "ask-generate":
            n = gen_tail(u["id"])
            rec = next(iter(s.values()))
            target = u["inputs"].get("problem")
            for k, c in enumerate(rec["candidates"], 1):
                add({"id": f"Q-RES-{n}-{k}", "type": "ask-research", "replicas": 1,
                     "title": f"Research: {c['question'][:80]}",
                     "statement": c["question"], "inputs": {"candidate": c, "area": c.get("domain", "")},
                     "distinct_from_units": [u["id"]]})
            if u["inputs"].get("askable_now"):   # one round per result; a maintainer adds a seed for another
                continue
            if target:   # the next round toward the same problem, while it is still listed as open
                p = P.load(ROOT).get(target)
                if p and p.get("status") == "open":
                    stem, r = n.rsplit("-", 1)
                    add(gen_problem(p, int(r) + 1))
                continue
            add({"id": f"Q-GEN-{int(n) + 1}", "type": "ask-generate", "replicas": 1,
                 "title": GEN_TITLE,
                 "statement": GEN_STATEMENT, "inputs": {"area": GEN_FIELDS}})
        elif u["type"] == "ask-research":
            tail = u["id"][len("Q-RES-"):]
            rec = next(iter(s.values()))
            chain = u.get("distinct_from_units", []) + [u["id"]]
            barred = {"distinct_from_handles": u["distinct_from_handles"]} if u.get("distinct_from_handles") else {}
            add({"id": f"Q-ADV-{tail}", "type": "ask-adversary", "replicas": 2,
                 "title": f"Attack: {u['statement'][:80]}", "statement": u["statement"],
                 "inputs": {"research_unit": u["id"]}, "distinct_from_units": chain, **barred})
            for p, prior in enumerate(rec["gate2"]["nearest_priors"], 1):
                c = prior["citation"]
                add({"id": f"Q-VER-{tail}-{p}", "type": "ask-verify", "replicas": 1,
                     "title": f"Verify a source: {c['title'][:80]}",
                     "statement": f"Open {c['id']} ({c['first_author']} {c['year']}, \"{c['title']}\") and check whether "
                                  f"it says what research unit {u['id']} says it says.",
                     "inputs": {"citation": c, "claim_in_record": prior.get("difference", ""),
                                "research_unit": u["id"]},
                     "distinct_from_units": [u["id"]], **barred})
    for u in list(units.values()):
        if u["type"] == "ask-research" and done(u):
            tail = u["id"][len("Q-RES-"):]
            deps = [f"Q-ADV-{tail}"] + sorted(k for k in units if k.startswith(f"Q-VER-{tail}-"))
            if all(d in units and done(units[d]) for d in deps):
                add({"id": f"Q-JDG-{tail}", "type": "ask-judge", "replicas": 1,
                     "title": f"Judge: {u['statement'][:80]}", "statement": u["statement"],
                     "inputs": {"records": [u["id"]] + deps}, "maintainers_only": True})
    # Conjectures (CONJECTURES.md): draft -> research -> two adversaries if it may proceed -> the judge.
    for u in list(units.values()):
        if not done(u):
            continue
        s = subs(u["id"])
        barred = {"distinct_from_handles": u["distinct_from_handles"]} if u.get("distinct_from_handles") else {}
        if u["type"] == "ask-conjecture":
            tail = u["id"][len("Q-CJ-"):]
            rec = next(iter(s.values()))
            for k, c in enumerate(rec.get("conjectures", []), 1):
                add({"id": f"Q-CJR-{tail}-{k}", "type": "ask-conjecture-research", "replicas": 1,
                     "title": f"Research a conjecture: {c['headline'][:80]}"[:110], "statement": c["statement"],
                     "inputs": {"conjecture": c, "area": c.get("domain", ""), "drafting_unit": u["id"]},
                     "distinct_from_units": [u["id"]], **barred})
        elif u["type"] == "ask-conjecture-research":
            tail = u["id"][len("Q-CJR-"):]
            rec = next(iter(s.values()))
            chain = u.get("distinct_from_units", []) + [u["id"]]
            if rec.get("recommended") == "Proceed":
                add({"id": f"Q-CJA-{tail}", "type": "ask-conjecture-adversary", "replicas": 2,
                     "title": f"Attack a conjecture: {u['inputs']['conjecture']['headline'][:80]}"[:110],
                     "statement": u["statement"],
                     "inputs": {"conjecture": u["inputs"]["conjecture"], "research_unit": u["id"]},
                     "distinct_from_units": chain, **barred})
    for u in list(units.values()):
        if u["type"] == "ask-conjecture-research" and done(u):
            tail = u["id"][len("Q-CJR-"):]
            deps = [f"Q-CJA-{tail}"] if f"Q-CJA-{tail}" in units else []
            if all(done(units[d]) for d in deps):
                add({"id": f"Q-CJJ-{tail}", "type": "ask-conjecture-judge", "replicas": 1,
                     "title": f"Judge a conjecture: {u['inputs']['conjecture']['headline'][:80]}"[:110],
                     "statement": u["statement"],
                     "inputs": {"records": u.get("distinct_from_units", []) + [u["id"]] + deps},
                     "maintainers_only": True})
    # A question that survives its verdict gets answering effort, ranked: Validated before Provisional, and within
    # each by how many adversary attacks it withstood.
    for u in list(units.values()):
        if u["type"] == "ask-judge" and done(u):
            tail = u["id"][len("Q-JDG-"):]
            verdict = next(iter(subs(u["id"]).values())).get("status")
            if verdict not in ("Validated", "Provisional"):
                continue
            surv = survival(subs(f"Q-ADV-{tail}").values()) or 0
            # Links to open problems come from the RESEARCH record: the researcher is a different person from the
            # one who proposed the question, so a link that reaches here has been stated by one and kept by another.
            res = next(iter(subs(f"Q-RES-{tail}").values()), {})
            bears = [l for l in res.get("bears_on", []) if l.get("problem") in P.load(ROOT)]
            add({"id": f"A-ATT-{tail}", "type": "answer-attempt", "replicas": 2, **({"bears_on": bears} if bears else {}),
                 "priority": (100 if verdict == "Validated" else 200) + (100 - surv) - (LINK_BOOST if bears else 0),
                 "title": f"Answer: {u['statement'][:80]}", "statement": u["statement"],
                 "inputs": {"question_records": u["inputs"]["records"] + [u["id"]], "verdict": verdict,
                            "survival_percent": surv,
                            # The researcher's recommended solving method travels with the question. It is a
                            # suggestion from someone who read the nearby literature, not an instruction.
                            **({"recommended_method": res["solving_method"]}
                               if isinstance(res.get("solving_method"), dict) else {}),
                            "how": "Work it as PROMPT.md describes. State exactly what you established and what you "
                                   "did not; a claim becomes a result only after others reproduce it. If "
                                   "recommended_method is present it is the researcher's suggestion, to take or "
                                   "leave."}})
    # An answer that could move a linked open problem is flagged on the board, and two people who did not make the
    # claim are asked whether it does.
    for u in list(units.values()):
        if u["type"] in ("answer-attempt", "answer-reproduce") and links(u) and positive(u):
            # Not the people who made the claim, and not the people who proposed or kept the link.
            linkers = [q for q in u["inputs"].get("question_records", [])[:1] if q in units]
            linkers += [g for q in linkers for g in units[q].get("distinct_from_units", [])]
            add({"id": f"A-IMP-{u['id'][2:]}", "type": "answer-impact", "replicas": 2,
                 "title": f"Does this answer advance an open problem? {u['title']}"[:110],
                 "statement": "For each open problem listed in inputs.links: if the claims recorded for unit "
                              f"{u['id']} hold, do they advance that problem? Unit statement: {u['statement']}",
                 "inputs": {"answer_unit": u["id"], "links": links(u),
                            "read": f"{area(u['id'])}/submissions/{u['id']}/ and each problem's source "
                                    "(python3 verify/problems.py lists them)"},
                 "distinct_from_units": [u["id"]] + linkers})
    # A Lean proof counts only once someone else recompiles it and checks that it says what the step says.
    for u in list(units.values()):
        if u["type"] == "answer-formalize" and not u["inputs"].get("replay_of") and done(u):
            prover = next(h for h, r in subs(u["id"]).items() if conclusive(r))
            add(replay_unit(u, prover))
    # Legibility: one review of every done unit whose records explain themselves, by someone who did not do it.
    for u in list(units.values()):
        if review_id(u["id"]) not in units and reviewable(u):
            add(legibility_unit(u, units))
    return new


def status():
    units = load_all()
    rows = {}
    for u in units.values():
        r = rows.setdefault(u["type"], [0, 0, 0])
        n = filled(u["id"])
        r[0] += 1
        r[1] += n >= u.get("replicas", 1)
        r[2] += n
    out = ["| Unit type | Units | Done | Conclusive records |", "|---|---|---|---|"]
    out += [f"| {t} | {a} | {b} | {c} |" for t, (a, b, c) in sorted(rows.items())]
    return "\n".join(out)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "seed":
        print("\n".join(seed()))
    elif cmd == "seed-problems":
        print("\n".join(seed_problems()))
    elif cmd == "seed-checks":
        print("\n".join(seed_checks()))
    elif cmd == "advance":
        print("\n".join(advance()))
    elif cmd == "status":
        print(status())
    else:
        sys.exit(__doc__)
