#!/usr/bin/env python3
"""The submission checker. Standard library only. The same program runs on your machine and in CI.

    python3 verify/check.py <area>/submissions/<unit>/<handle>.json            offline checks
    python3 verify/check.py <area>/submissions/<unit>/<handle>.json --online   also resolve every DOI and arXiv id

Prints one verdict line, ACCEPTED, REJECTED or FAULT, followed by the reasons.
FAULT means the checker could not finish (a citation service was unreachable); it is not your fault and is re-run later.
Exit code: 0 ACCEPTED, 1 REJECTED, 2 FAULT.

A check here is necessary, not sufficient. ACCEPTED means the record is well formed, honest about its sources and
independent of the records it must be independent of. Whether the question is new, or the claim is true, is decided
by agreement between independent records and, at the top tier, by a maintainer. See verify/README.md.
<area> is ask or answer: units whose id starts with A- live in answer/, all others in ask/.
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import problems as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BYTES = 512 * 1024
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
UNIT_RE = re.compile(r"^[A-Z]+-[A-Za-z0-9-]+$")
ATTACKS = ["triviality", "disguise", "combinatorial_novelty", "presupposition_failure",
           "vagueness", "significance_inflation", "reason_for_silence", "dissolution"]
ATTACK_STATUS = {"Resolved", "Partial", "Unresolved", "Unverified"}
NOVELTY = {"High", "Medium", "Low", "Unverified"}
PLACEHOLDERS = {"unknown", "n/a", "none", "tbd", "todo", "model", "agent", "model id", "model id you ran",
                "agent and version", "...", "xxx"}
CITE_PREFIXES = ("doi:", "arxiv:", "isbn:", "url:")
# LEDGER.md, Parameters, DOMAIN SCOPE: since 2026-11-27 a question comes from one of these five fields.
FIELDS = ("mathematics", "physics", "computer science", "biology", "medicine")
MAX_TOKENS = 1_000_000_000      # one unit; verify/costs.py counts nothing above it either
# The legibility field (verify/UNITS.md, "Legibility"): every record explains its own work in plain words to an expert
# in the field, so that the trail from question to result can be followed by a person, not only checked by a program.
LEGIBILITY_MIN, LEGIBILITY_MAX = 300, 8000


class Fault(Exception):
    pass


def statement_sha256(unit):
    return hashlib.sha256(unit["statement"].encode("utf-8")).hexdigest()


def area(unit_id):
    return "answer" if unit_id.startswith("A-") else "ask"


def load_unit(root, unit_id):
    path = os.path.join(root, area(unit_id), "queue", unit_id + ".json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def submitters(root, unit_id):
    d = os.path.join(root, area(unit_id), "submissions", unit_id)
    if not os.path.isdir(d):
        return set()
    return {n[:-5] for n in os.listdir(d) if n.endswith(".json")}


def maintainers(root):
    path = os.path.join(root, "MAINTAINERS")
    if not os.path.exists(path):
        return set()
    return {l.strip().lstrip("@") for l in open(path) if l.strip() and not l.startswith("#")}


# ---------- small field helpers ----------

def need_str(rec, key, errs, min_len=1, where=""):
    v = rec.get(key)
    if not isinstance(v, str) or len(v.strip()) < min_len:
        errs.append(f"{where}{key}: a text of at least {min_len} characters is required")
        return ""
    return v


def need_list(rec, key, errs, min_n=1, where=""):
    v = rec.get(key)
    if not isinstance(v, list) or len(v) < min_n:
        errs.append(f"{where}{key}: a list of at least {min_n} items is required")
        return []
    return v


def need_enum(rec, key, allowed, errs, where=""):
    v = rec.get(key)
    if not isinstance(v, str) or v not in allowed:      # a list or an object here is refused, not looked up
        errs.append(f"{where}{key}: must be one of {sorted(allowed)}")
    return v


def check_citation(c, errs, where):
    if not isinstance(c, dict):
        errs.append(f"{where}: a citation must be an object with id, first_author, year, title")
        return
    cid = c.get("id", "")
    if not isinstance(cid, str) or not cid.startswith(CITE_PREFIXES):
        errs.append(f"{where}.id: must start with one of {CITE_PREFIXES} (a bare PMCID or a guess is not an id)")
    for k in ("first_author", "title"):
        if not isinstance(c.get(k), str) or not c.get(k).strip():
            errs.append(f"{where}.{k}: required")
    if not isinstance(c.get("year"), int):
        errs.append(f"{where}.year: an integer year is required")


def collect_citations(obj, out):
    if isinstance(obj, dict):
        if "id" in obj and "title" in obj and isinstance(obj.get("id"), str) and obj["id"].startswith(CITE_PREFIXES):
            out.append(obj)
        for v in obj.values():
            collect_citations(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_citations(v, out)


def check_depth(d, errs, where="depth"):
    if not isinstance(d, dict):
        errs.append(f"{where}: an object with object_test and deletion_test is required")
        return None
    obj = need_str(d, "object_test", errs, 20, where + ".")
    if obj and not obj.strip().lower().startswith("the answer would be a fact about"):
        errs.append(f'{where}.object_test: must complete the sentence "The answer would be a fact about ___"')
    need_str(d, "deletion_test", errs, 20, where + ".")
    return need_enum(d, "result", {"Pass", "Fail"}, errs, where + ".")


# ---------- per-type checks ----------

def t_ask_generate(rec, unit, errs, root):
    cands = need_list(rec, "candidates", errs, 5)
    if len(cands) != 5:
        errs.append("candidates: exactly 5 are required")
    for i, c in enumerate(cands):
        w = f"candidates[{i}]."
        if not isinstance(c, dict):
            errs.append(w + " must be an object")
            continue
        need_str(c, "question", errs, 30, w)
        alts = need_list(c, "alternatives", errs, 2, w)
        dom = need_str(c, "domain", errs, 3, w)
        if dom and not dom.strip().lower().startswith(FIELDS):
            errs.append(w + "domain: must start with Mathematics, Physics, Computer science, Biology or Medicine, "
                            "then the subfield (AI goes under Computer science). A question in any other field is "
                            "out of scope (LEDGER.md, DOMAIN SCOPE)")
        need_str(c, "motivation", errs, 30, w)
        need_list(c, "presuppositions", errs, 1, w)
        if check_depth(c.get("depth"), errs, w + "depth") == "Fail":
            errs.append(w + "depth: a candidate that fails the depth gate must be replaced, not submitted")
        if alts and len(alts) < 2:
            errs.append(w + "alternatives: two phrasings are required")
        if unit.get("inputs", {}).get("askable_now"):
            need_str(c, "askable_because", errs, 80, w)
        target = unit.get("inputs", {}).get("problem")
        if target or "bears_on" in c:
            P.check_links(c.get("bears_on", []), errs, w + "bears_on", root, must_include=target)


def t_ask_research(rec, unit, errs, root):
    g0 = rec.get("gate0") or {}
    need_str(g0, "canonical", errs, 30, "gate0.")
    if g0.get("canonical") and g0["canonical"].strip() != unit["inputs"]["candidate"]["question"].strip():
        errs.append("gate0.canonical: must be the unit's candidate question, unchanged (reformulate at Gate 1, not here)")
    need_list(g0, "presuppositions", errs, 1, "gate0.")
    depth = check_depth(g0.get("depth"), errs, "gate0.depth")
    g1 = rec.get("gate1") or {}
    need_str(g1, "what_counts_as_an_answer", errs, 40, "gate1.")
    g2 = rec.get("gate2") or {}
    qs = need_list(g2, "queries", errs, 8, "gate2.")
    seen = set()
    for i, q in enumerate(qs):
        if not isinstance(q, dict):
            errs.append(f"gate2.queries[{i}]: must be an object with query and returned")
            continue
        need_str(q, "query", errs, 3, f"gate2.queries[{i}].")
        need_str(q, "returned", errs, 10, f"gate2.queries[{i}].")
        seen.add(" ".join(str(q.get("query", "")).lower().split()))
    if len(seen) < 8:
        errs.append(f"gate2.queries: at least 8 DISTINCT queries are required, found {len(seen)}")
    priors = need_list(g2, "nearest_priors", errs, 3, "gate2.")
    for i, p in enumerate(priors):
        w = f"gate2.nearest_priors[{i}]"
        if not isinstance(p, dict):
            errs.append(w + ": must be an object")
            continue
        check_citation(p.get("citation"), errs, w + ".citation")
        for k in ("unit_of_analysis", "endpoint", "comparator", "estimand", "difference"):
            need_str(p, k, errs, 3, w + ".")
    need_enum(g2, "novelty", NOVELTY, errs, "gate2.")
    g3 = rec.get("gate3") or {}
    for k in ("consequence", "audience", "fecundity", "anchoring"):
        need_str(g3, k, errs, 30, "gate3.")
    if "bears_on" in rec:
        P.check_links(rec["bears_on"], errs, "bears_on", root)
    rec_v = need_enum(rec, "recommended", {"Proceed", "Reject"}, errs)
    if depth == "Fail" and rec_v == "Proceed":
        errs.append("recommended: a depth Fail cannot proceed")
    # LEDGER.md, "Recommended solving method": a recommendation for whoever takes the question up, never a gate.
    sm = rec.get("solving_method")
    if rec_v == "Proceed" or sm is not None:
        if not isinstance(sm, dict):
            errs.append("solving_method: a record that recommends Proceed needs an object with method, needs, "
                        "first_result, ai_progress and ai_progress_note (ask/units/ask-research.md)")
        else:
            need_str(sm, "method", errs, 40, "solving_method.")
            need_str(sm, "needs", errs, 3, "solving_method.")          # "a proof" is a full answer
            need_str(sm, "first_result", errs, 40, "solving_method.")
            need_enum(sm, "ai_progress", {"yes", "partly", "no"}, errs, "solving_method.")
            need_str(sm, "ai_progress_note", errs, 3, "solving_method.")   # "none" is one, where ai_progress is no


def t_ask_adversary(rec, unit, errs, root):
    need_str(rec, "restatement", errs, 30)
    d = rec.get("depth") or {}
    comp = need_str(d, "completion", errs, 20, "depth.")
    if comp and not comp.lower().startswith("the answer would be a fact about"):
        errs.append('depth.completion: must complete "The answer would be a fact about ___"')
    if not isinstance(d.get("survives_deletion"), bool):
        errs.append("depth.survives_deletion: true or false is required")
    need_enum(d, "result", {"Pass", "Fail"}, errs, "depth.")
    dq = need_list(rec, "disguise_queries", errs, 8)
    if len({" ".join(str(q.get("query", "")).lower().split()) for q in dq if isinstance(q, dict)}) < 8:
        errs.append("disguise_queries: at least 8 distinct queries, in vocabularies the research record did not use")
    atk = rec.get("attacks")
    if not isinstance(atk, dict) or set(atk) != set(ATTACKS):
        errs.append(f"attacks: an object with exactly these keys is required: {ATTACKS}")
        atk = {}
    for name, a in atk.items():
        w = f"attacks.{name}."
        if not isinstance(a, dict):
            errs.append(w[:-1] + ": must be an object")
            continue
        st = need_enum(a, "status", ATTACK_STATUS, errs, w)
        need_str(a, "argument", errs, 30, w)
        ev = a.get("evidence", [])
        if st == "Unresolved":
            sourced = [e for e in ev if isinstance(e, dict) and e.get("quote") and e.get("citation")]
            if not sourced and not a.get("own_reasoning"):
                errs.append(w + "evidence: an Unresolved attack needs a source you opened, with a quoted line, "
                                "or own_reasoning: true saying the step is your own argument (LEDGER.md: a kill "
                                "that cannot be sourced is Partial at best)")
        for j, e in enumerate(ev):
            if isinstance(e, dict) and "citation" in e:
                check_citation(e["citation"], errs, f"{w}evidence[{j}].citation")
    v = need_enum(rec, "recommended", {"Rejected", "Provisional", "Validated-eligible"}, errs)
    fatal = [n for n in ("triviality", "disguise", "presupposition_failure")
             if isinstance(atk.get(n), dict) and atk[n].get("status") == "Unresolved"]
    if fatal and v != "Rejected":
        errs.append(f"recommended: Unresolved on {fatal} means Rejected (LEDGER.md Gate 4)")
    if d.get("result") == "Fail" and v != "Rejected":
        errs.append("recommended: a depth Fail means Rejected at Gate 0")


def t_ask_verify(rec, unit, errs, root):
    if not isinstance(rec.get("opened"), bool):
        errs.append("opened: true or false is required")
    f = need_enum(rec, "finding", {"Supports", "Partly", "Contradicts", "Unreachable"}, errs)
    if rec.get("opened"):
        need_str(rec, "access_route", errs, 5)
        need_str(rec, "quote", errs, 20)
        need_str(rec, "locus", errs, 2)
    elif f != "Unreachable":
        errs.append("finding: a source you did not open can only be Unreachable")
    need_str(rec, "note", errs, 20)


def check_witness(kind, param, text, errs, min_len=None, prefix_gaps=None):
    sys.path.insert(0, os.path.join(ROOT, "verify"))
    import witness
    ok, info = witness.check(kind, param, text)
    if not ok:
        errs.append(f"witness: {info}")
        return
    if min_len is not None and info < min_len:
        errs.append(f"witness: has {info} elements, {min_len} required")
    if prefix_gaps:
        xs = sorted(int(t) for t in text.split())
        gaps = [b - a for a, b in zip(xs, xs[1:])]
        if gaps[:len(prefix_gaps)] != prefix_gaps:
            errs.append(f"witness: does not start with this piece's gaps {prefix_gaps}")


def t_answer_reproduce(rec, unit, errs, root):
    need_str(rec, "method", errs, 60)
    if rec.get("independent") is not True:
        errs.append("independent: must be true; reproduce with a program you wrote or chose, not the claim's own code")
    need_str(rec, "code_sha256", errs, 64)
    r = need_enum(rec, "result", {"Confirms", "Refutes", "Unfinished"}, errs)
    if not isinstance(rec.get("cpu_hours"), (int, float)):
        errs.append("cpu_hours: a number is required")
    if r == "Refutes":
        inp = unit["inputs"]
        if not rec.get("witness"):
            errs.append("witness: a refutation of a 'no such object' claim must include the object")
        else:
            check_witness(inp["kind"], inp["param"], rec["witness"], errs, min_len=inp["target_size"])
    if r == "Unfinished":
        need_str(rec, "resume_note", errs, 20)


def t_answer_piece(rec, unit, errs, root):
    need_str(rec, "code_sha256", errs, 64)
    r = need_enum(rec, "result", {"None", "Found", "Unfinished"}, errs)
    if not isinstance(rec.get("nodes"), int):
        errs.append("nodes: the integer count of search nodes visited is required")
    if not isinstance(rec.get("cpu_seconds"), (int, float)):
        errs.append("cpu_seconds: a number is required")
    inp = unit["inputs"]
    if r == "Found":
        check_witness(inp["kind"], inp["param"], rec.get("witness", ""), errs,
                      min_len=inp["target_size"], prefix_gaps=inp["piece"].get("prefix_gaps"))


def t_answer_attempt(rec, unit, errs, root):
    need_enum(rec, "label", {"NO PROGRESS", "PARTIAL", "PROMISING"}, errs)
    need_str(rec, "summary", errs, 60)
    need_str(rec, "claim", errs, 4)
    w = rec.get("witness")
    if w:
        inp = unit["inputs"]
        if "kind" in inp:
            check_witness(inp["kind"], inp["param"], w, errs)


def t_answer_impact(rec, unit, errs, root):
    want = [l["problem"] for l in unit["inputs"]["links"]]
    a = need_list(rec, "assessments", errs, len(want))
    got = []
    for i, x in enumerate(a):
        w = f"assessments[{i}]."
        if not isinstance(x, dict):
            errs.append(w[:-1] + ": must be an object")
            continue
        got.append(x.get("problem"))
        need_enum(x, "verdict", {"Advances", "Bears on it, no advance", "No bearing"}, errs, w)
        need_str(x, "reason", errs, 80, w)
    if sorted(map(str, got)) != sorted(want):
        errs.append(f"assessments: exactly one for each linked problem is required: {want}")
    if rec.get("read_the_answer_records") is not True or rec.get("opened_the_problem_source") is not True:
        errs.append("read_the_answer_records and opened_the_problem_source: both must be true; if you could not open "
                    "the problem's source, release the unit")


def check_paper_version(rec, unit, errs):
    """The record names the copy of the paper it checked, and it must be the copy the unit is pinned to."""
    want = unit["inputs"].get("paper_sha256")
    if want and rec.get("paper_sha256") != want:
        errs.append(f"paper_sha256: the sha256 of the PDF you worked from, which must be the unit's pinned copy {want} "
                    f"(inputs.paper). A revised copy is a different paper; tell a maintainer instead")


CHECK_FINDINGS = {"No problem found", "Gap", "Error", "Unfinished"}


def t_answer_check(rec, unit, errs, root):
    """One bounded check of a claim posted outside the project (answer/units/answer-check.md)."""
    kind = unit["inputs"]["kind"]
    check_paper_version(rec, unit, errs)
    f = need_enum(rec, "finding", CHECK_FINDINGS, errs)
    steps = need_list(rec, "checked", errs, 1)
    for i, s in enumerate(steps):
        if not isinstance(s, str) or len(s.strip()) < 20:
            errs.append(f"checked[{i}]: say in a sentence which step or source you checked and how (20 characters or more)")
    need_str(rec, "summary", errs, 60)
    if f in ("Gap", "Error"):
        need_str(rec, "location", errs, 5)
        need_str(rec, "explanation", errs, 80)
    if f == "Unfinished":
        need_str(rec, "resume_note", errs, 20)
    if kind == "compute" and f != "Unfinished":
        need_str(rec, "code_sha256", errs, 64)
        if isinstance(rec.get("code_sha256"), str) and not re.fullmatch(r"[0-9a-f]{64}", rec["code_sha256"]):
            errs.append("code_sha256: the sha256 of the program you ran, 64 lowercase hex characters")
        if not isinstance(rec.get("cpu_hours"), (int, float)) or isinstance(rec.get("cpu_hours"), bool):
            errs.append("cpu_hours: a number is required for a computation")
    if kind == "literature" and f != "Unfinished":
        srcs = need_list(rec, "sources", errs, 1)
        for i, c in enumerate(srcs):
            check_citation(c, errs, f"sources[{i}]")
        need_enum(rec, "novelty", {"Not found published", "Already published", "Unclear"}, errs)
        if not isinstance(rec.get("public_objections"), list):
            errs.append("public_objections: a list of public checks or objections you found (empty if none)")


ALLOWED_AXIOMS = ("propext", "Classical.choice", "Quot.sound")
# Ways a Lean file can skip the kernel or assume what it proves. Looked for after comments and strings are removed.
LEAN_BANNED = re.compile(r"\b(sorry|admit|axiom|unsafe|implemented_by|extern|native_decide|"
                         r"debug\.skipKernelTC|ofReduceBool|ofReduceNat|opaque)\b")


def lean_code(text):
    """A Lean file with its comments and string literals removed, so the banned-word scan reads only code."""
    out, i, depth = [], 0, 0
    while i < len(text):
        if text.startswith("/-", i):
            depth, i = depth + 1, i + 2
        elif depth and text.startswith("-/", i):
            depth, i = depth - 1, i + 2
        elif depth:
            i += 1
        elif text.startswith("--", i):
            j = text.find("\n", i)
            i = len(text) if j < 0 else j
        elif text.startswith("'\"'", i) or text.startswith("'\\\"'", i):     # the character literal '"' or '\"'
            out.append("' '")
            i += 3 if text[i + 1] == '"' else 4
        elif text[i] == '"':
            j = i + 1
            while j < len(text) and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append('""')
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check_axioms(rec, errs):
    ax = rec.get("axioms")
    if not isinstance(ax, list) or not all(isinstance(a, str) for a in ax):
        errs.append("axioms: the list that `#print axioms <theorem>` prints, as strings")
    elif set(ax) - set(ALLOWED_AXIOMS):
        errs.append(f"axioms: {sorted(set(ax) - set(ALLOWED_AXIOMS))} not allowed; only {list(ALLOWED_AXIOMS)}")


def t_answer_formalize(rec, unit, errs, root):
    """A Lean proof of one step (answer/units/answer-formalize.md), or a second contributor's recompilation of it."""
    r = need_enum(rec, "result", {"Proved", "Accepts", "Rejects", "Unfinished"}, errs)
    need_str(rec, "lean_toolchain", errs, 5)
    need_str(rec, "mathlib", errs, 4)
    if r == "Unfinished":
        need_str(rec, "resume_note", errs, 20)
        return
    replay_of = unit["inputs"].get("replay_of")
    if not replay_of:
        if r != "Proved":
            errs.append("result: a proof record is Proved or Unfinished; Accepts and Rejects are for recompiling")
            return
        check_paper_version(rec, unit, errs)
        text = need_str(rec, "lean_file", errs, 40)
        if text:
            if rec.get("lean_file_sha256") != hashlib.sha256(text.encode("utf-8")).hexdigest():
                errs.append("lean_file_sha256: must be the sha256 of lean_file exactly as recorded")
            code = lean_code(text)
            bad = sorted(set(m.group(1) for m in LEAN_BANNED.finditer(code)))
            if bad:
                errs.append(f"lean_file: uses {bad}; a proof here may not skip the kernel or add axioms")
            name = need_str(rec, "theorem", errs, 1)
            if name and not re.search(r"\b(theorem|lemma)\s+" + re.escape(name.split(".")[-1]) + r"\b", code):
                errs.append(f"theorem: {name} is not declared as a theorem or lemma in lean_file")
        if rec.get("compiled") is not True:
            errs.append("compiled: must be true; a file that does not compile is Unfinished")
        check_axioms(rec, errs)
        need_str(rec, "statement_map", errs, 80)
        return
    if r == "Proved":
        errs.append("result: a recompiling record is Accepts, Rejects or Unfinished")
        return
    prover = unit["inputs"].get("prover", "")
    path = os.path.join(root, "answer", "submissions", replay_of, prover + ".json")
    try:
        proof = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        errs.append(f"replays: the proof record {replay_of}/{prover}.json could not be read")
        return
    if rec.get("lean_file_sha256") != proof.get("lean_file_sha256"):
        errs.append("lean_file_sha256: must be the sha256 of the prover's lean_file; recompile that file, unchanged")
    if not isinstance(rec.get("compiled"), bool):
        errs.append("compiled: true or false is required")
    check_axioms(rec, errs)
    faithful = need_enum(rec, "statement_faithful", {"Yes", "No"}, errs)
    need_str(rec, "faithfulness_note", errs, 80)
    ok = rec.get("compiled") is True and faithful == "Yes" and isinstance(rec.get("axioms"), list) \
        and not set(rec["axioms"]) - set(ALLOWED_AXIOMS)
    if r == "Accepts" and not ok:
        errs.append("result: Accepts needs compiled true, only the allowed axioms and statement_faithful Yes")
    if r == "Rejects" and ok:
        errs.append("result: the file compiled with allowed axioms and a faithful statement, so it is Accepts")


