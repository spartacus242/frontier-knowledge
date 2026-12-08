#!/usr/bin/env python3
"""Build site/data.js: the numbers behind the landing page's leaderboard and charts. Standard library only.

    python3 verify/site_data.py > site/data.js

Like BOARD.md, everything here is computed from files in this repository: the queues, the accepted records,
answer/results.json, the ledger and MAINTAINERS. Nothing is an agent's own account of its work, and the page
shows nothing that this file does not carry.

Optional keys this script passes through when a unit or a result has them, so other work can add them without a
change here:
- a queue unit's "field" (otherwise the field is worked out from the unit, see unit_field)
- a result's or a unit's "frontier" (true marks it as potentially frontier-expanding) and "field"
- a result's "importance" (1 well-known problem, 2 open in the literature, 3 correction of a published value,
  4 extension of a published record), and the ladder keys rung() reads: "literature_checked", "reviewed",
  "accepted", "withdrawn", "novelty_confirmed"
- a result's "also_units" (unit ids whose records also earn credit on the claim), and CONTRIBUTORS.json at the
  repository root (display names contributors chose for themselves). `--credits` prints the credit sentence per claim
- answer/open-problems.json, if it exists: a list of {"field", "title", ...} shown per field
- ledger/endorsements.json: experts' written agreement with a ledger question, set by a maintainer (endorsements()).
  An optional mark: it changes no question's status, and the ledger totals count it separately as "endorsed". `--endorsements` checks the file and prints each
  endorsement as the site will show it
- ledger/legibility.json: the plain explanation of each admitted ledger question, for an expert in its field
  (legibility()). The open questions page shows it beside the question as posed. `--legibility` checks the file and
  lists admitted questions that do not have one yet
- problems/legibility.json: the same for the open problems, well-known and open in the literature
  (problem_legibility()). `--problem-legibility` checks it and lists open problems without one
"""
import datetime
import importlib.util
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import units as U  # noqa: E402
import costs as C  # noqa: E402
import trial as T  # noqa: E402

FIELDS = ("Mathematics", "Physics", "Computer science and AI", "Biology", "Medicine", "Other fields")


def field_of(label):
    """Fold the ledger's free-text field labels into six buckets, by how the label starts. Since 2026-11-27 a new
    question comes from one of the first five; "Other fields" holds entries admitted before that."""
    s = (label or "").strip().lower()
    for prefix, name in (("math", "Mathematics"), ("combinator", "Mathematics"), ("number theory", "Mathematics"),
                         ("physic", "Physics"), ("computer", "Computer science and AI"),
                         ("ai", "Computer science and AI"), ("biolog", "Biology"), ("medic", "Medicine")):
        if s.startswith(prefix):
            return name
    return "Other fields"


def ledger_rows():
    path = os.path.join(U.ROOT, "ledger", "INDEX.md")
    rows = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            m = re.match(r"^\| (UQ-(\d{4})(\d{2})(\d{2})-\d+) \| (\w+) \| (.*?) \| (.*) \|\s*$", line)
            if m:
                rows.append({"id": m.group(1), "date": "-".join(m.group(2, 3, 4)), "status": m.group(5),
                             "field": field_of(m.group(6)), "question": m.group(7)})
    return rows


ENDORSABLE = ("Provisional", "Validated")     # a question must have survived the gates before an expert endorses it


def maintainers():
    path = os.path.join(U.ROOT, "MAINTAINERS")
    return [x.strip() for x in open(path) if x.strip() and not x.startswith("#")] if os.path.exists(path) else []


