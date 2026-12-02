#!/usr/bin/env python3
"""Build site/feed.xml: an Atom feed of questions the ledger admits and of claims as they move on the ladder.
Standard library only.

    python3 verify/feed.py > site/feed.xml

The feed is a machine-readable copy of two things the site already shows, so that experts and aggregators can
follow the project without anyone emailing them:

  - every ledger question with status Provisional or Validated (the "New question" rows of questions.html), one
    entry per question and status, dated by the entry's own date. A question promoted from Provisional to
    Validated gets a second entry, because its id carries the status. A question an expert has endorsed
    (ledger/endorsements.json, an optional mark, not a stage) gets one more, dated by the first endorsement and
    quoting the expert's agreement, with their name only where they agreed to be named;
  - every claim in answer/results.json at its current rung of the ladder in ANNOUNCEMENTS.md, one entry per claim
    and rung. A claim that moves up (or is withdrawn) gets a new entry; the old one drops out of the feed.

Wording follows ANNOUNCEMENTS.md, "What is never announced before outside review". A claim's entry is titled with
the ladder's own words for its rung, and below rung 3 its text never carries "new", "first", "previously unknown",
"solved", "proved" or "breakthrough"; a claim sentence that cannot be cleaned of them is replaced by a neutral
title. feed_text_ok() is the check, and the build stops if an entry would break it. Like the results tracker,
the feed reports status; it is not an announcement.

Dates: a question's entry uses the entry's Date line (or the date in its id). A claim's entry uses its optional
"since" key in answer/results.json (YYYY-MM-DD, set by the maintainer who moves it to rung 3 or 4), else the
newest record on its units, else the day the results tracker started. The feed's own "updated" is the newest
entry date, so a build that changes nothing changes nothing.
"""
import hashlib
import json
import os
import re
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import questions_data as Q  # noqa: E402
import site_data as S  # noqa: E402
import units as U  # noqa: E402

SITE = "https://frontierknowledge.org/"
REPO = "https://github.com/spartacus242/frontier-knowledge"
TRACKER_START = "2026-11-25"          # the day answer/results.json and the ladder began (git history)
MAX_ENTRIES = 200

# What the project says at each rung: the right-hand column of the table in ANNOUNCEMENTS.md.
LADDER_WORDS = ("Lead, not confirmed", "Confirmed inside the project",
                "Independently reproduced, awaiting expert review", "Reviewed by experts", "Accepted")
STATUS_WORDS = {
    "Provisional": "Provisional: it has survived the project's novelty search and adversarial checks so far, and is "
                   "not yet Validated. A Provisional question is a question, not a result.",
    "Validated": "Validated: it passed every gate in LEDGER.md, including two independent adversaries and a complete "
                 "search record. A Validated question is a well-posed question, not a result.",
    "Endorsed": "Endorsed by an expert: an optional mark, not a stage. A specialist in the field has agreed in writing "
                "that the question is well posed, open as far as they know, and worth answering. It is still a "
                "question, not a result.",
}
# ANNOUNCEMENTS.md, "What is never announced before outside review", as words a claim's entry may not use below rung 3.
NEVER_BEFORE_REVIEW = re.compile(r"\b(new|newly|first|previously unknown|solved|solves|proved|proves|proof of|"
                                 r"breakthrough|novel)\b", re.I)


def feed_text_ok(text, rung):
    """True if text may stand in a claim's feed entry at this rung."""
    return rung >= 3 or not NEVER_BEFORE_REVIEW.search(text)


def claim_title(claim, rung):
    """The claim's first sentence, with an adjectival "new" taken out below rung 3 (as in "21 new terms").
    Anything else from the never-announce list leaves a neutral title instead."""
    first = claim.split(". ")[0].strip().rstrip(".")
    if rung < 3:
        first = re.sub(r"\bnew\s+(?=[a-z0-9])", "", first)
    return first if feed_text_ok(first, rung) else "A claim on the results tracker"


def ladder_phrase(r, rung):
    if rung < 0:
        return "Withdrawn"
    if rung == 3:
        return "Reviewed by " + str(r["reviewed"]).strip()
    if rung == 4:
        return "Accepted: " + str(r["accepted"]).strip()
    return LADDER_WORDS[rung]


def day(text):
    m = re.search(r"\b(\d{4})-?(\d{2})-?(\d{2})\b", text or "")
    return "%s-%s-%s" % m.groups() if m else ""


def stamp(d):
    return d + "T00:00:00Z"


def question_entries():
    led = Q.ledger_questions()
    dates = ledger_dates()
    endorsed = S.endorsements()
    out = []
    for eid, e in led.items():
        if e["status"] not in ("Provisional", "Validated"):
            continue
        full = e["full"] or e["short"]
        headline = e.get("headline") or Q.first_sentence(full)
        field = S.field_of(e["domain"])
        summary = "%s\n\nField: %s (%s).\n\nStatus: %s" % (Q.first_sentence(full, 900), field, e["domain"],
                                                         STATUS_WORDS[e["status"]])
        out.append({
            "id": "tag:frontierknowledge.org,2026:question/%s/%s" % (eid, e["status"].lower()),
            "title": "Question (%s): %s" % (e["status"], headline),
            "link": SITE + "questions.html#q=" + eid,
            "updated": dates.get(eid) or day(eid),
            "category": field,
            "summary": summary,
        })
        recs = endorsed.get(eid)
        if recs:
            words = ["%s, %s: \u201c%s\u201d" % (", ".join(x for x in (r.get("name"), r.get("role")) if x) or
                                                  "An expert, not named here", r["date"], r["agreement"]) for r in recs]
            out.append({
                "id": "tag:frontierknowledge.org,2026:question/%s/endorsed" % eid,
                "title": "Question (%s, %s): %s" % (e["status"], S.endorsed_by(recs)[0].lower() + S.endorsed_by(recs)[1:],
                                                    headline),
                "link": SITE + "questions.html#q=" + eid,
                "updated": recs[0]["date"],
                "category": field,
                "summary": "%s\n\nField: %s (%s).\n\nStatus: %s\n\n%s" % (
                    Q.first_sentence(full, 900), field, e["domain"], STATUS_WORDS["Endorsed"], "\n\n".join(words)),
            })
    return out