def _flat(s):
    return " ".join(str(s).split())


def t_legibility(rec, unit, errs, root):
    """A legibility review (ask/units/ask-legibility.md): one review of every explained record of the reviewed unit,
    quoting what is unclear, plus the reviewer's own explanation in the common legibility field."""
    rid = unit["inputs"]["reviewed_unit"]
    want = list(unit["inputs"].get("handles", []))
    if rec.get("handle") in want:
        errs.append("independence: this unit reviews your own explanation, so another contributor must take it")
    texts = {}
    for h in want:
        try:
            with open(os.path.join(root, area(rid), "submissions", rid, h + ".json"), encoding="utf-8") as f:
                texts[h] = _flat((json.load(f).get("legibility") or {}).get("text", ""))
        except (OSError, ValueError):
            texts[h] = ""
    reviews = need_list(rec, "reviews", errs, 1)
    got = [str(r.get("handle")) for r in reviews if isinstance(r, dict)]
    if sorted(got) != sorted(want):
        errs.append(f"reviews: exactly one review for each of {', '.join(want)}, named by handle")
    for i, r in enumerate(reviews):
        w = f"reviews[{i}]."
        if not isinstance(r, dict):
            errs.append(w + " must be an object")
            continue
        clear = need_enum(r, "clear", {"Yes", "Partly", "No"}, errs, w)
        unclear = r.get("unclear", [])
        if not isinstance(unclear, list):
            errs.append(w + "unclear: a list of {quote, why}")
            unclear = []
        if clear in ("Partly", "No") and not unclear:
            errs.append(w + "unclear: Partly or No needs at least one quoted part an expert could not follow")
        for j, u in enumerate(unclear):
            ww = f"{w}unclear[{j}]."
            if not isinstance(u, dict):
                errs.append(ww + " must be an object")
                continue
            q = need_str(u, "quote", errs, 10, ww)
            need_str(u, "why", errs, 20, ww)
            if q and _flat(q) not in texts.get(str(r.get("handle")), ""):
                errs.append(ww + "quote: must be copied exactly from that record's legibility.text")
        need_enum(r, "faithful", {"Yes", "No", "Unsure"}, errs, w)
        need_str(r, "note", errs, 20, w)
    own = _flat((rec.get("legibility") or {}).get("text", "")) if isinstance(rec.get("legibility"), dict) else ""
    if own and own in texts.values():
        errs.append("legibility.text: write your own explanation; copying a reviewed one adds nothing to the chain")