def endorsements(strict=False):
    """ledger/endorsements.json: one record per expert who agreed in writing with a ledger question
    (ANNOUNCEMENTS.md, "Questions endorsed by an expert"). Returns {question id: [public record, ...]}, with the
    expert's name only where their consent to be named is recorded. A record that breaks a rule stops the build
    (ValueError), so the site never shows a name, or an endorsement, that the file does not support. One exception:
    a question whose ledger status has since changed (a re-check rejected it) is left out with a warning instead of
    stopping every later build; strict=True (the maintainer's --endorsements check) refuses it."""
    path = os.path.join(U.ROOT, "ledger", "endorsements.json")
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("ledger/endorsements.json must be a list of records")
    status = {r["id"]: r["status"] for r in ledger_rows()}
    maint = {m.lower() for m in maintainers()}
    is_day = lambda d: isinstance(d, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", d)
    out = {}
    for i, e in enumerate(data):
        where = "ledger/endorsements.json, record %d" % (i + 1)
        if not isinstance(e, dict):
            raise ValueError(where + ": not an object")
        q, consent, expert = e.get("question"), e.get("consent"), e.get("expert")
        stale = q in status and status[q] not in ENDORSABLE
        if (q not in status or strict) and status.get(q) not in ENDORSABLE:
            raise ValueError("%s: %r is not a ledger question with status %s" % (where, q, " or ".join(ENDORSABLE)))
        if not is_day(e.get("date")):
            raise ValueError(where + ": date must be YYYY-MM-DD, the day the expert's written agreement was received")
        words = " ".join(str(e.get("agreement", "")).split())
        if len(words) < 20:
            raise ValueError(where + ": agreement must quote the expert's written agreement, word for word")
        if not isinstance(consent, dict) or consent.get("agreement") is not True or not isinstance(consent.get("name"), bool) \
                or not is_day(consent.get("recorded")):
            raise ValueError(where + ': consent must be {"agreement": true, "name": true or false, "recorded": '
                             '"YYYY-MM-DD"}: the expert agreed in writing that their words may be published, and said '
                             "whether they may be named")
        if consent["name"]:
            if not isinstance(expert, dict) or not str(expert.get("name", "")).strip():
                raise ValueError(where + ": consent to be named is recorded, so expert.name is required")
        elif expert is not None:
            raise ValueError(where + ": no consent to be named, so the record must carry no expert block at all: "
                             "a name or a role stays out of this public file until the expert agrees")
        if str(e.get("recorded_by", "")).lower() not in maint:
            raise ValueError(where + ": recorded_by must be a handle in MAINTAINERS")
        if stale:
            print("site_data.py: %s: %s is now %s in the ledger, so its endorsement is not shown" % (where, q, status[q]),
                  file=sys.stderr)
            continue
        rec = {"date": e["date"], "agreement": words}
        if consent["name"]:
            rec["name"] = " ".join(str(expert["name"]).split())[:80]
            role = " ".join(str(expert.get("role", "")).split())[:160]
            if role:
                rec["role"] = role
        out.setdefault(q, []).append(rec)
    for recs in out.values():
        recs.sort(key=lambda r: r["date"])
    return out


# The same bounds verify/check.py puts on a record's legibility text (verify/UNITS.md, "Legibility").
LEGIBILITY_MIN, LEGIBILITY_MAX = 300, 8000


def plain_entry(where, e):
    """One plain explanation, checked: {"reader", "text", "written_by", "date"} in, {"reader", "text", "by", "date"}
    out. Raises ValueError on an entry that breaks a rule."""
    if not isinstance(e, dict):
        raise ValueError(where + ": not an object")
    reader, text = e.get("reader"), e.get("text")
    if not isinstance(reader, str) or not 3 <= len(reader.strip()) <= 120 or re.search(r"[<>]", reader) \
            or reader.strip().lower() in ("a layperson", "layperson", "an expert", "expert", "tbd", "todo"):
        raise ValueError(where + ": reader must name the expert the explanation is pitched at, e.g. a number "
                         "theorist, in 3 to 120 characters")
    if not isinstance(text, str) or text.strip().startswith("<") \
            or not LEGIBILITY_MIN <= len(text.strip()) <= LEGIBILITY_MAX:
        raise ValueError(where + ": text must be the explanation itself, %d to %d characters"
                         % (LEGIBILITY_MIN, LEGIBILITY_MAX))
    if not str(e.get("written_by", "")).strip():
        raise ValueError(where + ": written_by must say who wrote it (a person's handle, or which agent)")
    if not (isinstance(e.get("date"), str) and re.match(r"^\d{4}-\d{2}-\d{2}$", e["date"])):
        raise ValueError(where + ": date must be YYYY-MM-DD, the day it was written")
    return {"reader": " ".join(reader.split()), "text": text.strip(), "by": " ".join(str(e["written_by"]).split()),
            "date": e["date"]}


def legibility(strict=False):
    """ledger/legibility.json: the plain explanation of each admitted ledger question, pitched at an expert in its
    field (verify/UNITS.md, "Legibility"). The ledger itself is append-only, so the explanation lives beside it,
    keyed by question id: {"UQ-...": {"reader", "text", "written_by", "date"}}. Returns {question id: {"reader",
    "text", "by", "date"}}. An entry that breaks a rule stops the build (ValueError), so the site never shows an
    explanation the file does not support. A question whose ledger status has since left Provisional/Validated is
    left out with a warning; strict=True (the --legibility check) refuses it instead."""
    path = os.path.join(U.ROOT, "ledger", "legibility.json")
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("ledger/legibility.json must be an object keyed by ledger question id")
    status = {r["id"]: r["status"] for r in ledger_rows()}
    out = {}
    for q, e in data.items():
        where = "ledger/legibility.json, %s" % q
        if q not in status:
            raise ValueError(where + ": not a ledger question")
        rec = plain_entry(where, e)
        if status[q] not in ENDORSABLE:
            if strict:
                raise ValueError("%s: %s is now %s in the ledger" % (where, q, status[q]))
            print("site_data.py: %s: %s is now %s in the ledger, so its explanation is not shown" % (where, q, status[q]),
                  file=sys.stderr)
            continue
        out[q] = rec
    return out


def problem_legibility(strict=False):
    """problems/legibility.json: the plain explanation of each open problem on the open questions page, the
    well-known ones in problems/open.json and the ones open in the literature in ledger/routed-open-problems.md
    (both read by verify/problems.py). Same shape and rules as ledger/legibility.json, keyed by problem id
    ("OP-MATH-RH", "OP-UQ-20261015-02"). A problem no longer open is left out with a warning; strict=True (the
    --problem-legibility check) refuses it instead."""
    import problems as P
    path = os.path.join(U.ROOT, "problems", "legibility.json")
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("problems/legibility.json must be an object keyed by problem id")
    probs = P.load(U.ROOT)
    out = {}
    for q, e in data.items():
        where = "problems/legibility.json, %s" % q
        if q not in probs:
            raise ValueError(where + ": not a problem id (run python3 verify/problems.py)")
        rec = plain_entry(where, e)
        if probs[q].get("status", "open") != "open":
            if strict:
                raise ValueError("%s: %s is no longer open" % (where, q))
            print("site_data.py: %s: %s is no longer open, so its explanation is not shown" % (where, q), file=sys.stderr)
            continue
        out[q] = rec
    return out


def endorsed_by(recs):
    """"Endorsed by Jane Doe", "Endorsed by an expert", "Endorsed by Jane Doe and 2 experts": names only where the
    record carries one, which is only where the expert agreed to be named."""
    named = [r["name"] for r in recs if r.get("name")]
    rest = len(recs) - len(named)
    parts = named + (["an expert"] if rest == 1 else ["%d experts" % rest] if rest else [])
    return "Endorsed by " + (parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1])


