#!/usr/bin/env python3
"""End-to-end self-test of the checker and the queue engine, on a throwaway copy of the repo. No network, no GitHub.

    python3 verify/selftest.py

Also walks one link to an open problem from question to frontier flag. Walks one candidate through generate -> research -> two adversaries -> three source checks -> judge, and one answer
piece and one reproduction, asserting that each independence and format rule accepts or refuses as it should.
"""
import json, os, sys, shutil, subprocess, tempfile
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(tempfile.mkdtemp(), "repo")
shutil.copytree(SRC, R, ignore=shutil.ignore_patterns(".git", "submissions", "research", "ledger", "docs"))
# The live problems/legibility.json names problems routed from the ledger, which the copy drops, so it goes too; the
# plain-explanation check below writes its own.
if os.path.exists(f"{R}/problems/legibility.json"): os.remove(f"{R}/problems/legibility.json")
# The walk below starts from Q-GEN-1 with no records. Real records for Q-GEN-1 have since opened its follow-up units
# in the live queue, and those would hold the walk's candidate slots, so the copy drops them (submissions are dropped too).
import re
for a in ("ask", "answer"):
    for n in os.listdir(os.path.join(R, a, "queue")):
        if re.match(r"^(Q-(RES|ADV|VER|JDG)|A-(ATT|IMP-ATT))-1-", n):
            os.remove(os.path.join(R, a, "queue", n))
# The piece walk below runs on two G(3,10) pieces that are retired in the live queue; the copy reopens them for the
# walk and retires them again after it.
WALKED = ("A-PIECE-G310-57-5-1", "A-PIECE-G310-57-5-2")
def set_retired(on):
    for uid in WALKED:
        p = os.path.join(R, "answer", "queue", uid + ".json")
        u = json.load(open(p)); src = json.load(open(os.path.join(SRC, "answer", "queue", uid + ".json")))
        u.pop("retired", None)
        if on and "retired" in src: u["retired"] = src["retired"]
        json.dump(u, open(p, "w"), indent=2)
set_retired(False)
with open(os.path.join(R, "MAINTAINERS"), "w") as f:
    f.write("selftest-maintainer\n")
FAILS = []
def ar(uid): return "answer" if uid.startswith("A-") else "ask"
def sha(uid): return json.load(open(f"{R}/{ar(uid)}/queue/{uid}.json"))["statement_sha256"]
LEG={"reader":"a combinatorialist","text":"What was done and why the conclusion holds, written for an expert in the field. "*6}
def put(uid, h, rec, expect="ACCEPTED"):
    base={"unit":uid,"handle":h,"statement_sha256":sha(uid),"model":"test-model","agent":"test-agent","fresh_context":True,"tokens":180000,"tokens_basis":"counted","legibility":LEG}
    base.update(rec); os.makedirs(f"{R}/{ar(uid)}/submissions/{uid}",exist_ok=True)
    p=f"{R}/{ar(uid)}/submissions/{uid}/{h}.json"; json.dump(base,open(p,"w"))
    r=subprocess.run([sys.executable,"-I",f"{R}/verify/check.py",p],capture_output=True,text=True)
    got = r.stdout.split()[0]
    print(f"{'ok  ' if got == expect else 'FAIL'} {uid} by {h}: {got} (expected {expect})")
    if got != expect: FAILS.append((uid, h, r.stdout)); print(r.stdout)
    if r.returncode: os.remove(p)
def adv(): print("  advance opened:", " ".join(subprocess.run([sys.executable,"-I",f"{R}/verify/units.py","advance"],capture_output=True,text=True).stdout.split()) or "nothing")
L="x"*40
depth={"object_test":"The answer would be a fact about integers and their colourings","deletion_test":"Still true if every paper vanished, yes indeed.","result":"Pass"}
cands=[{"question":f"Candidate question number {k} about something mathematical and deep?","alternatives":["a","b"],"domain":"Mathematics","motivation":L,"presuppositions":["p"],"depth":depth} for k in range(1,6)]
put("Q-GEN-1","alice",{"candidates":cands[:4]},"REJECTED")   # should reject: 4 candidates
put("Q-GEN-1","alice",{"candidates":cands,"model":"<model id you ran>"},"REJECTED")   # the template's placeholder is not a model
put("Q-GEN-1","alice",{"candidates":cands,"model":"unknown"},"REJECTED")
# --- tokens: every record states what the unit used; 0 only for a unit a person did without a model ---
put("Q-GEN-1","alice",{"candidates":cands,"tokens":"<total tokens this unit used>"},"REJECTED")   # the template's placeholder
put("Q-GEN-1","alice",{"candidates":cands,"tokens":0},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"tokens_basis":"guess"},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"tokens":10**9+1},"REJECTED")                              # more than one unit can state
put("Q-GEN-1","alice",{"candidates":cands,"tokens":10**400},"REJECTED")
# --- legibility: every record explains its own work to an expert in the field (verify/UNITS.md, Legibility) ---
put("Q-GEN-1","alice",{"candidates":cands,"legibility":None},"REJECTED")                             # missing
put("Q-GEN-1","alice",{"candidates":cands,"legibility":"just a string"},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"legibility":dict(LEG,text="Too short to follow.")},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"legibility":dict(LEG,text="x"*8001)},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"legibility":dict(LEG,text="<what you did and why "+"x"*300+">")},"REJECTED")   # the template's placeholder
put("Q-GEN-1","alice",{"candidates":cands,"legibility":dict(LEG,reader="<the expert you wrote for>")},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands,"legibility":{"text":LEG["text"]}},"REJECTED")             # no reader named
# --- five fields: a candidate's domain must start with one of them ---
put("Q-GEN-1","alice",{"candidates":cands[:4]+[dict(cands[4],domain="Economics - auction theory")]},"REJECTED")
put("Q-GEN-1","alice",{"candidates":cands[:4]+[dict(cands[4],domain="Computer science - learning theory")],"tokens":0,"model":"human"}); os.remove(f"{R}/ask/submissions/Q-GEN-1/alice.json")
put("Q-GEN-1","alice",{"candidates":cands}); adv()
# --- open problems: a link must name a real problem, and a unit about a problem needs a link to it ---
link=lambda pid:[{"problem":pid,"relation":"would bound","how":"An answer would bound the density at which the problem's statement can first fail."}]
tc=[dict(c,bears_on=link("OP-MATH-ERDOS-AP")) for c in cands]
put("Q-GEN-MATH-ERDOS-AP-1","alice",{"candidates":cands},"REJECTED")                                  # no link to the problem
put("Q-GEN-MATH-ERDOS-AP-1","alice",{"candidates":[dict(c,bears_on=link("OP-NOT-A-PROBLEM")) for c in cands]},"REJECTED")
put("Q-GEN-MATH-ERDOS-AP-1","alice",{"candidates":tc}); adv()
ok=os.path.exists(f"{R}/ask/queue/Q-GEN-MATH-ERDOS-AP-2.json") and os.path.exists(f"{R}/ask/queue/Q-RES-MATH-ERDOS-AP-1-5.json")
print("ok   a round toward an open problem opened its research units and the next round" if ok else "FAIL targeted round")
if not ok: FAILS.append(("targeted","",""))
cite=lambda i:{"id":"arxiv:0706.4420","first_author":"Brown","year":2007,"title":"Bounds on van der Waerden numbers and some related functions"}
res={"gate0":{"canonical":cands[0]["question"],"presuppositions":["p"],"depth":depth},
 "gate1":{"what_counts_as_an_answer":L},
 "gate2":{"queries":[{"query":f"query number {i}","returned":"nothing relevant here"} for i in range(8)],
   "nearest_priors":[{"citation":cite(i),"unit_of_analysis":"sets","endpoint":"size","comparator":"none","estimand":"est","difference":"differs because"} for i in range(3)],"novelty":"Medium"},
 "gate3":{k:L for k in ["consequence","audience","fecundity","anchoring"]},"recommended":"Proceed"}