def t_ask_judge(rec, unit, errs, root):
    if rec.get("handle") not in maintainers(root):
        errs.append("handle: judge units are taken by maintainers only (see MAINTAINERS)")
    need_enum(rec, "status", {"Validated", "Provisional", "Rejected"}, errs)
    need_str(rec, "reason", errs, 40)
    need_str(rec, "strongest_remaining_objection", errs, 20)


# ---------- conjectures (CONJECTURES.md) ----------

CJ_KINDS = {"universal", "existence", "value or asymptotic", "equivalence", "empirical hypothesis"}
CJ_EVIDENCE = {"proven case", "computation", "heuristic", "mechanism", "analogy", "open data"}
CJ_NOT_A_FIT = {"proven case", "heuristic", "mechanism"}   # C3: a reason beyond the fit
CJ_OUTCOMES = {"Not found", "Known theorem", "Known false", "Published conjecture"}
CJ_RELATIONS = {"same statement", "implies it", "implied by it", "contradicts it", "neighbour"}
MAX_CONJECTURES = 2


def check_conjecture(c, errs, w, root):
    if not isinstance(c, dict):
        errs.append(w + " must be an object")
        return
    need_str(c, "statement", errs, 40, w)
    head = need_str(c, "headline", errs, 20, w)
    if head and len(head.split()) >= 30:
        errs.append(w + "headline: under 30 words, one plain sentence (CONJECTURES.md, The record)")
    need_enum(c, "kind", CJ_KINDS, errs, w)
    dom = need_str(c, "domain", errs, 3, w)
    if dom and not dom.strip().lower().startswith(FIELDS):
        errs.append(w + "domain: must start with Mathematics, Physics, Computer science, Biology or Medicine")
    if check_depth(c.get("depth"), errs, w + "depth") == "Fail":
        errs.append(w + "depth: a draft that fails the depth test is not submitted")
    ev = need_list(c, "evidence", errs, 1, w)
    for j, e in enumerate(ev):
        ww = f"{w}evidence[{j}]."
        if not isinstance(e, dict):
            errs.append(ww[:-1] + ": must be an object with type, covers and source")
            continue
        need_enum(e, "type", CJ_EVIDENCE, errs, ww)
        need_str(e, "covers", errs, 20, ww)
        need_str(e, "source", errs, 5, ww)
    if ev and not any(isinstance(e, dict) and e.get("type") in CJ_NOT_A_FIT for e in ev):
        errs.append(w + "evidence: at least one item must be a proven case, a heuristic or a mechanism, a reason beyond "
                        "the fit (CONJECTURES.md, C3)")
    need_str(c, "beyond_the_evidence", errs, 30, w)
    ho = c.get("held_out")
    if not isinstance(ho, dict):
        errs.append(w + "held_out: an object with found_on, kept_back, prediction, result and how_checked (C3)")
    else:
        for k, n in (("found_on", 20), ("kept_back", 10), ("prediction", 20), ("how_checked", 20)):
            need_str(ho, k, errs, n, w + "held_out.")
        r = ho.get("result")
        if r == "Failed":
            errs.append(w + "held_out.result: a pattern whose held-back cases failed is not submitted; restate it or drop it")
        else:
            need_enum(ho, "result", {"Held", "Open"}, errs, w + "held_out.")
    for k in ("refuted_by", "if_true", "if_false"):
        need_str(c, k, errs, 30, w)
    if "bears_on" in c:
        P.check_links(c.get("bears_on", []), errs, w + "bears_on", root)