def norm_question(q):
    """A question's text for comparison: no version marker, case or spacing, and no closing punctuation."""
    q = re.sub(r"^\[[^\]]*\]\s*", "", (q or "").replace("\\|", "|").strip())
    q = re.sub(r"^\((?:V\d|R\d|Gate)[^)]*\)\s*", "", q)
    return " ".join(q.lower().split()).rstrip(" ?.")


def ledger_matcher(led):
    """A test for "this question already has a ledger entry". The judge of a crowd question appends its entry to
    ledger/unasked-ledger.md, so a judged candidate must then be counted from the ledger and not a second time from
    ask/. An entry's canonical question is the candidate's question unchanged (LEDGER.md, Gate 0); its headline may be
    reworded, so both are compared, and the index's cut text (200 characters) as a prefix when the full ledger is not
    checked out."""
    full, cut = set(), {norm_question(r.get("question")) for r in led}
    src = os.path.join(U.ROOT, "ledger", "unasked-ledger.md")
    tool = os.path.join(U.ROOT, "ledger", "tools", "make-index.py")
    if os.path.exists(src) and os.path.exists(tool):
        spec = importlib.util.spec_from_file_location("make_index", tool)
        mi = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mi)
        for _, body in re.findall(r"^ID:\s*(UQ-\S+)\n(.*?)(?=\n---\n|\Z)", open(src, encoding="utf-8").read(),
                                  re.S | re.M):
            full.update(norm_question(mi.field(body, k)) for k in ("Question (canonical)", "Question (headline)"))
    full.discard("")
    cut = {c for c in cut if len(c) >= 40}

    def known(q):
        q = norm_question(q)
        return q in full or any(q.startswith(c) for c in cut)
    return known