put("Q-RES-1-1","bob",res,"REJECTED")      # reject: a record that recommends Proceed needs the recommended solving method
method={"method":"Extend the density-increment argument of the nearest prior to the two-colour case.","needs":"a proof; a small computer search for the base cases","first_result":"A bound for the first open case, which would rule out the linear conjecture.","ai_progress":"partly","ai_progress_note":"the base-case search"}
put("Q-RES-1-1","bob",dict(res,solving_method=dict(method,ai_progress="maybe")),"REJECTED")
put("Q-RES-1-1","bob",dict(res,solving_method=dict(method,ai_progress=["yes"])),"REJECTED")          # refused, and the checker does not crash on it
put("Q-RES-1-1","bob",dict(res,solving_method=dict(method,needs="")),"REJECTED")
method=dict(method,needs="a proof")                                                                  # the guide's own shortest example is enough
put("Q-RES-1-1","bob",dict(res,recommended="Reject",reject_gate="Gate 2: asked before"),"ACCEPTED"); os.remove(f"{R}/ask/submissions/Q-RES-1-1/bob.json")   # a Reject needs no method
res=dict(res,solving_method=method)
put("Q-RES-1-1","alice",res,"REJECTED")    # reject: alice made the generate unit
put("Q-RES-1-1","bob",dict(res,bears_on=link("OP-MATH-ERDOS-AP"))); adv()
atk={n:{"status":"Partial","argument":L} for n in ["triviality","disguise","combinatorial_novelty","presupposition_failure","vagueness","significance_inflation","reason_for_silence","dissolution"]}
a={"restatement":L,"depth":{"completion":"The answer would be a fact about integers","survives_deletion":True,"result":"Pass"},
 "disguise_queries":[{"query":f"disguise query {i}","returned":"x"} for i in range(8)],"attacks":atk,"recommended":"Provisional"}
put("Q-ADV-1-1","bob",a,"REJECTED")  # reject: bob did research
a2=json.loads(json.dumps(a)); a2["attacks"]["disguise"]["status"]="Unresolved"
put("Q-ADV-1-1","carol",a2,"REJECTED")  # reject: unsourced unresolved + must be Rejected
put("Q-ADV-1-1","carol",a); put("Q-ADV-1-1","dave",a); put("Q-ADV-1-1","erin",a,"REJECTED")  # erin: full
v={"opened":True,"access_route":"arxiv.org/abs","quote":"G(3,9) printed as 48 in Table 1","locus":"Table 1","finding":"Supports","note":"checked the table directly"}
for p in (1,2,3): put(f"Q-VER-1-1-{p}","carol",v)
adv()
put("Q-JDG-1-1","carol",{"status":"Provisional","reason":L,"strongest_remaining_objection":L},"REJECTED")
put("Q-JDG-1-1","selftest-maintainer",{"status":"Provisional","reason":L,"strongest_remaining_objection":L})
adv()   # a Provisional verdict must open an answer-attempt unit, ranked by survival
att = json.load(open(f"{R}/answer/queue/A-ATT-1-1.json")) if os.path.exists(f"{R}/answer/queue/A-ATT-1-1.json") else {}
gen2 = json.load(open(f"{R}/ask/queue/Q-GEN-2.json"))
ok = att.get("priority") == 230 and att.get("bears_on") and gen2["inputs"]["area"] == "mathematics, physics, computer science, biology or medicine" \
    and "any field" not in gen2["statement"] + gen2["title"] and att.get("inputs", {}).get("recommended_method", {}).get("ai_progress") == "partly"
print("ok   surviving question opened A-ATT-1-1 at priority 230 (250 less 20 for its link to an open problem) carrying the recommended method; next round is in the five fields" if ok else f"FAIL attempt unit {att.get('priority')}")
if not ok: FAILS.append(("A-ATT", "", str(att)))
put("A-ATT-1-1","erin",{"label":"NO PROGRESS","summary":"x"*60,"claim":"none"}); adv()
if os.path.exists(f"{R}/answer/queue/A-IMP-ATT-1-1.json"): FAILS.append(("impact","","opened on NO PROGRESS")); print("FAIL impact unit opened on NO PROGRESS")
put("A-ATT-1-1","frank",{"label":"PARTIAL","summary":"x"*60,"claim":"a bound for the first case"}); adv()
imp=lambda v:{"assessments":[{"problem":"OP-MATH-ERDOS-AP","verdict":v,"reason":"y"*80}],"read_the_answer_records":True,"opened_the_problem_source":True}
put("A-IMP-ATT-1-1","frank",imp("Advances"),"REJECTED")   # frank made the claim
put("A-IMP-ATT-1-1","bob",imp("Advances"),"REJECTED")     # bob kept the link at the research step
put("A-IMP-ATT-1-1","alice",imp("Advances"),"REJECTED")   # alice proposed the question
put("A-IMP-ATT-1-1","gina",{"assessments":[]},"REJECTED")
put("A-IMP-ATT-1-1","gina",imp("Advances")); put("A-IMP-ATT-1-1","hal",imp("Advances"))
w=open(f"{R}/answer/witness/G_s10_56elements.txt").read()
put("A-PIECE-G310-57-5-1","alice",{"code_sha256":"0"*64,"result":"Found","witness":w,"nodes":5,"cpu_seconds":1},"REJECTED")  # reject: 56 < 57
put("A-PIECE-G310-57-5-1","alice",{"code_sha256":"0"*64,"result":"None","nodes":5,"cpu_seconds":1})
put("A-REP-G39-49","alice",{"method":"x"*60,"independent":True,"code_sha256":"0"*64,"result":"Confirms","cpu_hours":1.2})

put("A-PIECE-G310-57-5-2","alice",{"code_sha256":"0"*64,"result":"Unfinished","nodes":5,"cpu_seconds":1})
put("A-PIECE-G310-57-5-2","bob",{"code_sha256":"0"*64,"result":"None","nodes":5,"cpu_seconds":1})
put("A-PIECE-G310-57-5-2","carol",{"code_sha256":"0"*64,"result":"None","nodes":5,"cpu_seconds":1})   # an Unfinished record does not fill a slot
put("A-PIECE-G310-57-5-2","dave",{"code_sha256":"0"*64,"result":"None","nodes":5,"cpu_seconds":1},"REJECTED")
set_retired(True)
b = subprocess.run([sys.executable, "-I", f"{R}/verify/board.py"], capture_output=True, text=True)
good = b.returncode == 0 and "Provisional" in b.stdout and "**Supported**: 2 of 2" in b.stdout
print("ok   board builds and shows the frontier flag as supported" if good else "FAIL board")
if not good: FAILS.append(("board", "", b.stderr))

# The board's question counts (site_data.py): every candidate tried, from the ledger and from the crowd pipeline in
# ask/, each counted once. The walk filed two rounds of five and judged one candidate Provisional; the copy has no
# ledger. Then a ledger entry for that judged candidate (its headline reworded, its canonical question unchanged)
# and one unrelated entry are added: the judged candidate must count once, from the ledger, and the chart must run
# to the data date. (The round toward the open problem reused the same five question texts, so its first candidate
# matches that entry too and stops counting from ask/: 2 ledger entries and 8 candidates.)
import datetime
def site_numbers():
    out = subprocess.run([sys.executable, "-I", f"{R}/verify/site_data.py"], capture_output=True, text=True).stdout
    d = json.loads(out[out.index("=") + 1:].strip().rstrip(";")) if "=" in out else {"ledger": {"totals": {}, "by_day": []}}
    return d["ledger"]["totals"], d["ledger"]["by_day"]