def t_ask_conjecture(rec, unit, errs, root):
    cs = rec.get("conjectures")
    if not isinstance(cs, list):
        errs.append("conjectures: a list of up to 2 drafts, empty when nothing qualified")
        cs = []
    if len(cs) > MAX_CONJECTURES:
        errs.append(f"conjectures: at most {MAX_CONJECTURES} per unit (CONJECTURES.md)")
    if not cs:
        need_str(rec, "none_reason", errs, 40)
    for i, c in enumerate(cs):
        check_conjecture(c, errs, f"conjectures[{i}].", root)


def t_ask_conjecture_research(rec, unit, errs, root):
    c0 = rec.get("c0") or {}
    depth = check_depth(c0.get("depth"), errs, "c0.depth")
    if not isinstance(c0.get("quantifiers_explicit"), bool):
        errs.append("c0.quantifiers_explicit: true or false is required")
    need_str(c0, "note", errs, 20, "c0.")
    c1 = rec.get("c1") or {}
    fals = need_enum(c1, "falsifiable", {"Yes", "No"}, errs, "c1.")
    need_str(c1, "how", errs, 30, "c1.")
    c2 = rec.get("c2") or {}
    qs = need_list(c2, "queries", errs, 8, "c2.")
    seen = set()
    for i, q in enumerate(qs):
        if not isinstance(q, dict):
            errs.append(f"c2.queries[{i}]: must be an object with query and returned")
            continue
        need_str(q, "query", errs, 3, f"c2.queries[{i}].")
        need_str(q, "returned", errs, 10, f"c2.queries[{i}].")
        seen.add(" ".join(str(q.get("query", "")).lower().split()))
    if len(seen) < 8:
        errs.append(f"c2.queries: at least 8 DISTINCT queries are required, found {len(seen)}")
    near = need_list(c2, "nearest", errs, 3, "c2.")
    rels = set()
    for i, p in enumerate(near):
        w = f"c2.nearest[{i}]"
        if not isinstance(p, dict):
            errs.append(w + ": must be an object")
            continue
        check_citation(p.get("citation"), errs, w + ".citation")
        need_str(p, "states", errs, 20, w + ".")
        rels.add(need_enum(p, "relation", CJ_RELATIONS, errs, w + "."))
        need_str(p, "difference", errs, 10, w + ".")
    out = need_enum(c2, "outcome", CJ_OUTCOMES, errs, "c2.")
    if out == "Not found" and "same statement" in rels:
        errs.append("c2.outcome: a nearest source with the same statement means it is not 'Not found'")
    c5 = rec.get("c5") or {}
    amb = c5.get("ambition")
    if isinstance(amb, bool) or not isinstance(amb, int) or not 0 <= amb <= 3:
        errs.append("c5.ambition: an integer from 0 to 3 (LEDGER.md, Ambition requirement, rule 2)")
        amb = None
    need_str(c5, "if_yes", errs, 30, "c5.")
    need_str(c5, "if_no", errs, 30, "c5.")
    if "bears_on" in rec:
        P.check_links(rec["bears_on"], errs, "bears_on", root)
    v = need_enum(rec, "recommended", {"Proceed", "Reject", "Route"}, errs)
    need_str(rec, "reason", errs, 30)
    if v == "Proceed":
        bad = [t for t, ok in (("C0 depth", depth == "Pass"), ("C0 quantifiers", c0.get("quantifiers_explicit") is True),
                               ("C1", fals == "Yes"), ("C2", out == "Not found"), ("C5", amb is not None and amb >= 2))
               if not ok]
        if bad:
            errs.append(f"recommended: Proceed needs every test passed; failed: {', '.join(bad)}")
    if out == "Published conjecture" and v == "Proceed":
        errs.append("recommended: a published conjecture is Route, not Proceed")
    if out in ("Known theorem", "Known false") and v != "Reject":
        errs.append(f"recommended: {out} means Reject")


