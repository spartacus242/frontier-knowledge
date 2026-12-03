#!/usr/bin/env python3
"""Run the conjecture pilot in a throwaway copy of the repository, never on the live queue.

    python3 ledger/conjecture-pilot-2026-12-03/run.py            check every record and print what opens next
    python3 ledger/conjecture-pilot-2026-12-03/run.py unit ID     print the unit ID as the pipeline would open it

Records live in records/<unit>/<handle>.json without statement_sha256; this script fills it in from the unit, places
them in the copy's ask/submissions/, runs verify/check.py on each and advances the copy's queue between rounds.
"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
R = os.path.join(tempfile.mkdtemp(), "repo")
shutil.copytree(SRC, R, ignore=shutil.ignore_patterns(".git"))
with open(os.path.join(R, "ask", "conjecture-seeds.json"), "w") as f:
    json.dump({"seeds": json.load(open(os.path.join(HERE, "seeds.json")))["seeds"]}, f)
with open(os.path.join(R, "MAINTAINERS"), "a") as f:
    f.write("\npilot-judge\n")


def advance():
    out = subprocess.run([sys.executable, "-I", os.path.join(R, "verify", "units.py"), "advance"], capture_output=True, text=True)
    return [u for u in out.stdout.split() if u.startswith("Q-CJ")]


def unit(uid):
    p = os.path.join(R, "ask", "queue", uid + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


placed, opened = set(), advance()
while True:
    progress = False
    for uid in sorted(os.listdir(os.path.join(HERE, "records"))):
        u = unit(uid)
        if u is None:
            continue
        for n in sorted(os.listdir(os.path.join(HERE, "records", uid))):
            if (uid, n) in placed or not n.endswith(".json"):
                continue
            rec = json.load(open(os.path.join(HERE, "records", uid, n)))
            rec["statement_sha256"] = u["statement_sha256"]
            d = os.path.join(R, "ask", "submissions", uid)
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, n)
            json.dump(rec, open(p, "w"), indent=1, ensure_ascii=False)
            r = subprocess.run([sys.executable, "-I", os.path.join(R, "verify", "check.py"), p], capture_output=True, text=True)
            print(r.stdout.strip().replace(R + os.sep, ""))
            if r.returncode:
                os.remove(p)
            placed.add((uid, n))
            progress = True
    new = advance()
    opened += new
    if not progress and not new:
        break
if len(sys.argv) > 2 and sys.argv[1] == "unit":
    print(json.dumps(unit(sys.argv[2]), indent=1, ensure_ascii=False))
else:
    waiting = sorted(u for u in opened if not os.path.isdir(os.path.join(R, "ask", "submissions", u)))
    print("open, with no record yet:", " ".join(waiting) or "none")
shutil.rmtree(os.path.dirname(R))
