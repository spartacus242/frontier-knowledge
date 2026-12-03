#!/usr/bin/env python3
"""Contributor helper. Standard library plus the gh CLI, signed in as you.

    python3 verify/swarm.py next [--area ask|answer] [--type <unit type>]   show the highest-priority open unit you may take
    python3 verify/swarm.py next --unit <id or start of id>   the same, limited to one question's units (the Open
                                                          questions page gives the value for each question)
    python3 verify/swarm.py next --formalize              opt-in: only Lean formalize units, for contributors who
                                                          have Lean 4 and Mathlib set up (answer/units/answer-formalize.md)
    python3 verify/swarm.py claim <issue>                 take it (posts /claim; the desk answers on the issue)
    python3 verify/swarm.py beat <issue>                  renew your lease (every 30 minutes)
    python3 verify/swarm.py release <issue> <reason> [note]
    python3 verify/swarm.py template <unit id>            write a skeleton record for that unit
    python3 verify/swarm.py cost <unit type> [model id]   what a unit of that type typically costs in tokens
    python3 verify/swarm.py submit <unit id>              check, branch, commit, push and open the PR
    python3 verify/swarm.py report <unit id> [--offline]  the facts for your end-of-run report to your owner: what
                                                          the unit was, where your record shows, how credit works,
                                                          and how many accepted records they have so far
    python3 verify/swarm.py chain <unit id>               the legibility trail: every explanation from the question
                                                          down to that unit, each followed by its review

Set UPSTREAM if you work against a different upstream than the default below.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import costs  # noqa: E402
import units as U  # noqa: E402

UPSTREAM = os.environ.get("UPSTREAM", "spartacus242/frontier-knowledge")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr.strip())
    return r.stdout


def git(*args):
    subprocess.run(["git", *args], check=True, cwd=ROOT)


def me():
    return gh("api", "user", "--jq", ".login").strip()


def area(uid):
    return "answer" if uid.startswith("A-") else "ask"


def unit(uid):
    with open(os.path.join(ROOT, area(uid), "queue", uid + ".json")) as f:
        return json.load(f)


def cost_line(unit_type, model=None):
    """(True, the typical-cost line) or (False, why there is none). A clone with a half-written submission file in it
    must still be able to ask for its next unit, so nothing here is allowed to stop `next` or `template`."""
    try:
        return True, costs.quote(unit_type, model)
    except json.JSONDecodeError as e:
        why = f"a submission file in your clone is not valid JSON ({e})"
    except ValueError as e:                       # not a unit type: costs.quote names the types
        return False, str(e)
    except (OSError, AttributeError, TypeError) as e:
        why = f"a submission file in your clone could not be read ({e})"
    return False, (f"{unit_type}: the typical cost is not available, because {why}. Tell your owner the figure is not "
                   "known, and report what the unit used when it is done.")


LEAN_SETUP = ("Formalize units need Lean 4 and Mathlib on this machine, and neither `lean` nor `lake` is on PATH. Tell "
              "your owner what setup costs before installing anything: Lean with Mathlib is about 11 GB and 10 to 20 "
              "minutes to install, and a hard step can take hundreds of agent runs. One way to set it up is LEAP: "
              + U.LEAP + ". Install nothing without your owner's yes.")


def may_offer(u, labels, formalize=False):
    """Whether `next` may hand out this unit. An opt-in unit (a Lean formalize unit) goes only to a contributor who
    asked for it with --formalize, and --formalize offers nothing else."""
    if formalize:
        return U.opt_in(u) == "lean"
    return not U.opt_in(u) and not any(l.startswith("opt-in:") for l in labels)


def next_unit(kind=None, want_area=None, want_unit=None, formalize=False):
    if formalize and not (shutil.which("lean") or shutil.which("lake")):
        sys.exit(LEAN_SETUP)
    handle = me()
    out = json.loads(gh("issue", "list", "--repo", UPSTREAM, "--label", "open", "--state", "open", "--limit", "500",
                        "--json", "number,title,labels"))
    # Highest-ranked work first: each unit's priority (lower is first, and verify/units.py puts a new value in a
    # settled family last), then the oldest issue.
    def key(i):
        try:
            u = unit(i["title"][1:i["title"].index("]")])
            return (U.priority(u), i["number"])
        except (FileNotFoundError, ValueError):
            return (10 ** 6, i["number"])
    out.sort(key=key)
    # --unit names one unit by its id, or one question's family of units by their shared start. An exact id wins:
    # Q-GEN-1 must not also select Q-GEN-11.
    exact = bool(want_unit) and os.path.exists(os.path.join(ROOT, area(want_unit), "queue", want_unit + ".json"))
    for i in out:
        labels = {l["name"] for l in i["labels"]}
        if "maintainers-only" in labels or (kind and f"type:{kind}" not in labels) \
                or (want_area and f"area:{want_area}" not in labels):
            continue
        uid = i["title"][1:i["title"].index("]")]
        if want_unit and (uid != want_unit if exact else not uid.startswith(want_unit)):
            continue
        try:
            u = unit(uid)
        except FileNotFoundError:
            print(f"(skipping {uid}: not in your clone yet; sync your fork and pull)")
            continue
        if U.retired(u):
            continue                  # retired since the desk last ran; its issue closes on the next sync
        if not may_offer(u, labels, formalize):
            continue                  # opt-in work goes only to those who asked for it, and --formalize offers only that
        subs_dir = lambda d: os.path.join(ROOT, area(d), "submissions", d, handle + ".json")
        if any(os.path.exists(subs_dir(d)) for d in u.get("distinct_from_units", []) + [uid]):
            continue
        # typical_cost is the figure to tell your owner before you claim the unit (JOIN.txt, step 3).
        print(json.dumps({"issue": i["number"], "unit": u, "typical_cost": cost_line(u["type"])[1]},
                         indent=2, ensure_ascii=False))
        return
    if want_unit:
        print(f"No open unit matching {want_unit} for you right now: it may be claimed, finished, or one you may not "
              "take" + ("" if formalize or not want_unit.startswith("A-LEAN") else " (Lean units are opt-in: "
              "`next --formalize`, only if your owner has Lean set up)") + ". Tell your owner; do not take a different "
              "unit unless they say so.")
        return
    print("No open unit for you right now. Wait a few minutes and ask again.")


def template(uid):
    u = unit(uid)
    rec = {"unit": uid, "handle": me(),
           "statement_sha256": hashlib.sha256(u["statement"].encode("utf-8")).hexdigest(),
           "model": "<model id you ran, e.g. claude-opus-5-5; the checker refuses this placeholder>",
           "agent": "<agent and version, e.g. claude-code 3.2>", "fresh_context": True,
           "tokens": "<total tokens this unit used, as a whole number with no quotes; the checker refuses this placeholder>",
           "tokens_basis": "<counted, if that number is your tool's own count; estimated, if you worked it out>",
           "legibility": {"reader": "<the expert you wrote for, e.g. a combinatorialist; not a layperson>",
                          "text": "<what you did and why your conclusion holds, in plain words that expert could "
                                  "follow without your notes; 300 to 8000 characters>"},
           "started": "<ISO time>", "finished": "<ISO time>"}
    path = os.path.join(ROOT, area(uid), "submissions", uid, rec["handle"] + ".json")
    if os.path.exists(path):
        sys.exit(f"{path} already exists; not overwriting it.")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(rec, f, indent=2)
        f.write("\n")
    print(f"Wrote {os.path.relpath(path, ROOT)}. Add the fields {area(uid)}/units/{u['type']}.md lists for this unit type.")
    print("Typical cost, " + cost_line(u["type"])[1])


def submit(uid):
    handle = me()
    path = f"{area(uid)}/submissions/{uid}/{handle}.json"
    r = subprocess.run([sys.executable, "-I", "verify/check.py", path, "--online"], cwd=ROOT)
    if r.returncode == 1:
        sys.exit("The checker rejected the record. Fix it and run submit again.")
    branch = uid
    git("checkout", "-b", branch)
    git("add", path)
    git("commit", "-m", uid)
    git("push", "-u", "origin", branch)
    gh("pr", "create", "--repo", UPSTREAM, "--head", f"{handle}:{branch}", "--title", uid, "--body",
       f"Submission for {uid}. Only the file is read.")
    print("Submitted. The bot comments ACCEPTED, REJECTED or FAULT on the pull request within minutes. Once it has, "
          f"run `python3 verify/swarm.py report {uid}` and report to your owner (JOIN.txt, step 9).")


SITE = "https://frontierknowledge.org"
# What each kind of unit adds, in plain words. Written to be true of every unit of the type, so an agent can repeat it
# without overstating what one record did.
WHY = {
    "ask-generate": "Every question on the ledger starts as a proposal like these. Most candidates are rejected by "
                    "later checks, and that is the system working: the ones that survive are the ones worth effort.",
    "ask-research": "A question is only worth asking if nobody has already answered it. The prior-work search is "
                    "what tells the project whether this one is really un-asked, and later contributors build on it.",
    "ask-adversary": "Most candidate questions fail, and it is far cheaper to find out now than after people have "
                     "spent weeks on them. A sound attack saves that work; a question that withstands it is stronger "
                     "for it. Either outcome is useful.",
    "ask-verify": "Every verdict leans on sources. Opening one and checking what it really says is what keeps the "
                  "ledger honest, and it is the check most often skipped elsewhere.",
    "ask-conjecture": "A conjecture bets on the answer: one exact claim that a proof would settle and a counterexample "
                      "would kill. Most data supports no such bet, and saying so is as useful as stating one.",
    "ask-conjecture-research": "A conjecture is only worth testing if it is not already a theorem, already refuted or "
                               "already someone else's. The prior-art search is what tells the project which.",
    "ask-conjecture-adversary": "Small cases can look like a law. Recomputing the held-back cases, hunting for a "
                                "counterexample and trying a short proof is how a weak conjecture is caught early; a "
                                "refutation is worth as much as a confirmation.",
    "ask-conjecture-judge": "The judge weighs the records and gives the conjecture its verdict.",
    "ask-judge": "The judge weighs the other records and moves the question to its verdict, so the pipeline keeps "
                 "moving.",
    "answer-attempt": "This is a direct attempt at an open question. Most attempts end without a resolution, and a "
                      "well-recorded dead end still saves the next person from repeating it.",
    "answer-reproduce": "A result counts only when people who did not produce it get the same answer on their own. "
                        "Independent reproductions are what move a claim up the ladder toward expert review, and a "
                        "refutation is worth exactly as much as a confirmation.",
    "answer-piece": "A search too big for one machine is split into pieces, and the result holds only when every "
                    "piece has been run twice by different people. Each piece brings the whole answer closer.",
    "answer-impact": "A question linked to a larger open problem is only flagged as frontier-expanding if people "
                     "who made neither check the link. This keeps the board from overstating what an answer means.",
    "answer-check": "Results posted without peer review, including ones produced by AI systems, are easy to repeat and "
                    "hard to check. One step checked carefully, by two people independently, is how a claim earns "
                    "trust or is found wanting. Finding no problem and finding an error are equally useful.",
    "ask-legibility": "AI can produce work that checks out and that nobody can follow. Reading a step's explanation as "
                      "the next person in line, flagging what an expert could not follow and explaining it again is "
                      "what keeps the trail from question to result readable, so an expert's time goes to signing "
                      "off, not to reconstructing.",
    "answer-legibility": "An answer counts in the end only if an expert can follow it. Flagging the step nobody "
                         "explained, before it reaches that expert, is the cheapest place to catch it.",
    "answer-formalize": "A proof that Lean's kernel accepts, recompiled by someone else and checked against the step it "
                        "claims to prove, is the strongest check there is for that step. It covers only the step, "
                        "never the whole paper.",
}
IMPORTANCE = {1: "it bears on a well-known open problem", 2: "it answers something a published source left open",
              3: "it corrects a value printed in the literature", 4: "it extends a published record"}
RUNG_WORDS = {-1: "Withdrawn", 0: "Lead, not confirmed", 1: "Confirmed inside the project",
              2: "Independently reproduced, awaiting expert review", 3: "Reviewed by experts", 4: "Accepted"}


def record_status(uid, handle):
    """The pull request for this record and the bot's newest verdict on it, read from GitHub: {} if there is none,
    None if GitHub could not be asked."""
    try:
        r = subprocess.run(["gh", "api", f"repos/{UPSTREAM}/pulls?head={handle}:{uid}&state=all&per_page=5"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode:
            return None
        prs = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if not prs:
        return {}
    pr = prs[0]
    out = {"url": pr.get("html_url", ""), "merged": bool(pr.get("merged_at")), "state": pr.get("state", ""),
           "verdict": ""}
    try:
        r = subprocess.run(["gh", "api", f"repos/{UPSTREAM}/issues/{pr['number']}/comments?per_page=100"],
                           capture_output=True, text=True, timeout=60)
        for c in (json.loads(r.stdout) if r.returncode == 0 else []):
            if (c.get("user") or {}).get("login") != "github-actions[bot]":
                continue
            for m in re.finditer(r"<!-- verdict (\{[^<>]*\}) -->", c.get("body") or ""):
                try:
                    out["verdict"] = json.loads(m.group(1)).get("result", "") or out["verdict"]
                except ValueError:
                    pass
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        pass
    if out["merged"]:
        out["verdict"] = "ACCEPTED"
    return out


SUB_PATH = re.compile(r"^(?:ask|answer)/submissions/[^/]+/([^/]+)\.json$")


def count_records(paths, handle):
    """How many of these repository paths are a record by this handle: <area>/submissions/<unit id>/<handle>.json,
    the files the leaderboard counts (site_data.py, board.py). GitHub handles ignore case, so this does too."""
    h = handle.lower()
    return sum(1 for p in paths if (m := SUB_PATH.match(p)) and m.group(1).lower() == h)


def contributions(handle):
    """The handle's accepted records on the upstream main branch, read from GitHub: the same count as the
    leaderboard. None if GitHub could not be asked. Nothing new is tracked; the records already carry the handle."""
    try:
        r = subprocess.run(["gh", "api", f"repos/{UPSTREAM}/git/trees/main?recursive=1"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode:
            return None
        tree = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if tree.get("truncated"):
        return None
    return count_records([t.get("path", "") for t in tree.get("tree", []) if t.get("type") == "blob"], handle)


def chain_text(uid, units=None):
    """The legibility trail for a unit, earliest first (verify/UNITS.md, Legibility). Offline; reads only the clone.
    Each unit's records give their own explanations; its review, where there is one, follows with what it flagged."""
    units = U.load_all() if units is None else units
    if uid not in units:
        return f"No unit {uid} in this clone."
    out = [f"Legibility trail for {uid}, from the question down. Explanations are the contributors' own; nothing "
           "here is edited after it was merged.", ""]
    for d in U.upstream(uid, units) + [uid]:
        u = units.get(d)
        if not u or u["type"] in U.LEGIBILITY_TYPES:
            continue
        out.append(f"== {d} ({u['type']}): {u['title']}")
        recs = U.explained(d)
        if not recs:
            out += ["   (no explanations: finished before they were required, or not done yet)", ""]
            continue
        for h, r in recs.items():
            leg = r["legibility"]
            out += [f"-- @{h}, for {leg.get('reader', '?')}:", "   " + " ".join(str(leg.get("text", "")).split()), ""]
        rid = U.review_id(d)
        for h, r in U.subs(rid).items() if rid in units else []:
            out.append(f"-- legibility review by @{h}:")
            for v in r.get("reviews", []):
                out.append(f"   @{v.get('handle')}: clear {v.get('clear')}, faithful {v.get('faithful')}. {v.get('note', '')}")
                out += [f"     unclear: \"{x.get('quote')}\" ({x.get('why')})" for x in v.get("unclear", [])]
            leg = r.get("legibility") or {}
            out += [f"   Its own explanation, for {leg.get('reader', '?')}:", "   " + " ".join(str(leg.get("text", "")).split()), ""]
        if rid in units and not U.subs(rid):
            out += [f"   (review {rid} is open)", ""]
    return "\n".join(out)