t1, days1 = site_numbers()
os.makedirs(f"{R}/ledger/tools", exist_ok=True)
shutil.copy(f"{SRC}/ledger/tools/make-index.py", f"{R}/ledger/tools/make-index.py")
entry = lambda i, st, head, canon: (f"ID: UQ-20261101-0{i}\nDate: 2026-11-01\nStatus: {st}\nDomain(s): Mathematics\n"
                                    f"Question (headline): {head}\nQuestion (canonical): {canon}\n")
with open(f"{R}/ledger/unasked-ledger.md", "w") as f:
    f.write("# Ledger\n\n" + entry(1, "Rejected", "An unrelated question about colourings that was rejected long ago?",
                                     "An unrelated question about colourings that was rejected long ago?")
            + "\n---\n\n" + entry(2, "Provisional", "A reworded headline for the first candidate, as a judge might write it?",
                                   cands[0]["question"]) + "\n---\n")
subprocess.run([sys.executable, "-I", f"{R}/ledger/tools/make-index.py"], capture_output=True, text=True)
t2, days2 = site_numbers()
shutil.rmtree(f"{R}/ledger")   # later steps run on the copy without a ledger, as before
today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
good = (t1.get("tried") == 10 and t1.get("Provisional") == 1 and t1.get("checking") == 9 and t1.get("standing") == 10
        and t2.get("tried") == 10 and t2.get("Provisional") == 1 and t2.get("Rejected") == 1 and t2.get("checking") == 8
        and t2.get("standing") == 9 and days2 and days2[0]["date"] == "2026-11-01" and days2[-1]["date"] == today
        and len(days2) == (datetime.date.fromisoformat(today) - datetime.date(2026, 11, 1)).days + 1
        and sum(d["tried"] for d in days2) == 10 and sum(d["surviving"] for d in days2) == 9)
print("ok   question counts: crowd candidates count as tried and standing until a verdict, a judged one counts once "
      "when its ledger entry lands, and the chart runs to the data date" if good else f"FAIL question counts {t1} {t2}")
if not good: FAILS.append(("question-counts", "", ""))
# Expert endorsement (ANNOUNCEMENTS.md, "Questions endorsed by an expert"): an optional badge set by a maintainer in
# ledger/endorsements.json. It changes no status or count; a name appears only with consent to be named, and a record
# that breaks a rule is refused.
os.makedirs(f"{R}/ledger/tools", exist_ok=True)
shutil.copy(f"{SRC}/ledger/tools/make-index.py", f"{R}/ledger/tools/make-index.py")
with open(f"{R}/ledger/unasked-ledger.md", "w") as f:
    f.write("# Ledger\n\n" + entry(1, "Rejected", "An unrelated question about colourings that was rejected long ago?",
                                     "An unrelated question about colourings that was rejected long ago?")
            + "\n---\n\n" + entry(2, "Provisional", "A reworded headline for the first candidate, as a judge might write it?",
                                   cands[0]["question"]) + "\n---\n")
subprocess.run([sys.executable, "-I", f"{R}/ledger/tools/make-index.py"], capture_output=True, text=True)
END = f"{R}/ledger/endorsements.json"
WORDS = "I have read this question and agree it is well posed, open as far as I know, and worth answering."
def endorse(**ch):
    rec = {"question": "UQ-20261101-02", "date": "2026-12-01", "agreement": WORDS,
           "consent": {"agreement": True, "name": False, "recorded": "2026-12-01"}, "recorded_by": "selftest-maintainer"}
    rec.update(ch)
    json.dump([{k: v for k, v in rec.items() if v is not None}], open(END, "w"))
    r = subprocess.run([sys.executable, "-I", f"{R}/verify/site_data.py", "--endorsements"], capture_output=True, text=True)
    return r.stdout + r.stderr
named = {"agreement": True, "name": True, "recorded": "2026-12-01"}
refused = [endorse(expert={"name": "Dr Hidden Name"}), endorse(consent=named),
           endorse(consent={"agreement": False, "name": False, "recorded": "2026-12-01"}),
           endorse(recorded_by="someone-else"), endorse(agreement="Agreed."), endorse(question="UQ-20261101-01"),
           endorse(question="UQ-20990101-01")]
anon = endorse()
t3, _ = site_numbers()
qd = subprocess.run([sys.executable, "-I", f"{R}/verify/questions_data.py"], capture_output=True, text=True).stdout
fd = subprocess.run([sys.executable, "-I", f"{R}/verify/feed.py"], capture_output=True, text=True).stdout
row = [r for r in json.loads(qd.split("window.QUESTIONS_DATA = ", 1)[1].rstrip().rstrip(";"))["questions"]
       if r["id"] == "UQ-20261101-02"]
shown = endorse(consent=named, expert={"name": "Dr Test Expert", "role": "Professor of combinatorics"})
qd2 = subprocess.run([sys.executable, "-I", f"{R}/verify/questions_data.py"], capture_output=True, text=True).stdout
endorse(question="UQ-20261101-01")         # a question rejected after its endorsement: left out, the build goes on
t4, _ = site_numbers()
shutil.rmtree(f"{R}/ledger")
good = (all(x.startswith("REFUSED") for x in refused) and "UQ-20261101-02: Endorsed by an expert" in anon
        and t3.get("endorsed") == 1 and t3.get("Provisional") == 1 and t3.get("standing") == 9
        and row and row[0]["badge"] == "Provisional" and row[0]["endorsed"] == "Endorsed by an expert"
        and row[0]["endorsement"][0]["agreement"] == WORDS and "Hidden" not in qd + fd
        and "question/UQ-20261101-02/endorsed" in fd and "Endorsed by Dr Test Expert" in shown
        and "Endorsed by Dr Test Expert" in qd2 and "Professor of combinatorics" in qd2
        and t4.get("endorsed") == 0 and t4.get("Provisional") == 1)
print("ok   expert endorsement: a badge with the expert's words that changes no status, named only with consent, and "
      "a record that breaks a rule is refused" if good else f"FAIL endorsement {refused} {anon} {t3} {t4} {shown}")
if not good: FAILS.append(("endorsement", "", ""))
# Plain explanation of an admitted question (verify/UNITS.md, Legibility): ledger/legibility.json, beside the
# append-only ledger. The open questions page shows it next to the question as posed; one that breaks a rule is refused.
os.makedirs(f"{R}/ledger/tools", exist_ok=True)
shutil.copy(f"{SRC}/ledger/tools/make-index.py", f"{R}/ledger/tools/make-index.py")
with open(f"{R}/ledger/unasked-ledger.md", "w") as f:
    f.write("# Ledger\n\n" + entry(1, "Rejected", "An unrelated question about colourings that was rejected long ago?",
                                     "An unrelated question about colourings that was rejected long ago?")
            + "\n---\n\n" + entry(2, "Provisional", "A reworded headline for the first candidate, as a judge might write it?",
                                   cands[0]["question"]) + "\n---\n")
subprocess.run([sys.executable, "-I", f"{R}/ledger/tools/make-index.py"], capture_output=True, text=True)
LEGF = f"{R}/ledger/legibility.json"
PLAIN = "It asks how the palindromic colourings at the extremal length behave as t grows. " * 5
def plain(q="UQ-20261101-02", **ch):
    rec = {"reader": "a combinatorialist", "text": PLAIN, "written_by": "selftest", "date": "2026-12-02"}
    rec.update(ch)
    json.dump({q: {k: v for k, v in rec.items() if v is not None}}, open(LEGF, "w"))
    r = subprocess.run([sys.executable, "-I", f"{R}/verify/site_data.py", "--legibility"], capture_output=True, text=True)
    return r.stdout + r.stderr, r.returncode