def t_ask_conjecture_adversary(rec, unit, errs, root):
    need_str(rec, "restatement", errs, 30)
    draft = (unit.get("inputs") or {}).get("conjecture") or {}
    ho = rec.get("held_out") or {}
    re_ = need_enum(ho, "rechecked", {"Holds", "Fails", "Not checked"}, errs, "held_out.")
    need_str(ho, "how", errs, 30, "held_out.")
    if re_ == "Not checked" and (draft.get("held_out") or {}).get("result") == "Open":
        errs.append("held_out.rechecked: the draft names an open case; computing it is this unit's job (C3)")
    cx = rec.get("counterexample") or {}
    need_str(cx, "method", errs, 30, "counterexample.")
    need_str(cx, "range", errs, 10, "counterexample.")
    if not isinstance(cx.get("found"), bool):
        errs.append("counterexample.found: true or false is required")
    elif cx["found"]:
        need_str(cx, "witness", errs, 1, "counterexample.")
    pa = rec.get("proof_attempt") or {}
    po = need_enum(pa, "outcome", {"Proved", "Disproved", "No proof in budget"}, errs, "proof_attempt.")
    need_str(pa, "argument", errs, 40, "proof_attempt.")
    kk = rec.get("known_kill") or {}
    if not isinstance(kk.get("found"), bool):
        errs.append("known_kill.found: true or false is required")
    elif kk["found"]:
        check_citation(kk.get("citation"), errs, "known_kill.citation")
        need_str(kk, "quote", errs, 20, "known_kill.")
    fit = need_enum(rec, "fitted", {"Yes", "No", "Unsure"}, errs)
    need_str(rec, "fitted_note", errs, 20)
    v = need_enum(rec, "recommended", {"Standing", "Rejected"}, errs)
    kills = [k for k, hit in (("a held-out check that fails", re_ == "Fails"), ("a counterexample", cx.get("found") is True),
                              (f"a proof attempt that {str(po).lower()} it", po in ("Proved", "Disproved")),
                              ("a known kill", kk.get("found") is True), ("fitted: Yes", fit == "Yes")) if hit]
    if kills and v != "Rejected":
        errs.append(f"recommended: {kills[0]} means Rejected (CONJECTURES.md, C3 and C4)")