def pipeline_rows(units, known, today):
    """Every candidate proposed in the crowd asking pipeline (ask/, Q-GEN and Q-NOW rounds of five) that has no ledger entry
    yet, one row each, dated by the day its round was filed. Its status is its judge's verdict (Q-JDG) once there is
    one, and "checking" until then: research, adversaries and source checks only recommend, the judge decides, so a
    candidate is still standing until a verdict rejects it. A record with no usable date counts on the data date."""
    rows = []
    for uid in sorted(units):
        if units[uid]["type"] != "ask-generate":
            continue
        s = U.subs(uid)
        if not s:
            continue
        n = U.gen_tail(uid)
        rec = next(iter(s.values()))      # the record that opened the research units (units.py, advance)
        day = next((d for d in (str(rec.get(k, ""))[:10] for k in ("finished", "started"))
                    if re.match(r"^\d{4}-\d{2}-\d{2}$", d)), today)
        for k, c in enumerate(rec.get("candidates", []), 1):
            if not isinstance(c, dict) or known(c.get("question", "")):
                continue
            jdg = f"Q-JDG-{n}-{k}"
            verdict = next(iter(U.subs(jdg).values()), {}).get("status") if jdg in units else None
            rows.append({"id": f"Q-RES-{n}-{k}", "date": day, "status": verdict or "checking",
                         "field": field_of(c.get("domain"))})
    return rows


def unit_field(u, ledger_field):
    if u.get("field"):
        return field_of(u["field"]) if field_of(u["field"]) != "Other fields" else u["field"]
    inp = u.get("inputs", {})
    if inp.get("ledger_entry") in ledger_field:
        return ledger_field[inp["ledger_entry"]]
    if u["type"] in ("answer-reproduce", "answer-piece") or u["id"].startswith("V-LR-"):
        return "Mathematics"      # every founding answer unit is a van der Waerden-type computation
    if u["type"] == "ask-generate":
        return "All five fields"      # a round of new questions may draw on any of the five
    return field_of(inp["area"]) if inp.get("area") else "Other fields"


def results(units):
    """The claims on the board, with outside progress as numbers (the same rules as board.py's answers())."""
    path = os.path.join(U.ROOT, "answer", "results.json")
    out = []
    names = display_names()
    for r in (json.load(open(path)) if os.path.exists(path) else []):
        row = {"claim": r["claim"], "inside": r.get("inside", ""), "frontier": bool(r.get("frontier")),
               "field": r.get("field", "Mathematics"), "have": 0, "want": 0, "refuted": False, "kind": "none"}
        if r.get("unit") and r["unit"] in units and U.retired(units[r["unit"]]) and not U.done(units[r["unit"]]):
            row.update(kind="retired")      # the maintainer stopped outside checks on it; the claim stays on record
        elif r.get("unit") and r["unit"] in units:
            recs = U.subs(r["unit"]).values()
            row.update(kind="reproductions", unit=r["unit"], want=units[r["unit"]].get("replicas", 1),
                       have=sum(1 for x in recs if x.get("result") == "Confirms"),
                       refuted=any(x.get("result") == "Refutes" for x in recs))
        elif r.get("piece_family"):
            pieces = []
            for k in sorted(units):
                if k.startswith(r["piece_family"]):
                    recs = list(U.subs(k).values())
                    none = sum(1 for x in recs if x.get("result") == "None")
                    pieces.append({"id": k, "records": min(none, units[k].get("replicas", 1)),
                                   "want": units[k].get("replicas", 1),
                                   "found": any(x.get("result") == "Found" for x in recs),
                                   "retired": U.retired(units[k]) and not U.done(units[k])})
            row.update(kind="pieces", family=r["piece_family"], pieces=pieces, want=len(pieces),
                       have=sum(1 for p in pieces if p["records"] >= p["want"]),
                       refuted=any(p["found"] for p in pieces), retired=sum(p["retired"] and not p["found"] for p in pieces))
        row["inside_confirmed"] = row["inside"].lower().startswith("confirmed")
        row.update(rung=rung(r, row), importance=r.get("importance") if r.get("importance") in (1, 2, 3, 4) else 4,
                   novelty_confirmed=bool(r.get("novelty_confirmed")),
                   note=str(r.get("accepted") or r.get("reviewed") or r.get("withdrawn") or ""))
        row["credits"] = credits(r, units, names)
        out.append(row)
    return out