refused = [plain(text="Too short."), plain(text="<what it asks " + "x" * 300 + ">"), plain(reader="a layperson"),
           plain(reader=None), plain(date="today"), plain(written_by=None), plain(q="UQ-20261101-01"),
           plain(q="UQ-20990101-01")]
ok_out, ok_code = plain()
qd = subprocess.run([sys.executable, "-I", f"{R}/verify/questions_data.py"], capture_output=True, text=True).stdout
row = [r for r in json.loads(qd.split("window.QUESTIONS_DATA = ", 1)[1].rstrip().rstrip(";"))["questions"]
       if r["id"] == "UQ-20261101-02"]
json.dump({}, open(LEGF, "w"))
r = subprocess.run([sys.executable, "-I", f"{R}/verify/site_data.py", "--legibility"], capture_output=True, text=True)
shutil.rmtree(f"{R}/ledger")
good = (all(x[0].startswith("REFUSED") for x in refused) and ok_code == 0 and "1 of 1 admitted" in ok_out
        and row and row[0]["plain"]["reader"] == "a combinatorialist" and row[0]["plain"]["text"] == PLAIN.strip()
        and row[0]["text"] == cands[0]["question"]
        and r.returncode == 1 and "no plain explanation yet: UQ-20261101-02" in r.stdout)
print("ok   plain explanation: an admitted question's explanation reaches the open questions page beside the question "
      "as posed, one that breaks a rule is refused, and a missing one is listed" if good
      else f"FAIL plain explanation {refused} {ok_out} {row} {r.stdout}")
if not good: FAILS.append(("plain-explanation", "", ""))
# The same for an open problem: problems/legibility.json, keyed by problem id, shown on its row the same way.
PLF = f"{R}/problems/legibility.json"
def pplain(q="OP-MATH-RH", **ch):
    rec = {"reader": "an analytic number theorist", "text": PLAIN, "written_by": "selftest", "date": "2026-12-02"}
    rec.update(ch)
    json.dump({q: {k: v for k, v in rec.items() if v is not None}}, open(PLF, "w"))
    r = subprocess.run([sys.executable, "-I", f"{R}/verify/site_data.py", "--problem-legibility"], capture_output=True, text=True)
    return r.stdout + r.stderr, r.returncode
prefused = [pplain(text="Too short."), pplain(reader="an expert"), pplain(date="2026-12"), pplain(q="OP-NOT-A-PROBLEM")]
pok_out, pok_code = pplain()
qd = subprocess.run([sys.executable, "-I", f"{R}/verify/questions_data.py"], capture_output=True, text=True).stdout
prow = [r for r in json.loads(qd.split("window.QUESTIONS_DATA = ", 1)[1].rstrip().rstrip(";"))["questions"]
        if r["id"] == "OP-MATH-RH"]
os.remove(PLF)
good = (all(x[0].startswith("REFUSED") for x in prefused) and pok_code == 1 and "1 of " in pok_out
        and "no plain explanation yet: OP-MATH-RH" not in pok_out and "no plain explanation yet: OP-CS-PNP" in pok_out
        and prow and prow[0]["plain"]["reader"] == "an analytic number theorist" and prow[0]["kind"] == "landmark")
print("ok   plain explanation of an open problem: shown on its row, one that breaks a rule is refused, and problems "
      "without one are listed" if good else f"FAIL problem plain explanation {prefused} {pok_out} {prow}")
if not good: FAILS.append(("problem-plain-explanation", "", ""))
# Typical cost: a median over contributors, each counted once. carol alone filed the three ask-verify records above,
# so the seed figure still stands; made-up rows then check the median, the per-model figure and the wording.
sys.path.insert(0, f"{R}/verify"); import costs as C
seed = C.typical("ask-verify", units={})
solo = C.typical("ask-verify", "TEST-model")
row = lambda h, t, m="m1", e=False: {"handle": h, "model": m, "key": m.lower(), "tokens": t, "estimated": e}
rep = {"ask-verify": [row("a", 1), row("a", 1), row("a", 1), row("b", 100_000), row("c", 120_000, "m2", True)]}
all3 = C.typical("ask-verify", "m1", _reported=rep)       # m1 has two contributors, so the figure is taken over every model
rep["ask-verify"].append(row("d", 300_000))
m1 = C.typical("ask-verify", "M1", _reported=rep)        # now three on m1: a's own median is 1, then 100,000 and 300,000
tab = [r for r in C.table({}) if r["type"] == "ask-verify"][0]
good = (seed["tokens"] == C.SEED["ask-verify"][0] and solo["tokens"] == C.SEED["ask-verify"][0] and solo["n"] == 3 and solo["handles"] == 1
        and all3["tokens"] == 100_000 and all3["handles"] == 3 and "all models" in all3["basis"] and "5 accepted records, 1 estimated" in all3["basis"]
        and m1["tokens"] == 100_000 and m1["handles"] == 3 and "on M1" in m1["basis"]
        and C.cell("x | [free](https://e)") == "x \\| \\[free\\](https://e)" and tab["basis"] == C.SEED_SOURCE
        and C.typical("ask-research")["tokens"] == C.SEED["ask-research"][0] and "## Typical cost of a unit" in b.stdout)
try: C.quote("ask_verify"); good = False
except ValueError: pass
print("ok   typical cost: one contributor's records do not move the figure; three contributors' median replaces the seed" if good else f"FAIL costs {seed} {solo} {all3} {m1}")
if not good: FAILS.append(("costs", "", str((solo, all3, m1))))
# The Open questions page: one row per question, and a row's prompt target selects that question's units only.
q = subprocess.run([sys.executable, "-I", f"{R}/verify/questions_data.py"], capture_output=True, text=True)
rows = json.loads(q.stdout.split("window.QUESTIONS_DATA = ", 1)[1].rstrip().rstrip(";"))["questions"] if q.returncode == 0 else []
uids = [n[:-5] for a in ("ask", "answer") for n in os.listdir(f"{R}/{a}/queue") if n.endswith(".json")]
# The same rule as `swarm.py next --unit`: a target that is a unit's exact id selects that unit only (Q-GEN-1 is not
# Q-GEN-11); any other target selects by shared start.
sel = lambda u, t: u == t if t in uids else u.startswith(t)
hit = {u: [r["id"] for r in rows if r["target"] and sel(u, r["target"])] for u in uids}
g310 = [r for r in rows if any(w["type"] == "answer-piece" and w["units"] == 90 for w in r["work"])]
good = bool(rows) and all(len(v) <= 1 for v in hit.values()) and len(g310) == 1 and g310[0]["work"][0]["units"] == 90 \
    and g310[0]["work"][0]["retired"] + g310[0]["work"][0]["done"] == 90 and g310[0]["open"] == 0 and g310[0]["target"] == "" \
    and len({r["id"] for r in rows}) == len(rows)
print("ok   open-questions list builds: the 90 G(3,10) pieces are one row with nothing to hand out, and no unit answers to "
      "two rows' prompts" if good else "FAIL questions list")
if not good: FAILS.append(("questions", "", q.stderr[-400:]))
# Latest info: an item that calls a problem solved before the field accepts it must stop the build.
sys.path.insert(0, f"{R}/verify"); import problems as PN
np_ = f"{R}/problems/news.json"; keep = open(np_).read() if os.path.exists(np_) else None
item = {"date": "2026-01-02", "checked": "2026-01-03", "status": "Claim, not checked", "headline": "A proof is claimed by someone",
        "summary": "x" * 90, "sources": [{"publisher": "P", "title": "T", "url": "https://example.org/a"}]}