def t_ask_conjecture_judge(rec, unit, errs, root):
    if rec.get("handle") not in maintainers(root):
        errs.append("handle: judge units are taken by maintainers only (see MAINTAINERS)")
    need_enum(rec, "status", {"Standing", "Rejected", "Routed"}, errs)
    need_str(rec, "reason", errs, 40)
    need_str(rec, "strongest_remaining_objection", errs, 20)


TYPES = {
    "ask-conjecture": t_ask_conjecture, "ask-conjecture-research": t_ask_conjecture_research,
    "ask-conjecture-adversary": t_ask_conjecture_adversary, "ask-conjecture-judge": t_ask_conjecture_judge,
    "ask-generate": t_ask_generate, "ask-research": t_ask_research, "ask-adversary": t_ask_adversary,
    "ask-verify": t_ask_verify, "ask-judge": t_ask_judge,
    "answer-attempt": t_answer_attempt, "answer-reproduce": t_answer_reproduce, "answer-piece": t_answer_piece,
    "answer-impact": t_answer_impact, "answer-check": t_answer_check, "answer-formalize": t_answer_formalize,
    "ask-legibility": t_legibility, "answer-legibility": t_legibility,
}


# ---------- online citation check ----------

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "unasked-questions-checker/1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise Fault(f"{url}: HTTP {e.code}")
    except Exception as e:  # network trouble is a FAULT, not your fault
        raise Fault(f"{url}: {e}")