ROLE = {"answer-reproduce": "tried a reproduction", "answer-piece": "searched a piece",
        "answer-attempt": "attempted an answer", "answer-impact": "assessed the impact",
        "ask-generate": "asked the question", "ask-research": "researched prior work",
        "ask-adversary": "challenged it", "ask-judge": "judged it", "ask-verify": "checked the literature",
        "answer-check": "checked a step of an outside claim", "answer-formalize": "worked on a Lean proof of a step",
        "ask-legibility": "explained a step", "answer-legibility": "explained a step"}


def credits(r, units, names):
    """Who has an accepted record on a claim's units, and for what (ANNOUNCEMENTS.md, "Credit"). The units are the
    claim's "unit", every unit of its "piece_family", and any listed under "also_units" (for example a literature
    check several claims depend on). One entry per GitHub handle, with a count per role; an inconclusive record is
    credited too, as on the leaderboard. A handle's display name comes from CONTRIBUTORS.json, if they added one."""
    ids = [k for k in units if k == r.get("unit") or k in (r.get("also_units") or [])
           or (r.get("piece_family") and k.startswith(r["piece_family"]))]
    people = {}
    for uid in sorted(ids):
        for h, rec in U.subs(uid).items():
            role = ROLE.get(units[uid]["type"], "contributed a record")
            if units[uid]["type"] == "answer-reproduce" and rec.get("result") in ("Confirms", "Refutes"):
                role = "reproduced it" if rec["result"] == "Confirms" else "refuted it"
            if not U.conclusive(rec):
                role += " (inconclusive)"
            if rec.get("maintainer_trial"):
                role += " (maintainer trial)"
            p = people.setdefault(h, {"handle": h, "name": names.get(h, ""), "roles": {}, "conclusive": 0})
            p["roles"][role] = p["roles"].get(role, 0) + 1
            p["conclusive"] += U.conclusive(rec)
    out = sorted(people.values(), key=lambda p: (-p["conclusive"], -sum(p["roles"].values()), p["handle"].lower()))
    for p in out:
        p["roles"] = [{"role": k, "n": n} for k, n in sorted(p["roles"].items(), key=lambda kv: (-kv[1], kv[0]))]
    return out


def display_names():
    """CONTRIBUTORS.json at the repository root: {"github-handle": "Name as it should appear"}. Optional; a
    contributor adds their own line by pull request. Without one, credit is by handle."""
    path = os.path.join(U.ROOT, "CONTRIBUTORS.json")
    if not os.path.exists(path):
        return {}
    return {str(k): " ".join(str(v).split())[:80] for k, v in json.load(open(path)).items() if isinstance(v, str)}


def credit_line(row):
    """One sentence naming everyone with a record on a claim, for an announcement or an acknowledgement."""
    if not row["credits"]:
        return "No contributor record yet."
    parts = []
    for p in row["credits"]:
        who = (p["name"] + " (@" + p["handle"] + ")") if p["name"] else "@" + p["handle"]
        parts.append(who + ": " + ", ".join(x["role"] + (" x" + str(x["n"]) if x["n"] > 1 else "") for x in p["roles"]))
    return "; ".join(parts) + "."


RUNGS = ("Lead, not confirmed", "Confirmed inside the project", "Reproduced outside",
         "Reviewed by experts", "Accepted")


def rung(r, row):
    """Where a claim stands on the verification ladder (ANNOUNCEMENTS.md): 0 lead, 1 confirmed inside the project,
    2 reproduced outside, 3 reviewed by experts, 4 accepted; -1 withdrawn. Rungs 0 to 2 are computed from the
    records. Rungs 3 and 4 need a maintainer to write who reviewed it ("reviewed") or where it was published
    ("accepted") into answer/results.json, and rung 2 also needs "literature_checked": true. A refuting outside
    record, or a "withdrawn" reason, overrides everything."""
    if row["refuted"] or r.get("withdrawn"):
        return -1
    if r.get("accepted"):
        return 4
    if r.get("reviewed"):
        return 3
    inside = row["inside"].lower().startswith("confirmed")
    outside = row["want"] > 0 and row["have"] >= row["want"]
    if outside and r.get("literature_checked") and (inside or row["kind"] == "pieces"):
        return 2
    return 1 if inside else 0