def news_ok(**ch):
    json.dump({"news": {"OP-MATH-RH": [dict(item, **ch)]}}, open(np_, "w"))
    try: PN.load_news(R); return True
    except ValueError: return False
good = news_ok() and not news_ok(summary="The Riemann hypothesis has been proved. " + "x" * 90) and not news_ok(status="Solved") \
    and not news_ok(sources=[]) and news_ok(status="Accepted by the field", summary="The conjecture has been proved. " + "x" * 90)
if keep is None: os.remove(np_)
else: open(np_, "w").write(keep)
print("ok   latest info: a claim worded as solved, an unknown status or a missing source is refused" if good else "FAIL news rules")
if not good: FAILS.append(("news", "", ""))
# Verdict markers and the sweep (verify/ci_verdict.py, verify/sweep.py), with GitHub faked: a commit is judged once,
# a FAULT is retried a few times without new comments, and a submitted file never outlives its own check.
import base64, datetime as dt, ci_verdict as CV, sweep as SW
CV.ROOT = R
posted, edited = [], []
def fake_gh(*a, check=True):
    if a[:2] == ("pr", "comment"): posted.append(a[4]); return ""
    if a[:3] == ("api", "-X", "PATCH"): edited.append(a[-1]); return ""
    if a[0] == "api" and "/contents/" in a[1]: return json.dumps({"content": base64.b64encode(FILE[0]).decode()})
    raise AssertionError(a)
CV.gh = fake_gh
def as_comment(body, i, when="2026-01-01T00:00:00Z", who=CV.BOT): return {"id": i, "user": {"login": who}, "body": body, "updated_at": when}
gpath = f"ask/submissions/Q-GEN-2/zed.json"
gen = {"unit": "Q-GEN-2", "handle": "zed", "statement_sha256": sha("Q-GEN-2"), "model": "test-model", "agent": "test-agent",
       "fresh_context": True, "tokens": 1000, "tokens_basis": "counted", "legibility": LEG, "candidates": cands}
files = [{"filename": gpath, "status": "added"}]
FILE = [json.dumps(dict(gen, tokens=0)).encode()]
v1 = CV.judge("o/r", 7, "a" * 40, "o/r", "zed", files=files)
gone = not os.path.exists(f"{R}/{gpath}")
mark = CV.latest_verdict([as_comment(posted[-1], 1)], "a" * 40)
forged = CV.latest_verdict([as_comment(posted[-1], 1, who="zed")], "a" * 40)
other_sha = CV.latest_verdict([as_comment(posted[-1], 1)], "b" * 40)
FILE[0] = json.dumps(gen).encode()
CV.merge = lambda pr, s: subprocess.CompletedProcess([], 1, "", "Head branch was modified")
v2 = CV.judge("o/r", 8, "c" * 40, "o/r", "zed", files=files)
fault = CV.latest_verdict([as_comment(posted[-1], 2)], "c" * 40)
gone2 = not os.path.exists(f"{R}/{gpath}")
v3 = CV.judge("o/r", 8, "c" * 40, "o/r", "zed", files=files, fault=fault)
retried = CV.latest_verdict([as_comment(edited[-1], 2)], "c" * 40)
CV.merge = lambda pr, s: subprocess.CompletedProcess([], 0, "", "")
v4 = CV.judge("o/r", 9, "d" * 40, "o/r", "zed", files=files)
kept = os.path.exists(f"{R}/{gpath}")        # merged: the base now holds it, so later checks in the same run count it
v5 = CV.judge("o/r", 10, "e" * 40, "o/r", "zed", [{"filename": gpath, "status": "added"}, {"filename": "README.md", "status": "modified"}])
now = dt.datetime(2026, 1, 1, 1, 0, tzinfo=dt.timezone.utc)
f = lambda tries, mins: {"result": "FAULT", "tries": tries, "at": now - dt.timedelta(minutes=mins)}
dues = [SW.due(None, now)[0], SW.due({"result": "REJECTED", "tries": 1, "at": now}, now)[0], SW.due(f(1, 45), now)[0],
        SW.due(f(1, 5), now)[0], SW.due(f(SW.MAX_TRIES, 300), now)[0]]
pages = CV.items('[{"a": 1}, {"a": 2}]\n[{"a": 3}]') == [{"a": 1}, {"a": 2}, {"a": 3}]
good = (v1, v2, v3, v4, v5) == ("REJECTED", "FAULT", "FAULT", "ACCEPTED", "REJECTED") and gone and gone2 and kept \
    and mark and mark["result"] == "REJECTED" and forged is None and other_sha is None and fault["tries"] == 1 \
    and retried["tries"] == 2 and len(posted) == 4 and len(edited) == 1 and dues == [True, False, True, False, False] \
    and pages and SW.touches_submissions(files) and not SW.touches_submissions([{"filename": "site/index.html"}])
print("ok   verdicts: marked with the commit they judged, a FAULT retried in one comment, files cleaned up, the sweep's rules" if good
      else f"FAIL verdict markers {(v1, v2, v3, v4, v5)} {dues} posted={len(posted)} edited={len(edited)} gone={gone, gone2, kept}")
if not good: FAILS.append(("sweep", "", ""))
# --- the feed and the outreach queue: ladder wording, and nothing a maintainer must check left to a guess ---
import xml.etree.ElementTree as ET, feed as FD, outreach as OR
words_ok = (FD.claim_title("21 new terms of OEIS A1, for n = 80 to 100. The published terms stop at 79.", 1)
            == "21 terms of OEIS A1, for n = 80 to 100"
            and FD.claim_title("First proof of X. More.", 1) == "A claim on the results tracker"
            and FD.claim_title("A new bound. More.", 4) == "A new bound"
            and not FD.feed_text_ok("We solved it", 2) and FD.feed_text_ok("We solved it", 3)
            and FD.feed_text_ok("Confirmed inside the project: G(3,9) = 49", 1))
fx = subprocess.run([sys.executable, "-I", f"{R}/verify/feed.py"], capture_output=True, text=True)
NS = {"a": "http://www.w3.org/2005/Atom"}
try:
    root = ET.fromstring(fx.stdout)
    ents = root.findall("a:entry", NS)
    claims_ok = all(FD.feed_text_ok(e.find("a:title", NS).text + " " + e.find("a:summary", NS).text, 0)
                    for e in ents if ":claim/" in e.find("a:id", NS).text and "/rung-3" not in e.find("a:id", NS).text
                    and "/rung-4" not in e.find("a:id", NS).text)
    ids = [e.find("a:id", NS).text for e in ents]
    feed_ok = fx.returncode == 0 and len(ents) >= 1 and len(set(ids)) == len(ids) and claims_ok
except ET.ParseError:
    feed_ok = False
body = ("Novelty — nearest prior formulations (3, with sources): P1. Smith J, Doe A (2020), \"A paper\", J Foo 1:2 "
        "(opened). / P2 — de Vries BS, Roe K. \"Another\", 2021. / P3 (closest) — \"Untitled report\", 2019.\n"
        "Novelty — how this differs from each: text\n")
ppl = OR.people_for(body)
names_ok = [p["name"] for p in ppl] == ["Smith", "de Vries", ""] and ppl[2]["work"].startswith('"Untitled report"')
note = OR.question_note({"headline": "Q?", "question": "Q?", "record": "R"}, ppl[0])
note_ok = "Dear [title] Smith," in note and "@" not in note and not FD.NEVER_BEFORE_REVIEW.search(note.replace("Our search", ""))
po_ok = OR.posers("G(3,9) = 49. Brown, Landman and Robertson's 2007 table (arXiv:0706.4420) prints 48.") \
    == "Brown, Landman and Robertson"
