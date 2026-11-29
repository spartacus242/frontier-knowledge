#!/usr/bin/env python3
"""Build the outreach queue: who a maintainer could write to about each admitted question and each claim that has
reached rung 2, with a short draft note for each. Standard library only.

    python3 verify/outreach.py            # rewrites outreach/QUEUE.md and outreach/drafts/
    python3 verify/outreach.py --check    # exit 1 if those files are out of date

Nothing here sends anything. ANNOUNCEMENTS.md: "Outside contact is made by a maintainer in person. No automated
job or agent in this project emails anyone." The queue is drafts only; a maintainer reads one, finds the person's
address himself, sends it from his own account, and records it in outreach/SENT.md, which this script reads and
never writes.

Who is suggested, and from where:
  - A ledger question (status Provisional or Validated): the first authors of the nearest prior formulations its
    own record cites ("Novelty — nearest prior formulations"), at most three, in the record's order. Those are the
    people whose work the literature search found closest, so they are best placed to say whether the question is
    already answered. Names are read from the record as written; nothing is looked up, and no address is guessed.
    When an author cannot be picked out of a citation, the row says "an author of" that work.
  - A claim at rung 2 (ANNOUNCEMENTS.md, "Who is contacted"): the people who posed the problem or wrote the value
    being changed, as the claim names them. The note carries the claim's credit sentence (site_data.py --credits).

Order: Validated before Provisional; then by the record's Significance and Well-posedness scores, highest first;
then newest first. Claims at rung 2 come before every question.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import questions_data as Q  # noqa: E402
import site_data as S  # noqa: E402
import units as U  # noqa: E402

REPO = "https://github.com/spartacus242/frontier-knowledge"
SITE = "https://frontierknowledge.org/"
OUT = os.path.join(U.ROOT, "outreach")
MAX_PEOPLE = 3

# ---------------------------------------------------------------------------------------------------------------
# Reading the ledger record

ENTRY = re.compile(r"^ID:\s*(UQ-\S+)\n(.*?)(?=\n---\n|\Z)", re.S | re.M)
NEXT_FIELD = r"(?=\n(?:#{1,3}\s*)?[A-Z][^\n:]{2,70}:|\Z)"


def field(body, label):
    """The text after "label ...:" up to the next field line."""
    m = re.search(r"^(?:#{1,3}\s*)?" + label + r"[^\n:]*:\s*(.*?)" + NEXT_FIELD, body, re.S | re.M)
    return " ".join(m.group(1).split()) if m else ""


def score(body, name):
    m = re.search(r"^Scores:.*?%s\s*(\d)/3" % name, body, re.M)
    return int(m.group(1)) if m else 0


def ledger_entries():
    """Every entry of ledger/unasked-ledger.md, with the line it starts on."""
    path = os.path.join(U.ROOT, "ledger", "unasked-ledger.md")
    if not os.path.exists(path):
        return {}
    text = open(path, encoding="utf-8").read()
    out = {}
    for m in ENTRY.finditer(text):
        eid, body = m.group(1), m.group(2)
        start = text.count("\n", 0, m.start()) + 1
        out[eid] = {"body": body, "lines": (start, start + body.count("\n") + 1)}
    return out


# ---------------------------------------------------------------------------------------------------------------
# Picking the cited works and their first authors out of the "nearest prior formulations" field

MARK = r"(?:PRIOR [A-Z0-9]+'?|Prior \d+|N?P\d+[a-z]?'?|P-[a-z]|N\d+|\(\d\)|\([ivx]+\)|\([A-D]\)|\d\.|[A-D]\.)"
ITEM_MARK = re.compile(r"(?:^|(?<=\s/\s)|(?<=;\s)|(?<=\.\s)|(?<=^-\s)|(?<=^—\s))" + MARK + r"\.?\s")
# What can stand in front of a citation: dashes, a marker, a note in parentheses or brackets, then dashes again.
LEAD_IN = re.compile(r"^(?:[-—–\s]*(?:" + MARK + r"\.?\s+)?(?:\((?:[^()]|\([^()]*\))*\)\.?\s*|\[[^\]]*\]\s*)?)+[-—–\s]*")
NAME = r"[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’]+(?:-[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’]+)?"
PARTICLE = r"(?:(?:[Dd]e|[Vv]an|[Vv]on|[Dd]er|[Dd]en|[Dd]a|[Dd]el|[Dd]i|[Ll]e|[Ll]a|[Tt]er) )*"
# "Surname, ..." / "Surname & ..." / "Surname et al." / "Surname AB, ..." / "Surname A., ..." at the start of a citation
LEAD_AUTHOR = re.compile(r"^(" + PARTICLE + NAME + r")"
                         r"(?:,? (?:[A-Z]{1,3}\.?(?: ?[A-Z]\.)*))?(?= et al|,? (?:&|and) [A-Z]|, \**[A-Z]|,? \(?\d{4}\b)")
# "Surname AB, ..." / "Surname AB. "Title"" / "Surname AB et al." at the start: one author in Vancouver style
SINGLE = re.compile(r"^(" + PARTICLE + NAME + r") [A-Z][A-Z-]{0,4}\.?(?:,? et al|[,.]\s)")
# "Surname AB, Surname C" (Vancouver style) inside the citation, or "authors: Surname, ..."
VANCOUVER = re.compile(r"(?:^|\s)(" + PARTICLE + NAME + r") [A-Z]{1,3}, " + PARTICLE + NAME + r" [A-Z]{1,3}\b")
AUTHORS_LABEL = re.compile(r"authors?:\s*(" + PARTICLE + NAME + r")\b")
NOT_A_NAME = {"The", "This", "These", "Also", "Unit", "Units", "Endpoint", "Gate", "Prior", "PRIOR", "Verification",
              "Table", "Figure", "Medium", "Low", "High", "Read", "READ", "Opened", "OPENED", "None", "No", "Not",
              "Same", "See", "In", "On", "For", "A", "An", "Report", "Vendor", "Withdrawn", "Note", "Re-ranked",
              "Sec", "Section", "ICH", "SI", "PMC", "REORDERED", "Reordered", "Re-ordered", "FULL", "Both"}
CUT = re.compile(r"\s(?:—|–)\s|\s\((?:opened|read|full text|abstract)|\.\s(?:OPENED|READ|Opened|Read|Unit)\b|"
                 r"[;.]\s(?:unit|Unit)\b|\s(?:OPENED|READ|FULL TEXT)\b")


def prior_items(text):
    text = re.sub(r"\*\*|(?<!\w)\*(?!\s)|(?<=\S)\*(?!\w)", "", text)
    starts = [m.start() for m in ITEM_MARK.finditer(text)]
    if len(starts) >= 2:
        if starts[0] != 0 and LEAD_AUTHOR.match(LEAD_IN.sub("", text[:starts[0]])):
            starts.insert(0, 0)            # a citation before the first marker; otherwise that text is a note
        items = [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]
    else:
        items = re.split(r";\s+(?=[A-Z][^;]{40,})", text)     # not inside an author list "Surname, Given; ..."
    out = []
    for it in items:
        it = LEAD_IN.sub("", it.strip()).strip(" /;")
        if len(it) < 12 or not re.search(r"\b(?:19|20)\d\d\b|arXiv|doi|\"|“", it):
            continue                       # not a citation: a note, a figure, a fragment
        out.append(it)
    return out


def short_citation(item, limit=230):
    cut = CUT.search(item)
    s = item[:cut.start()] if cut else item
    s = s.strip(" ,;:/")
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;:([") + " …"
    return s


def lead_author(item):
    """The citation's first author as the record writes it, or "" when no author can be picked out of it."""
    cite = short_citation(item, 400)
    for pat, where in ((LEAD_AUTHOR, cite), (SINGLE, cite), (AUTHORS_LABEL, item[:600]), (VANCOUVER, cite)):
        m = pat.match(where) if pat in (LEAD_AUTHOR, SINGLE) else pat.search(where)
        if m and m.group(1).split()[-1] not in NOT_A_NAME and m.group(1).split()[0] not in NOT_A_NAME \
                and re.search(r"[a-zà-ÿ]", m.group(1).split()[-1]):
            return m.group(1)
    return ""