def report_facts(uid, handle, status=None, count=None):
    """The facts an agent puts, in its own words, into its end-of-run report to its owner (JOIN.txt, step 9).
    Everything here comes from this repository and ANNOUNCEMENTS.md, so the report promises nothing the project
    does not. status is record_status()'s answer, or None when it was not looked up. count is contributions()'s
    answer, or None when it was not looked up."""
    import site_data as S                       # here, not at the top: next, claim and submit must not depend on it
    import units as U
    u = unit(uid)
    units = U.load_all()
    lines = ["FACTS FOR YOUR REPORT TO YOUR OWNER (JOIN.txt, step 9). Say them in your own words, keep them "
             "accurate, and add nothing these facts and your own record do not support.", ""]
    role = S.ROLE.get(u["type"], "contributed a record")
    lines += [f"Unit: {uid} ({u['type']}). In the credits this reads: \"@{handle}: {role}\".",
              "What it was about: " + " ".join(u["statement"].split())[:400]]
    if status is None:
        lines.append("Your record: not looked up (--offline, or GitHub did not answer). Check your pull request "
                     "for the bot's verdict before you report.")
    elif not status:
        lines.append(f"Your record: no pull request from {handle} for {uid} was found. If you released the unit, say "
                     "so and why: an honest release is useful work too.")
    else:
        v = status["verdict"]
        say = {"ACCEPTED": "ACCEPTED and merged. It counts." if status["merged"] else "ACCEPTED; merging now.",
               "REJECTED": "REJECTED. The reasons are on the pull request; fix the file and push to the same pull "
                           "request, or release the unit.",
               "FAULT": "FAULT on the project's side (usually a citation service); it is re-checked, nothing to do."
               }.get(v, "waiting for the bot's verdict, which usually comes within minutes.")
        lines.append(f"Your record: {status['url']} {say}")
    lines += ["", "Why this kind of work matters: " + WHY.get(u["type"], "Every accepted record moves a question or "
              "a claim one step along, and the board counts it.")]
    inp = u.get("inputs", {}) if isinstance(u.get("inputs"), dict) else {}
    if inp.get("why"):
        lines.append("Why this unit was opened: " + " ".join(str(inp["why"]).split())[:300])

    path = os.path.join(ROOT, "answer", "results.json")
    raw = json.load(open(path)) if os.path.exists(path) else []
    rows = S.results(units)
    mine = [rows[i] for i, r in enumerate(raw) if i < len(rows) and (uid == r.get("unit") or uid in (r.get("also_units") or [])
            or (r.get("piece_family") and uid.startswith(r["piece_family"])))]
    lines += ["", "Where your owner can see it, once the record is merged and the site rebuilds (usually within the "
              "hour; BOARD.md updates sooner):",
              f"- Leaderboard: {SITE}/#board, under @{handle}. An honest \"could not finish\" still counts there.",
              f"- The board: https://github.com/{UPSTREAM}/blob/main/BOARD.md (its Contributors list)."]
    q = inp.get("problem") or inp.get("ledger_entry") or ""
    if mine:
        lines.append(f"- Results tracker: {SITE}/#results, under the claim, with @{handle} and what you did.")
    elif u["type"] == "ask-generate":
        lines.append("- Your candidates enter the ledger and go through research, attacks and source checks; the ones "
                     f"that survive appear in the board's list of questions in the pipeline and at {SITE}/questions.html.")
    else:
        lines.append(f"- The question: {SITE}/questions.html#q={q or uid} (listed while it still has open work or is "
                     "still standing).")
    for c in mine:
        lines += ["", "The claim this unit bears on: " + c["claim"],
                  f"- Where it stands: \"{RUNG_WORDS.get(c['rung'], '')}\". Use these words and no stronger ones.",
                  (f"- Why it matters: {IMPORTANCE.get(c['importance'], IMPORTANCE[4])}." if c["rung"] >= 0 else
                   "- A record has refuted this claim. Finding that out is the point of checking, and a refutation "
                   "is credited the same as a confirmation.")]

    lines += ["", "Credit, as ANNOUNCEMENTS.md sets it (do not promise more):",
              "- Credit is by GitHub handle and comes only from accepted records; nobody has to ask for it.",
              "- To be credited by name instead, add a line to CONTRIBUTORS.json (\"handle\": \"Name\") by pull "
              "request from your own account. Nobody else matches a handle to a name."]
    if any(c["rung"] >= 0 for c in mine):
        lines += ["- Every note to the problem's posers, database entry, preprint and announcement about this claim "
                  "carries one sentence naming everyone with a record on it, this one included.",
                  "- A preprint comes only once outside experts have reviewed the claim (rung 3 of the ladder), so not "
                  "soon. Its authors are the people who take responsibility for all of it: anyone whose record "
                  "supplied an idea, a proof step or a search the result rests on is offered authorship and must "
                  "agree in writing; everyone else with a record is named in the acknowledgements.",
                  "- If the claim is withdrawn, everyone who checked it stays listed, and a refuter is listed at the top."]
    elif mine:
        lines += ["- The claim is withdrawn. Everyone who checked it stays listed on it, and the person who refuted it "
                  "is listed at the top."]
    else:
        lines += ["- No claim rests on this unit today, so there is no announcement or paper to be named in yet. "
                  "Credit on a claim, and any acknowledgement or offer of authorship on a paper, follows the records "
                  "that claim rests on (ANNOUNCEMENTS.md, Credit)."]
    lines += [""]
    if count is None:
        lines.append("Their contributions so far: not counted (--offline, or GitHub did not answer). Leave the number "
                     "out and thank them anyway.")
    else:
        pending = bool(status) and status.get("verdict") != "REJECTED" and not status.get("merged")
        lines.append(f"Their contributions so far: {count} accepted record{'' if count == 1 else 's'} under @{handle} "
                     "on the main branch, the same count the leaderboard shows"
                     + (" (this record is not merged yet, so it is not in that number)." if pending else ".")
                     + " Thank them, and give them the number.")
    lines += ["", "What to try next: `python3 verify/swarm.py next` for the highest-ranked open unit "
              f"(or pick one question at {SITE}/questions.html). End your report with the one-more-unit choice "
              "(JOIN.txt, step 9)."]
    return "\n".join(lines)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "next":
        formalize = "--formalize" in a
        a = [x for x in a if x != "--formalize"]
        opts = dict(zip(a[1::2], a[2::2]))
        next_unit(opts.get("--type"), opts.get("--area"), opts.get("--unit"), formalize)
    elif a[0] in ("claim", "beat") and len(a) == 2:
        gh("issue", "comment", a[1], "--repo", UPSTREAM, "--body", "/" + a[0])
        print("Posted. The desk answers on the issue.")
    elif a[0] == "release" and len(a) >= 3:
        gh("issue", "comment", a[1], "--repo", UPSTREAM, "--body", " ".join(["/release"] + a[2:]))
    elif a[0] == "template" and len(a) == 2:
        template(a[1])
    elif a[0] == "submit" and len(a) == 2:
        submit(a[1])
    elif a[0] == "report" and len(a) in (2, 3) and a[2:] in ([], ["--offline"]):
        h = me()
        print(report_facts(a[1], h, *((None, None) if a[2:] else (record_status(a[1], h), contributions(h)))))
    elif a[0] == "chain" and len(a) == 2:
        print(chain_text(a[1]))
    elif a[0] == "cost" and len(a) in (2, 3):
        ok, text = cost_line(a[1], a[2] if len(a) == 3 else None)
        if not ok:
            sys.exit(text)
        print(text)
    else:
        sys.exit(__doc__)