os.makedirs(f"{R}/outreach", exist_ok=True)
open(f"{R}/outreach/SENT.md", "w").write("| Item | Person | Sent | Reply | Notes |\n|---|---|---|---|---|\n"
                                          "| UQ-20261015-04 | Bowers | 2026-12-01 | | |\n")
OR.OUT = f"{R}/outreach"
sent_ok = OR.sent_log() == {"UQ-20261015-04": [{"person": "Bowers", "sent": "2026-12-01", "reply": ""}]}
good = words_ok and feed_ok and names_ok and note_ok and po_ok and sent_ok
print("ok   feed: ladder words only, no early announcement words, unique ids; outreach: names from the record, drafts only"
      if good else f"FAIL feed/outreach words={words_ok} feed={feed_ok} names={[p['name'] for p in ppl]} note={note_ok} "
                   f"posers={po_ok} sent={sent_ok}")
if not good: FAILS.append(("feed-outreach", "", fx.stderr[-300:]))
# The end-of-run report (JOIN.txt, step 9): facts from the repository only, the ladder's words for a claim, the
# credit rules as ANNOUNCEMENTS.md states them, and none of the words kept for after outside review in its own text.
import swarm as SW
rp_claim = SW.report_facts("A-REP-G39-49", "erin", {"url": "https://example.invalid/pr/1", "merged": True, "state": "closed", "verdict": "ACCEPTED"})
rp_ask = SW.report_facts("Q-GEN-1", "erin", None)
own = lambda t: "\n".join(l for l in t.splitlines() if not l.startswith(("What it was about:", "The claim this unit bears on:", "Why this unit was opened:")))
good = ("@erin" in rp_claim and "#board" in rp_claim and "#results" in rp_claim and "ACCEPTED and merged" in rp_claim
        and "Use these words and no stronger ones" in rp_claim and "must agree in writing" in rp_claim
        and "acknowledgements" in rp_claim and "not looked up" in rp_ask and "No claim rests on this unit today" in rp_ask
        and not FD.NEVER_BEFORE_REVIEW.search(own(rp_claim) + own(rp_ask)))
print("ok   end-of-run report: links, verdict, ladder words and credit rules, no early announcement words" if good
      else "FAIL end-of-run report\n" + rp_claim + "\n" + rp_ask)
if not good: FAILS.append(("report", "", ""))
# The thank-you count (JOIN.txt, step 9): the same files the leaderboard counts, handle in any case, nothing else.
rp_n = SW.report_facts("Q-GEN-1", "erin", {"url": "u", "merged": False, "state": "open", "verdict": "ACCEPTED"}, 3)
good = (SW.count_records(["ask/submissions/Q-1/Erin.json", "answer/submissions/A-1/erin.json", "answer/queue/erin.json",
                          "ask/submissions/Q-1/erinx.json", "ask/submissions/Q-1/sub/erin.json"], "erin") == 2
        and "3 accepted records under @erin" in rp_n and "not merged yet" in rp_n and "one-more-unit choice" in rp_n
        and "not counted" in rp_ask)
print("ok   end-of-run report: contribution count from the leaderboard's own files, skipped when it cannot be read"
      if good else "FAIL end-of-run report count\n" + rp_n)
if not good: FAILS.append(("report-count", "", ""))
# --- stopping rule (PROMPT.md): a new value in a settled family goes last unless a strong link says why it matters ---
import units as UN
uq = UN.load_all()
piece = uq["A-PIECE-G310-57-5-3"]
lk = lambda rel, how="Its value would bound the density at which the conjecture's statement can first fail.": \
    [{"problem": "OP-MATH-ERDOS-AP", "relation": rel, "how": how}]
good = (UN.BLR_TABLE in UN.settled_families() and "OEIS A304884" not in UN.settled_families()
        and UN.priority(piece) == UN.FOLLOW_ON_PRIORITY
        and UN.priority(dict(piece, bears_on=lk("evidence"))) == UN.FOLLOW_ON_PRIORITY      # one more value is always evidence
        and UN.priority(dict(piece, bears_on=lk("would bound", " "))) == UN.FOLLOW_ON_PRIORITY  # a link must say how
        and UN.priority(dict(piece, bears_on=lk("would bound"))) == 4
        and UN.priority(dict(piece, family="OEIS A304884")) == 4                           # one claim: not settled
        and UN.priority(uq["A-REP-G39-49"]) == 1 and UN.priority(uq["V-LR-BOOK-2014"]) == UN.DEFAULT_PRIORITY["ask-verify"])
print("ok   stopping rule: unlinked new values in a settled family go last; reproductions and library checks keep their place"
      if good else "FAIL stopping rule")
if not good: FAILS.append(("stopping-rule", "", ""))
# --- retired units: records kept, not done, not handed out, no new records ---
import desk as DK
ret = uq["A-PIECE-G310-57-5-3"]
put("A-PIECE-G310-57-5-3", "zed", {"code_sha256": "a" * 64, "result": "None", "nodes": 10, "cpu_seconds": 1.0}, "REJECTED")
live = {k: v for k, v in ret.items() if k != "retired"}
good = (UN.retired(ret) and not UN.done(ret) and DK.label_for(ret, {"holders": {}}) == "retired"
        and DK.label_for(live, {"holders": {}}) == "open" and "**Retired.**" in DK.body_for(ret, {"holders": {}})
        and "/claim" not in DK.body_for(ret, {"holders": {}}) and "2026-11-30" in UN.why_retired(ret))
print("ok   retired unit: not done, labelled retired, its issue says so, and check.py refuses a new record" if good
      else "FAIL retired unit")
if not good: FAILS.append(("retired", "", ""))
# --- outside claims: check units, and the opt-in Lean units with their recompile ---
import hashlib
ck = {"checked": ["Lemma 3.2: each inequality re-derived by hand from the stated hypotheses"],
      "summary": "Checked Section 3.1 step by step against the cited results; every step in the locus holds as written."}
pin = lambda uid: json.load(open(f"{R}/answer/queue/{uid}.json"))["inputs"]["paper_sha256"]
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="No problem found"), "REJECTED")          # names no copy of the paper
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="No problem found", paper_sha256="c" * 64), "REJECTED")   # a different copy
ck["paper_sha256"] = pin("A-CHK-LOGRANK-2")
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="Gap"), "REJECTED")                       # a gap needs its place and why
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="Verified"), "REJECTED")                  # not a finding this unit has
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="Unfinished", resume_note="stopped after Lemma 3.2; 3.3 not read"))
unf = not UN.conclusive(json.load(open(f"{R}/answer/submissions/A-CHK-LOGRANK-2/alice.json")))
os.remove(f"{R}/answer/submissions/A-CHK-LOGRANK-2/alice.json")
put("A-CHK-LOGRANK-2", "alice", dict(ck, finding="No problem found"))
put("A-CHK-LOGRANK-2", "bob", dict(ck, finding="Gap", location="Lemma 3.3, page 13, second display",
    explanation="The bound used in the second display needs the matrix to have no all-zero rows, which Lemma 3.3 does not assume and the induction does not supply."))
ck["paper_sha256"] = pin("A-CHK-LOGRANK-1")
put("A-CHK-LOGRANK-1", "carol", dict(ck, finding="No problem found"), "REJECTED")          # a literature check cites what it opened
put("A-CHK-LOGRANK-1", "carol", dict(ck, finding="No problem found", novelty="Not found published", public_objections=[],
    sources=[{"id": "arxiv:1306.1877", "first_author": "Lovett", "year": 2014, "title": "Communication is bounded by root of rank"}]))