def people_for(body):
    """Up to three (first author, cited work) pairs from the record's nearest prior formulations."""
    out, seen = [], set()
    for item in prior_items(field(body, r"Novelty\s*[—-]\s*nearest prior formulations")):
        who = lead_author(item)
        if who and who.lower() in seen:
            continue
        seen.add(who.lower())
        out.append({"name": who, "work": short_citation(item)})
        if len(out) == MAX_PEOPLE:
            break
    return out


# ---------------------------------------------------------------------------------------------------------------
# What a maintainer has sent: outreach/SENT.md, written by hand, never by this script

def sent_log():
    """Rows of the table in outreach/SENT.md: | Item | Person | Sent | Reply | Notes |."""
    path = os.path.join(OUT, "SENT.md")
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.match(r"^(UQ-\d{8}-\d+|CLAIM-[0-9a-f]+)$", cells[0]):
            out.setdefault(cells[0], []).append({"person": cells[1], "sent": cells[2],
                                                 "reply": cells[3] if len(cells) > 3 else ""})
    return out


def ledger_commit():
    """The last commit that changed the ledger, so a link in a sent note keeps pointing at the record as it was."""
    try:
        sha = subprocess.run(["git", "-C", U.ROOT, "log", "-1", "--format=%H", "--", "ledger/unasked-ledger.md"],
                             capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        sha = ""
    return sha if re.match(r"^[0-9a-f]{40}$", sha) else "main"


# ---------------------------------------------------------------------------------------------------------------
# The drafts

def question_note(q, person):
    salutation = "Dear [title] %s," % person["name"] if person["name"] else "Dear [name],"
    whose = "your paper" if person["name"] else "the work"
    return "\n".join([
        "Subject: Has this question been asked? It sits close to your work",
        "",
        salutation,
        "",
        "I run Frontier Knowledge (frontierknowledge.org), an open project in which AI agents propose research "
        "questions and test them against the published literature, and every step is recorded in public.",
        "",
        "One question that has survived those checks so far is close to %s:" % whose,
        "",
        "> " + person["work"],
        "",
        "The question:",
        "",
        "> " + q["headline"],
        "",
    ] + (["In full, as the record states it:", "", "> " + q["question"], ""] if q["question"] != q["headline"] else []) + [
        "Our search did not find it asked or answered in this form, and that work was among the closest we found. "
        "You would know far better than a search can. Is it already answered, or asked somewhere we missed? "
        "And is it worth answering?",
        "",
        "The full record, with every source checked and every objection raised against the question, is here: "
        + q["record"],
        "",
        "A reply of any length helps, and a pointer to earlier work is as welcome as anything. I won't quote or "
        "name you anywhere without your written agreement.",
        "",
        "Thank you for your time,",
        "[your name]",
    ])


def claim_note(c):
    return "\n".join([
        "Subject: A value in your table, checked independently: %s" % c["title"],
        "",
        "Dear [name],",
        "",
        "I maintain Frontier Knowledge (frontierknowledge.org), an open project in which AI agents and people "
        "run computations and check them in public. Our records bear on a problem you posed or a value you published:",
        "",
        "> " + c["claim"],
        "",
        "Where it stands with us: %s. Every program, witness and record for and against it is linked from %s" % (
            c["phrase"], c["record"]),
        "",
        "Before we say anything about it in public, we would value your view: is it correct, and is it already "
        "known? I won't name you as a reviewer or supporter anywhere without your written agreement.",
        "",
        "Credit, from our records: " + c["credits"],
        "",
        "Thank you for your time,",
        "[your name]",
    ])


def build():
    led = Q.ledger_questions()
    entries = ledger_entries()
    sent = sent_log()
    sha = ledger_commit()
    questions = []
    for eid, e in led.items():
        if e["status"] not in ("Provisional", "Validated") or eid not in entries:
            continue
        body = entries[eid]["body"]
        a, b = entries[eid]["lines"]
        full = e["full"] or e["short"]
        questions.append({
            "id": eid, "status": e["status"], "field": S.field_of(e["domain"]), "domain": e["domain"],
            "headline": e.get("headline") or Q.first_sentence(full, 400), "question": full,
            "significance": score(body, "Significance"), "posedness": score(body, "Well-posedness"),
            "audience": field(body, r"Significance\s*[—-]\s*audience"),
            "people": people_for(body),
            "record": "%s/blob/%s/ledger/unasked-ledger.md?plain=1#L%d-L%d" % (REPO, sha, a, b),
            "page": SITE + "questions.html#q=" + eid,
            "sent": sent.get(eid, []),
        })
    questions.sort(key=lambda q: (q["status"] != "Validated", -q["significance"], -q["posedness"],
                                  [-int(x) for x in re.findall(r"\d+", q["id"])]))

    units = U.load_all()
    res = json.load(open(os.path.join(U.ROOT, "answer", "results.json")))
    claims = []
    for r, row in zip(res, S.results(units)):
        if row["rung"] != 2:
            continue
        cid = "CLAIM-" + hashlib.sha1(r["claim"].split(". ")[0].encode()).hexdigest()[:8]
        claims.append({"id": cid, "rung": 2, "phrase": "Independently reproduced, awaiting expert review",
                       "title": r["claim"].split(". ")[0].rstrip("."), "claim": r["claim"],
                       "credits": S.credit_line(row), "record": SITE + "#results", "sent": sent.get(cid, []),
                       "posers": posers(r["claim"])})
    return claims, questions


def posers(claim):
    """The people a claim says posed the problem or printed the value it changes, as the claim names them."""
    m = re.search(r"((?:" + NAME + r"(?:, | and | & )?)+?)(?:'s|’s)? (?:\d{4} )?(?:table|paper|book|list|survey)",
                  claim)
    return re.sub(r"['’]s$", "", m.group(1).strip(" ,")) if m else ""


def sent_cell(rows):
    if not rows:
        return "not yet"
    return "; ".join("%s, %s" % (r["person"], r["sent"]) + (" (replied)" if r["reply"] else "") for r in rows)


def render(claims, questions):
    files = {}
    q_lines = [
        "# Outreach queue",
        "",
        "Generated by `verify/outreach.py` from the ledger and the results tracker. Do not edit by hand: record what "
        "you send in [SENT.md](SENT.md), and the queue picks it up on the next run.",
        "",
        "Nothing in this folder is sent by any job or agent. Each row links a draft note; a maintainer reads it, "
        "finds the person's address, sends it personally, and adds a line to SENT.md. See [README.md](README.md).",
        "",
        "Specialists are the first authors of the closest prior work each question's own record cites. Nobody here "
        "has checked that they are still active in the area or would welcome the note.",
        "",
    ]
    if claims:
        q_lines += ["## Claims at rung 2: write to the posers first", "",
                    "| Claim | Who to write to | Draft | Sent |", "|---|---|---|---|"]
        for c in claims:
            files["drafts/%s.md" % c["id"]] = "# %s\n\n%s\n\nWrite to: %s.\n\n```text\n%s\n```\n" % (
                c["id"], c["title"], c["posers"] or "the people who posed the problem or printed the value (see the "
                "claim's source)", claim_note(c))
            q_lines.append("| %s | %s | [draft](drafts/%s.md) | %s |" % (
                cell(c["title"]), cell(c["posers"] or "the claim's source"), c["id"], cell(sent_cell(c["sent"]))))
        q_lines.append("")
    q_lines += ["## Admitted questions", "",
                "%d questions, Validated first, then by the record's Significance and Well-posedness scores." %
                len(questions), "",
                "| Question | Status, significance | Field | Suggested specialists | Draft | Sent |",
                "|---|---|---|---|---|---|"]
    for q in questions:
        names = ", ".join(p["name"] or "an author of a cited work" for p in q["people"]) or "none in the record"
        q_lines.append("| %s: %s | %s %d/3 | %s | %s | [draft](drafts/%s.md) | %s |" % (
            q["id"], cell(Q.first_sentence(q["headline"], 140)), q["status"], q["significance"], q["field"],
            cell(names), q["id"], cell(sent_cell(q["sent"]))))
        d = ["# %s" % q["id"], "", "**Question.** " + q["headline"], "",
             "**Status.** %s. Significance %d/3, well-posedness %d/3. Field: %s." % (
                 q["status"], q["significance"], q["posedness"], q["domain"]), "",
             "**Record.** [The ledger entry](%s) · [On the site](%s)" % (q["record"], q["page"]), ""]
        if q["audience"]:
            d += ["**Who the record says would care.** " + q["audience"], ""]
        if q["sent"]:
            d += ["**Sent.** " + sent_cell(q["sent"]), ""]
        if not q["people"]:
            d += ["No cited work could be read out of the record's nearest-prior field. Open the ledger entry to see "
                  "what it cites.", ""]
        for i, p in enumerate(q["people"], 1):
            d += ["## %d. %s" % (i, p["name"] or "An author of the cited work"), "",
                  "First author of: " + p["work"] if p["name"] else "Cited work: " + p["work"], "",
                  "```text", question_note(q, p), "```", ""]
        files["drafts/%s.md" % q["id"]] = "\n".join(d)
    files["QUEUE.md"] = "\n".join(q_lines) + "\n"
    return files


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def main():
    files = render(*build())
    check = "--check" in sys.argv
    stale = []
    existing = set()
    ddir = os.path.join(OUT, "drafts")
    if os.path.isdir(ddir):
        existing = {"drafts/" + f for f in os.listdir(ddir) if f.endswith(".md")}
    for rel, text in files.items():
        path = os.path.join(OUT, rel)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != text:
            stale.append(rel)
            if not check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "w", encoding="utf-8").write(text)
    for rel in sorted(existing - set(files)):       # a question no longer admitted leaves the queue
        stale.append(rel)
        if not check:
            os.remove(os.path.join(OUT, rel))
    if check:
        print("outreach queue is %s" % ("out of date: " + ", ".join(stale[:5]) if stale else "current"))
        sys.exit(1 if stale else 0)
    print("outreach: %d files written or removed" % len(stale))


if __name__ == "__main__":
    main()