def tracker(rows):
    """The counter: one number per rung, never a single 'solved' total."""
    counts = [sum(1 for x in rows if x["rung"] == k) for k in range(5)]
    return {"rungs": [{"rung": k, "name": RUNGS[k], "n": counts[k]} for k in range(5)],
            "withdrawn": sum(1 for x in rows if x["rung"] < 0), "total": len(rows)}


def main():
    units = U.load_all()
    if "--credits" in sys.argv:      # the credit sentence per claim, for announcements and acknowledgements
        for row in results(units):
            print(row["claim"].split(". ")[0] + "\n  " + credit_line(row) + "\n")
        return
    if "--endorsements" in sys.argv:     # check ledger/endorsements.json and show each one as the site will
        try:
            endorsed = endorsements(strict=True)
        except ValueError as err:
            sys.exit("REFUSED: %s" % err)
        for q, recs in endorsed.items():
            print("%s: %s" % (q, endorsed_by(recs)))
            for r in recs:
                print("  %s%s, %s: \u201c%s\u201d" % (r.get("name", "an expert, not named"),
                                                     ", " + r["role"] if r.get("role") else "", r["date"], r["agreement"]))
        print("%d endorsed question%s" % (len(endorsed), "" if len(endorsed) == 1 else "s"))
        return
    if "--legibility" in sys.argv:     # check ledger/legibility.json and list admitted questions still without one
        try:
            plain = legibility(strict=True)
        except ValueError as err:
            sys.exit("REFUSED: %s" % err)
        admitted = [r["id"] for r in ledger_rows() if r["status"] in ENDORSABLE]
        missing = [q for q in admitted if q not in plain]
        for q in missing:
            print("no plain explanation yet: %s" % q)
        print("%d of %d admitted questions have a plain explanation" % (len(admitted) - len(missing), len(admitted)))
        sys.exit(1 if missing else 0)
    if "--problem-legibility" in sys.argv:     # check problems/legibility.json and list open problems without one
        import problems as P
        try:
            plain = problem_legibility(strict=True)
        except ValueError as err:
            sys.exit("REFUSED: %s" % err)
        opened = [k for k, p in P.load(U.ROOT).items() if p.get("status", "open") == "open"]
        missing = [q for q in opened if q not in plain]
        for q in missing:
            print("no plain explanation yet: %s" % q)
        print("%d of %d open problems have a plain explanation" % (len(opened) - len(missing), len(opened)))
        sys.exit(1 if missing else 0)
    led = ledger_rows()
    ledger_field = {r["id"]: r["field"] for r in led}
    maint = maintainers()

    people, days, by_type, open_by_field, models = {}, {}, {}, {}, {}
    total_records = 0
    for uid, u in units.items():
        t = by_type.setdefault(u["type"], {"type": u["type"], "area": U.area(uid), "units": 0, "done": 0, "retired": 0})
        t["units"] += 1
        fin = U.done(u)
        t["done"] += fin
        t["retired"] += not fin and U.retired(u)     # kept on record, not done, and not open
        if not fin and not U.retired(u) and not u.get("maintainers_only"):
            f = unit_field(u, ledger_field)
            o = open_by_field.setdefault(f, {"field": f, "ask": 0, "answer": 0, "frontier": 0})
            o[U.area(uid)] += 1
            o["frontier"] += bool(u.get("frontier"))
        for h, rec in U.subs(uid).items():
            total_records += 1
            p = people.setdefault(h, {"handle": h, "records": 0, "conclusive": 0, "ask": 0, "answer": 0,
                                      "units": 0, "last": "", "maintainer": h in maint, "trial": 0})
            p["records"] += 1
            p["trial"] += bool(rec.get("maintainer_trial"))
            p["conclusive"] += U.conclusive(rec)
            p[U.area(uid)] += 1
            p["units"] += 1
            day = str(rec.get("finished", ""))[:10]
            # The model tracker. The name is whatever the contributor wrote in the record's "model" field: their
            # own report, not verified. Names are compared case-insensitively and otherwise left as written.
            name = " ".join(str(rec.get("model", "")).split())[:60] or "not stated"
            m = models.setdefault(name.lower(), {"model": name, "records": 0, "conclusive": 0, "ask": 0,
                                                 "answer": 0, "handles": set(), "last": ""})
            m["records"] += 1
            m["conclusive"] += U.conclusive(rec)
            m[U.area(uid)] += 1
            m["handles"].add(h)
            if re.match(r"^\d{4}-\d{2}-\d{2}$", day):
                m["last"] = max(m["last"], day)
                p["last"] = max(p["last"], day)
                days[day] = days.get(day, 0) + 1
    board = sorted(people.values(), key=lambda p: (-p["conclusive"], -p["records"], p["handle"].lower()))

    # Every candidate question tried: the founding pipeline's ledger entries (ledger/INDEX.md, to 2026-10-30, and any
    # entry a judge appends since) and the crowd pipeline's candidates that have no entry yet (ask/). A candidate is
    # still standing until a verdict rejects it; "checking" counts those with no verdict yet.
    now = datetime.datetime.now(datetime.timezone.utc)
    tried_rows = led + pipeline_rows(units, ledger_matcher(led), now.date().isoformat())
    by_field = {f: {"field": f, "Validated": 0, "Provisional": 0, "checking": 0, "Rejected": 0, "other": 0}
                for f in FIELDS}
    timeline = {}
    totals = {"tried": len(tried_rows), "Validated": 0, "Provisional": 0, "checking": 0, "Rejected": 0}
    for r in tried_rows:
        key = r["status"] if r["status"] in ("Validated", "Provisional", "checking", "Rejected") else "other"
        by_field[r["field"]][key] += 1
        if key != "other":
            totals[key] += 1
        d = timeline.setdefault(r["date"], {"date": r["date"], "tried": 0, "surviving": 0})
        d["tried"] += 1
        d["surviving"] += key in ("Validated", "Provisional", "checking")
    totals["standing"] = totals["Validated"] + totals["Provisional"] + totals["checking"]
    # An expert's endorsement is an optional mark on a question, not a stage: it changes no status above and is
    # counted on its own (ledger/endorsements.json).
    totals["endorsed"] = len(endorsements())
    # One point per day up to the data date, so the chart runs to today and stays flat on days nothing changed.
    if timeline:
        day = datetime.date.fromisoformat(min(timeline))
        last = max(datetime.date.fromisoformat(max(timeline)), now.date())
        while day <= last:
            timeline.setdefault(day.isoformat(), {"date": day.isoformat(), "tried": 0, "surviving": 0})
            day += datetime.timedelta(days=1)

    problems_path = os.path.join(U.ROOT, "answer", "open-problems.json")
    res = results(units)
    data = {
        "generated": now.strftime("%Y-%m-%d %H:%M UTC"),
        "units": {"total": len(units), "done": sum(t["done"] for t in by_type.values()),
                  "retired": sum(t["retired"] for t in by_type.values()),
                  "by_type": sorted(by_type.values(), key=lambda t: (t["area"], t["type"]))},
        "records": {"total": total_records, "by_day": [{"date": d, "n": n} for d, n in sorted(days.items())]},
        "contributors": board,
        "trial": dict({k: T.load(U.ROOT).get(k) for k in ("handles", "until")},
                      records=sum(p["trial"] for p in board)),
        "models": [dict({k: v for k, v in m.items() if k != "handles"}, contributors=len(m["handles"]))
                   for m in sorted(models.values(), key=lambda m: (-m["records"], m["model"].lower()))],
        "results": res,
        "tracker": tracker(res),
        "open_by_field": sorted(open_by_field.values(), key=lambda o: (-(o["ask"] + o["answer"]), o["field"])),
        "ledger": {"totals": totals, "by_field": [by_field[f] for f in FIELDS if sum(
            v for k, v in by_field[f].items() if k != "field")], "by_day": [timeline[d] for d in sorted(timeline)]},
        "open_problems": json.load(open(problems_path)) if os.path.exists(problems_path) else [],
        # What a unit typically costs in tokens, self-reported in each record (verify/costs.py).
        "costs": {"min_handles": C.MIN_HANDLES, "rows": C.table(units)},
    }
    print("// Generated by verify/site_data.py from the records in this repository. Do not edit by hand.")
    print("window.SWARM_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";")


if __name__ == "__main__":
    main()