ck["paper_sha256"] = pin("A-CHK-NASH-2")
put("A-CHK-NASH-2", "carol", dict(ck, finding="No problem found"), "REJECTED")             # a computation names its program
put("A-CHK-NASH-2", "carol", dict(ck, finding="No problem found", code_sha256="b" * 64, cpu_hours=0.2))
lean = "import Mathlib\n\n-- the core of Lemma 5.3\ntheorem split_core (N : Nat) : N = N := by\n  rfl\n"
pf = {"result": "Proved", "paper_sha256": pin("A-LEAN-FACTOR13-1"), "theorem": "split_core", "lean_file": lean, "lean_file_sha256": hashlib.sha256(lean.encode()).hexdigest(),
      "lean_toolchain": "leanprover/lean4:v4.34.0", "mathlib": "v4.34.0", "compiled": True,
      "axioms": ["propext", "Classical.choice", "Quot.sound"],
      "statement_map": "Part (a) is split_core's first conjunct and part (b) its second; the statement is matched word for word."}
bad = lean.replace("rfl\n", "sorry\n")
put("A-LEAN-FACTOR13-1", "dave", dict(pf, lean_file=bad, lean_file_sha256=hashlib.sha256(bad.encode()).hexdigest()), "REJECTED")
put("A-LEAN-FACTOR13-1", "dave", dict(pf, axioms=["propext", "sorryAx"]), "REJECTED")
put("A-LEAN-FACTOR13-1", "dave", dict(pf, lean_file_sha256="0" * 64), "REJECTED")
put("A-LEAN-FACTOR13-1", "dave", dict(pf, theorem="other_name"), "REJECTED")
put("A-LEAN-FACTOR13-1", "dave", {k: v for k, v in pf.items() if k != "paper_sha256"}, "REJECTED")
put("A-LEAN-FACTOR13-1", "dave", pf); adv()
rp = {"result": "Accepts", "lean_file_sha256": pf["lean_file_sha256"], "lean_toolchain": pf["lean_toolchain"],
      "mathlib": pf["mathlib"], "compiled": True, "axioms": ["propext"], "statement_faithful": "Yes",
      "faithfulness_note": "The Lean theorem quantifies over the same N and states both parts exactly as the unit does."}
opened = os.path.exists(f"{R}/answer/queue/A-LEAN-FACTOR13-1-R.json")
if opened:
    put("A-LEAN-FACTOR13-1-R", "dave", rp, "REJECTED")                                   # the prover may not recompile their own proof
    put("A-LEAN-FACTOR13-1-R", "erin", dict(rp, lean_file_sha256="1" * 64), "REJECTED")  # a different file
    put("A-LEAN-FACTOR13-1-R", "erin", dict(rp, statement_faithful="No"), "REJECTED")    # unfaithful is Rejects, not Accepts
    put("A-LEAN-FACTOR13-1-R", "erin", rp)
uq = UN.load_all()
import board as BD
gate = (not SW.may_offer(uq["A-LEAN-FACTOR13-1"], set()) and SW.may_offer(uq["A-LEAN-FACTOR13-1"], set(), True)
        and SW.may_offer(uq["A-CHK-LOGRANK-3"], set()) and not SW.may_offer(uq["A-CHK-LOGRANK-3"], set(), True)
        and not SW.may_offer(uq["A-CHK-LOGRANK-3"], {"opt-in:lean"}))
good = (unf and opened and UN.done(uq["A-CHK-LOGRANK-2"]) and UN.lean_checked(uq["A-LEAN-FACTOR13-1"]) and gate
        and UN.priority(uq["A-CHK-LOGRANK-3"]) < UN.DEFAULT_PRIORITY["ask-generate"]
        and "recompiled and faithful" in "\n".join(BD.outside(uq)) and "Gap: `A-CHK-LOGRANK-2`" in "\n".join(BD.outside(uq)))
print("ok   outside claims: checks need their place, sources or program; a Lean proof counts only after someone else "
      "recompiles it; Lean units go only to --formalize" if good else
      f"FAIL outside claims unf={unf} opened={opened} gate={gate} checked={UN.lean_checked(uq['A-LEAN-FACTOR13-1'])}")
if not good: FAILS.append(("outside-claims", "", ""))
# --- legibility review: someone who did not do a unit reads its explanations, quotes what is unclear, adds their own ---
rv = lambda **ch: {"reviews": [dict({"handle": "bob", "clear": "Partly",
                   "unclear": [{"quote": "written for an expert in the field", "why": "It never says which step carries the weight."}],
                   "faithful": "Yes", "note": "The record ran the searches it lists and the explanation matches them."}, **ch)],
                   "legibility": {"reader": "a combinatorialist", "text": "My own account of the research record, for the same expert. " * 6}}
put("Q-LEG-RES-1-1", "bob", rv(), "REJECTED")                                              # reviewing your own explanation
put("Q-LEG-RES-1-1", "frank", dict(rv(), reviews=[]), "REJECTED")                           # no review
put("Q-LEG-RES-1-1", "frank", rv(handle="carol"), "REJECTED")                              # reviews the wrong record
put("Q-LEG-RES-1-1", "frank", rv(unclear=[{"quote": "words that are not in the explanation", "why": "x" * 30}]), "REJECTED")
put("Q-LEG-RES-1-1", "frank", rv(unclear=[]), "REJECTED")                                  # Partly needs a quoted part
put("Q-LEG-RES-1-1", "frank", rv(clear="Mostly"), "REJECTED")
put("Q-LEG-RES-1-1", "frank", dict(rv(), legibility=LEG), "REJECTED")                      # copies the explanation it reviews
put("Q-LEG-RES-1-1", "frank", rv())
uq = UN.load_all()
tr = SW.chain_text("Q-ADV-1-1", uq)
old = json.load(open(f"{R}/ask/submissions/Q-VER-1-1-1/carol.json")); old.pop("legibility")
json.dump(old, open(f"{R}/ask/submissions/Q-VER-1-1-1/carol.json", "w"))
good = (UN.review_id("Q-RES-1-1") == "Q-LEG-RES-1-1" and UN.review_id("A-CHK-X-2") == "A-LEG-CHK-X-2"
        and UN.review_id("V-LR-BOOK-2014") == "Q-LEG-V-LR-BOOK-2014"
        and uq["Q-LEG-RES-1-1"]["distinct_from_units"] == ["Q-RES-1-1"] and uq["Q-LEG-RES-1-1"]["inputs"]["handles"] == ["bob"]
        and uq["Q-LEG-RES-1-1"]["inputs"]["chain"] == ["Q-GEN-1"] and uq["A-LEG-CHK-LOGRANK-2"]["type"] == "answer-legibility"
        and not any(k.startswith("A-LEG-PIECE") or k.startswith("Q-LEG-LEG") for k in uq)
        and not UN.reviewable(uq["Q-VER-1-1-1"])                         # a record without an explanation opens no review
        and tr.index("== Q-GEN-1") < tr.index("== Q-RES-1-1") < tr.index("legibility review by @frank") < tr.index("== Q-ADV-1-1")
        and "It never says which step carries the weight." in tr)
print("ok   legibility review: never by the unit's own contributors, quotes exactly, its own explanation appended; the "
      "chain reads from the question down" if good else "FAIL legibility review\n" + tr[:2000])
if not good: FAILS.append(("legibility-review", "", ""))

# --- conjectures (CONJECTURES.md): seed -> draft -> research -> two adversaries -> judge; each test refuses as it should ---
json.dump({"seeds": [{"id": "TST", "source": "settled family", "domain": "Mathematics — combinatorics",
                      "what": "The values of a test sequence a(n) for n = 1 to 40, computed by two programs.",
                      "read": "answer/results.json", "added_by": "selftest-maintainer", "produced_by": ["zed"]}]},
          open(f"{R}/ask/conjecture-seeds.json", "w"))