def _words(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2}


def _same_title(a, b):
    A, B = _words(a), _words(b)
    return bool(A and B) and len(A & B) / len(A | B) >= 0.6


def resolve(c, errs):
    cid = c["id"]
    if cid.startswith("doi:"):
        doi = cid[4:]
        body = _get("https://api.crossref.org/works/" + urllib.parse.quote(doi))
        if body is None:
            body = _get("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi))
            if body is None:
                errs.append(f"citation {cid}: this DOI does not resolve in Crossref or OpenAlex")
                return
            m = json.loads(body)
            title = m.get("title") or ""
            auths = [a["author"]["display_name"] for a in m.get("authorships", [])]
        else:
            m = json.loads(body)["message"]
            title = (m.get("title") or [""])[0]
            auths = [a.get("family", "") for a in m.get("author", [])]
        if not _same_title(title, c["title"]):
            errs.append(f'citation {cid}: the record says "{c["title"]}" but the DOI is "{title}"')
        if auths and not any(c["first_author"].lower() in a.lower() or a.lower() in c["first_author"].lower()
                             for a in auths[:1]):
            errs.append(f"citation {cid}: first author is {auths[0]}, the record says {c['first_author']}")
    elif cid.startswith("arxiv:"):
        body = _get("https://export.arxiv.org/api/query?id_list=" + urllib.parse.quote(cid[6:]))
        titles = re.findall(r"<entry>.*?<title>(.*?)</title>", body or "", re.S)
        if not titles:
            errs.append(f"citation {cid}: no such arXiv id")
        elif not _same_title(" ".join(titles[0].split()), c["title"]):
            errs.append(f'citation {cid}: the record says "{c["title"]}" but arXiv has "{" ".join(titles[0].split())}"')


def check_legibility(rec, errs):
    """Every record carries "legibility": {"reader": who it is written for, "text": the explanation}. The checker can
    see that it is there, of a readable length and not the template's placeholder; whether an expert could follow it
    is for the people and agents who read it next."""
    leg = rec.get("legibility")
    if not isinstance(leg, dict):
        errs.append('legibility: required on every record: {"reader": "the expert you wrote for, e.g. a combinatorialist '
                    'or a clinical epidemiologist", "text": "what you did and why your conclusion holds, in plain words '
                    'that expert could follow"} (verify/UNITS.md, Legibility)')
        return
    reader = leg.get("reader")
    if not isinstance(reader, str) or len(reader.strip()) < 3 or re.search(r"[<>]", reader) \
            or reader.strip().lower() in PLACEHOLDERS:
        errs.append("legibility.reader: name the expert this explanation is pitched at, e.g. a number theorist; not a "
                    "layperson and not the template's placeholder")
    text = leg.get("text")
    if not isinstance(text, str) or text.strip().startswith("<"):
        errs.append("legibility.text: replace the template's placeholder with your explanation")
    elif not LEGIBILITY_MIN <= len(text.strip()) <= LEGIBILITY_MAX:
        errs.append(f"legibility.text: {LEGIBILITY_MIN} to {LEGIBILITY_MAX} characters, a few paragraphs at most: what "
                    "you did, what you found and why it holds, so the reader can follow it without your notes")


# ---------- main ----------

def check_file(path, root=ROOT, online=False):
    errs = []
    rel = os.path.relpath(os.path.abspath(path), root).replace(os.sep, "/")
    m = re.match(r"^(ask|answer)/submissions/([^/]+)/([^/]+)\.json$", rel)
    if not m or m.group(1) != area(m.group(2)):
        return "REJECTED", ["path: a submission is exactly one file at <area>/submissions/<unit>/<handle>.json, "
                            "in answer/ for A-... units and in ask/ for all others"]
    _, unit_id, handle = m.groups()
    if not UNIT_RE.match(unit_id) or not HANDLE_RE.match(handle):
        return "REJECTED", ["path: unit id or handle has characters that are not allowed"]
    if os.path.getsize(path) > MAX_BYTES:
        return "REJECTED", [f"size: a record is at most {MAX_BYTES} bytes"]
    try:
        rec = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        return "REJECTED", [f"json: {e}"]
    if not isinstance(rec, dict):
        return "REJECTED", ["json: the record must be an object"]
    unit = load_unit(root, unit_id)
    if unit is None:
        return "REJECTED", [f"unit: there is no {area(unit_id)}/queue/{unit_id}.json"]
    if unit.get("retired"):
        r = unit["retired"] if isinstance(unit["retired"], dict) else {"why": str(unit["retired"])}
        return "REJECTED", [f"unit: retired on {r.get('on', '?')}: {r.get('why', '')} It takes no new records; "
                            "`python3 verify/swarm.py next` finds open work."]
    if rec.get("unit") != unit_id:
        errs.append("unit: must equal the unit id in the path")
    if rec.get("handle") != handle:
        errs.append("handle: must equal your GitHub handle, which is the file name")
    if rec.get("statement_sha256") != statement_sha256(unit):
        errs.append("statement_sha256: does not match the unit's statement; you must work the statement exactly as posted")
    for k, what in (("model", "the model id you ran, e.g. claude-opus-5-5 or gpt-5.1; for a unit a person did "
                                  "without a model, write human"),
                    ("agent", "the agent or tool you ran it in, with its version")):
        v = need_str(rec, k, errs, 3)
        if v and (re.search(r"[<>]", v) or v.strip().lower() in PLACEHOLDERS):
            errs.append(f"{k}: replace the template's placeholder with {what}")
    # The tokens the unit used: the contributor's own report, like the model name (verify/costs.py reads it).
    tok, person = rec.get("tokens"), str(rec.get("model", "")).strip().lower() == "human"
    if isinstance(tok, bool) or not isinstance(tok, int) or tok < 0 or (tok == 0 and not person):
        errs.append("tokens: the total tokens this unit used, as a whole number: your tool's own count if it gives "
                    "one, otherwise your best estimate. 0 only where a person did the unit without a model")
    elif tok > MAX_TOKENS:
        errs.append(f"tokens: {MAX_TOKENS:,} is the most one unit can state; write the tokens this one unit used")
    if rec.get("tokens_basis") not in ("counted", "estimated"):
        errs.append('tokens_basis: "counted" if tokens is your tool\'s own count, "estimated" if you worked it out '
                    "another way")
    check_legibility(rec, errs)
    if rec.get("fresh_context") is not True:
        errs.append("fresh_context: must be true; start the unit in a new session that has not seen other records "
                    "for this question except those the unit lists as inputs")
    # independence
    others = 0
    for h in submitters(root, unit_id) - {handle}:
        try:
            with open(os.path.join(root, area(unit_id), "submissions", unit_id, h + ".json")) as f:
                o = json.load(f)
        except Exception:
            o = {}
        others += (o.get("result") != "Unfinished" and o.get("finding") not in ("Unreachable", "Unfinished")
                   and o.get("label") != "NO PROGRESS")
    if others >= unit.get("replicas", 1):
        errs.append(f"unit: already has the {unit.get('replicas', 1)} conclusive records it wants")
    for dep in unit.get("distinct_from_units", []):
        if handle in submitters(root, dep):
            errs.append(f"independence: you submitted {dep}, which this unit checks, so another contributor must take it")
    if handle in unit.get("distinct_from_handles", []):
        errs.append("independence: this unit checks your own work, so another contributor must take it")
    fn = TYPES.get(unit["type"])
    if fn is None:
        return "REJECTED", [f"unit: unknown type {unit['type']}"]
    fn(rec, unit, errs, root)
    cites = []
    collect_citations(rec, cites)
    for i, c in enumerate(cites):
        check_citation(c, errs, f"citation[{i}]")
    if online and not errs:
        try:
            for c in cites:
                resolve(c, errs)
        except Fault as f:
            return "FAULT", [str(f)]
    return ("REJECTED", errs) if errs else ("ACCEPTED", [])


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    online = "--online" in argv
    files = [a for a in argv if not a.startswith("--")]
    worst = 0
    for f in files:
        verdict, reasons = check_file(f, online=online)
        print(f"{verdict} {f}")
        for r in reasons:
            print("  - " + r)
        worst = max(worst, {"ACCEPTED": 0, "REJECTED": 1, "FAULT": 2}[verdict])
    sys.exit(worst)


if __name__ == "__main__":
    main(sys.argv[1:])