def ledger_dates():
    """The Date line of each ledger entry, when the full ledger is checked out."""
    path = os.path.join(U.ROOT, "ledger", "unasked-ledger.md")
    if not os.path.exists(path):
        return {}
    text = open(path, encoding="utf-8").read()
    out = {}
    for eid, body in re.findall(r"^ID:\s*(UQ-\S+)\n(.*?)(?=\n---\n|\Z)", text, re.S | re.M):
        m = re.search(r"^Date:\s*(\d{4}-\d{2}-\d{2})", body, re.M)
        if m:
            out[eid] = m.group(1)
    return out


def claim_entries(units):
    res = json.load(open(os.path.join(U.ROOT, "answer", "results.json")))
    rows = S.results(units)
    out = []
    for r, row in zip(res, rows):
        rung = row["rung"]
        ids = [k for k in units if k == r.get("unit") or k in (r.get("also_units") or [])
               or (r.get("piece_family") and k.startswith(r["piece_family"]))]
        record_days = [day(str(rec.get("finished", ""))) for k in ids for rec in U.subs(k).values()]
        when = day(str(r.get("since", ""))) or max([d for d in record_days if d] or [TRACKER_START])
        when = max(when, TRACKER_START)
        title = claim_title(r["claim"], rung)
        phrase = ladder_phrase(r, rung)
        lines = ["Where it stands: %s." % phrase]
        if feed_text_ok(r["claim"], rung) and r["claim"].split(". ")[0].strip().rstrip(".") == title:
            lines.insert(0, "The claim: %s" % r["claim"].strip())
        if rung < 0 and r.get("withdrawn"):
            lines.append("Reason: %s" % r["withdrawn"])
        if row["want"]:
            lines.append("Outside checks: %d of %d %s." % (row["have"], row["want"],
                         "pieces searched" if row["kind"] == "pieces" else "reproductions accepted"))
        if rung < 3:
            lines.append("This is the claim's status on the results tracker, not an announcement. Nothing here is "
                         "announced as settled until people outside the project have checked it (ANNOUNCEMENTS.md).")
        summary = "\n\n".join(lines)
        for text in (title, phrase, summary):
            if not feed_text_ok(text, rung):
                raise SystemExit("feed.py: claim entry would announce before outside review: %r" % text)
        slug = hashlib.sha1(r["claim"].split(". ")[0].encode()).hexdigest()[:12]
        out.append({
            "id": "tag:frontierknowledge.org,2026:claim/%s/%s" % (slug, "withdrawn" if rung < 0 else "rung-%d" % rung),
            "title": "%s: %s" % (phrase, title),
            "link": SITE + "#results",
            "updated": when,
            "category": row["field"],
            "summary": summary,
        })
    return out


def atom(entries):
    entries = sorted(entries, key=lambda e: (e["updated"], e["id"]), reverse=True)[:MAX_ENTRIES]
    updated = entries[0]["updated"] if entries else TRACKER_START
    x = ['<?xml version="1.0" encoding="utf-8"?>',
         "<!-- Generated by verify/feed.py from the records in this repository. Do not edit by hand. -->",
         '<feed xmlns="http://www.w3.org/2005/Atom">',
         "  <title>Frontier Knowledge: admitted questions and where each claim stands</title>",
         "  <subtitle>Questions that survived the ledger's gates, and claims at their current rung of the "
         "verification ladder. Status, not announcements.</subtitle>",
         '  <link rel="self" type="application/atom+xml" href="%sfeed.xml"/>' % SITE,
         '  <link rel="alternate" type="text/html" href="%s"/>' % SITE,
         "  <id>%s</id>" % SITE,
         "  <updated>%s</updated>" % stamp(updated),
         "  <author><name>Frontier Knowledge</name><uri>%s</uri></author>" % REPO,
         "  <rights>CC BY-SA 4.0</rights>"]
    for e in entries:
        x += ["  <entry>",
              "    <id>%s</id>" % escape(e["id"]),
              "    <title>%s</title>" % escape(e["title"]),
              '    <link rel="alternate" type="text/html" href="%s"/>' % escape(e["link"], {'"': "&quot;"}),
              "    <updated>%s</updated>" % stamp(e["updated"]),
              '    <category term="%s"/>' % escape(e["category"], {'"': "&quot;"}),
              '    <summary type="text">%s</summary>' % escape(e["summary"]),
              "  </entry>"]
    x.append("</feed>")
    return "\n".join(x) + "\n"


def main():
    units = U.load_all()
    sys.stdout.write(atom(question_entries() + claim_entries(units)))


if __name__ == "__main__":
    main()