adv()
cj = lambda **ch: dict({"statement": "For every integer n >= 1, a(n) equals the number of divisors of n squared, exactly.",
                        "headline": "The test sequence counts the divisors of n squared.", "kind": "universal",
                        "domain": "Mathematics — number theory", "depth": depth,
                        "evidence": [{"type": "computation", "covers": "a(n) for every n from 1 to 30, two programs", "source": "answer/results.json"},
                                     {"type": "proven case", "covers": "n prime, where both sides equal 3, proved directly", "source": "arxiv:0706.4420"}],
                        "beyond_the_evidence": "Every n above 40, where nothing has been computed or proved at all.",
                        "held_out": {"found_on": "n from 1 to 30, the first part of the data", "kept_back": "n = 31 to 40",
                                     "prediction": "a(n) = d(n^2) for each of n = 31 to 40", "result": "Held",
                                     "how_checked": "compared against the two programs' values for n = 31 to 40"},
                        "refuted_by": "Any n with a(n) different from d(n^2), found by direct computation of both sides.",
                        "if_true": "The sequence has a closed form and its growth follows that of the divisor function.",
                        "if_false": "The sequence is not multiplicative in this way and needs another description."}, **ch)
put("Q-CJ-TST-1", "zed", {"conjectures": [cj()]}, "REJECTED")                                         # produced the seed's data
put("Q-CJ-TST-1", "amy", {"conjectures": [cj()] * 3}, "REJECTED")                                     # more than two
put("Q-CJ-TST-1", "amy", {"conjectures": []}, "REJECTED")                                             # none, with no reason
put("Q-CJ-TST-1", "amy", {"conjectures": [cj(evidence=[cj()["evidence"][0]])]}, "REJECTED")           # only a fit (C3)
put("Q-CJ-TST-1", "amy", {"conjectures": [cj(held_out=dict(cj()["held_out"], result="Failed"))]}, "REJECTED")
put("Q-CJ-TST-1", "amy", {"conjectures": [cj(headline="word " * 30)]}, "REJECTED")                   # headline too long
put("Q-CJ-TST-1", "amy", {"conjectures": [cj(), cj(held_out=dict(cj()["held_out"], result="Open"))]})
adv()
qs = [{"query": f"divisors of n squared sequence query {k}", "returned": "nothing that states this identity"} for k in range(8)]
cite = lambda t: {"id": "arxiv:0706.4420", "first_author": "Brown", "year": 2007, "title": t}
near = [{"citation": cite("Some functions related to van der Waerden numbers"), "states": "values of G, M and w* for small s",
         "relation": "neighbour", "difference": "a different function entirely"}] * 3
res = lambda **ch: dict({"c0": {"depth": depth, "quantifiers_explicit": True, "note": "every quantifier is written out in the statement"},
                         "c1": {"falsifiable": "Yes", "how": "one n with a(n) different from d(n^2) would refute it"},
                         "c2": {"queries": qs, "nearest": near, "outcome": "Not found"},
                         "c5": {"ambition": 2, "if_yes": "The sequence gets a closed form that people would use.",
                                "if_no": "The sequence needs a new description, which is itself a finding."},
                         "recommended": "Proceed", "reason": "Every test passed and the statement was not found in print."}, **ch)
put("Q-CJR-TST-1-1", "amy", res(), "REJECTED")                                                        # the drafter
put("Q-CJR-TST-1-1", "ben", res(c5=dict(res()["c5"], ambition=1)), "REJECTED")                       # Proceed below ambition 2
put("Q-CJR-TST-1-1", "ben", res(c2=dict(res()["c2"], outcome="Known theorem")), "REJECTED")          # a known theorem is Reject
put("Q-CJR-TST-1-1", "ben", res(c2=dict(res()["c2"], nearest=[dict(near[0], relation="same statement")] * 3)), "REJECTED")
put("Q-CJR-TST-1-1", "ben", res(c2=dict(res()["c2"], queries=qs[:7])), "REJECTED")
put("Q-CJR-TST-1-1", "ben", res())
put("Q-CJR-TST-1-2", "ben", res(c2=dict(res()["c2"], outcome="Published conjecture"), recommended="Route",
                               reason="The statement is a published conjecture, so it goes to the open problems."))
adv()
uq = UN.load_all()
ad = lambda **ch: dict({"restatement": "a(n) is the divisor count of n squared for every positive integer n",
                        "held_out": {"rechecked": "Holds", "how": "my own program recomputed a(n) and d(n^2) for n = 31 to 40"},
                        "counterexample": {"method": "computed both sides with my own program", "range": "n up to 10^5", "found": False},
                        "proof_attempt": {"outcome": "No proof in budget", "argument": "Multiplicativity of a(n) is not known, so the reduction to prime powers stalls."},
                        "known_kill": {"found": False}, "fitted": "No", "fitted_note": "it holds well outside the range it was found on",
                        "recommended": "Standing"}, **ch)
put("Q-CJA-TST-1-1", "ben", ad(), "REJECTED")                                                         # the researcher
put("Q-CJA-TST-1-1", "cat", ad(counterexample={"method": "computed both sides with my own program", "range": "n up to 10^5",
                                               "found": True, "witness": "n = 4096"}), "REJECTED")   # a counterexample, yet Standing
put("Q-CJA-TST-1-1", "cat", ad(proof_attempt={"outcome": "Proved", "argument": "x" * 50}), "REJECTED") # a one-page proof is a lemma
put("Q-CJA-TST-1-1", "cat", ad())
put("Q-CJA-TST-1-1", "dan", ad(fitted="Unsure", fitted_note="the range is short for a divisor-type identity"))
adv()
uq = UN.load_all()
put("Q-CJJ-TST-1-1", "dan", {"status": "Standing", "reason": "x" * 50, "strongest_remaining_objection": "x" * 30}, "REJECTED")
put("Q-CJJ-TST-1-1", "selftest-maintainer", {"status": "Standing", "reason": "Every test passed, both adversaries found nothing.",
                                             "strongest_remaining_objection": "The computation reaches only 10^5."})
good = (uq["Q-CJ-TST-1"]["distinct_from_handles"] == ["zed"] and uq["Q-CJ-TST-1"]["type"] == "ask-conjecture"
        and "Q-CJA-TST-1-1" in uq and uq["Q-CJA-TST-1-1"]["replicas"] == 2
        and uq["Q-CJA-TST-1-1"]["distinct_from_units"] == ["Q-CJ-TST-1", "Q-CJR-TST-1-1"]
        and "Q-CJA-TST-1-2" not in uq and "Q-CJJ-TST-1-2" in uq                    # a routed conjecture goes straight to the judge
        and uq["Q-CJJ-TST-1-1"]["maintainers_only"] and "Q-LEG-CJ-TST-1" in uq
        and UN.priority(uq["Q-CJJ-TST-1-1"]) < UN.priority(uq["Q-CJA-TST-1-1"]) < UN.priority(uq["Q-CJR-TST-1-2"]) < UN.priority(uq["Q-CJ-TST-1"]))
print("ok   conjectures: a seed opens a draft; research, two adversaries and a maintainer's verdict follow; each test "
      "refuses a record that skips it" if good else "FAIL conjectures")
if not good: FAILS.append(("conjectures", "", ""))
print()
print("SELFTEST PASSED" if not FAILS else f"SELFTEST FAILED: {len(FAILS)} unexpected verdicts")
sys.exit(1 if FAILS else 0)
