#!/usr/bin/env python3
"""The maintainer trial: a dated, labelled exception to the rule that nobody checks their own work.

    python3 verify/trial.py          say whether the trial is open, for whom and until when

verify/trial.json names the handles that are ONE person (the maintainer's accounts) and the last day of the trial.
Outside the trial those handles are refused each other's work exactly as one handle is refused its own. During it,
one of them may take a unit that checks a record of theirs, if and only if:

- the record says "maintainer_trial": true, so the board and the site can mark it for good;
- the record names a model whose family the checker knows, and that family differs from the family of each of
  their own records that WROTE what the unit checks: the question (ask-generate) or the answer (answer-attempt,
  answer-formalize). Where the unit checks neither, it must differ from every record of theirs that it checks;
- the unit is not an answer-reproduce or answer-piece unit: the count of outside confirmations of a result stays a
  count of other people.

The model name is the contributor's own report; the checker compares what the records say. Standard library only.
"""
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABEL = "maintainer trial"
NEVER = ("answer-reproduce", "answer-piece")
AUTHORING = ("ask-generate", "answer-attempt", "answer-formalize")
FAMILIES = (("Anthropic", r"claude|anthropic|opus|sonnet|haiku|fable|mythos"),
            ("OpenAI", r"gpt|openai|chatgpt|codex|\bo[1-9]\b|\bo[1-9]-"),
            ("Google", r"gemini|google|gemma|palm"),
            ("xAI", r"grok|xai"),
            ("Meta", r"llama|meta-"),
            ("Mistral", r"mistral|mixtral|codestral"),
            ("DeepSeek", r"deepseek"),
            ("Alibaba", r"qwen|alibaba"))


def family(model):
    """The maker of a model, from the name a record gives: 'Anthropic', 'OpenAI', ... or None if it is not known."""
    m = str(model or "").strip().lower()
    for name, pat in FAMILIES:
        if re.search(pat, m):
            return name
    return None


def load(root=ROOT):
    path = os.path.join(root, "verify", "trial.json")
    if not os.path.exists(path):
        return {"handles": [], "until": "", "label": LABEL}
    with open(path) as f:
        t = json.load(f)
    t["handles"] = [str(h) for h in t.get("handles", [])]
    return t


def person(handle, root=ROOT):
    """Every handle that is the same person as this one (itself included)."""
    hs = load(root)["handles"]
    return set(hs) if handle in hs else {handle}


def is_open(handle, root=ROOT, today=None):
    t = load(root)
    today = today or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    return handle in t["handles"] and bool(re.match(r"^\d{4}-\d{2}-\d{2}$", t.get("until", ""))) and today <= t["until"]


def _subs(root, uid):
    d = os.path.join(root, "answer" if uid.startswith("A-") else "ask", "submissions", uid)
    out = {}
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if n.endswith(".json"):
            try:
                with open(os.path.join(d, n)) as f:
                    out[n[:-5]] = json.load(f)
            except Exception:
                out[n[:-5]] = {}
    return out


def _type(root, uid):
    try:
        with open(os.path.join(root, "answer" if uid.startswith("A-") else "ask", "queue", uid + ".json")) as f:
            return json.load(f).get("type", "")
    except Exception:
        return ""


def conflicts(unit, handle, root=ROOT):
    """Every way this handle taking this unit would be a person checking their own work. A list of
    {"unit", "handle", "type", "model"}; "unit" is None where the unit bars a handle that has no record (the author
    of a suggested question)."""
    me = person(handle, root)
    out = []
    deps = list(unit.get("distinct_from_units", []))
    for dep in deps:
        for h, r in _subs(root, dep).items():
            if h in me:
                out.append({"unit": dep, "handle": h, "type": _type(root, dep), "model": r.get("model")})
    for h, r in _subs(root, unit["id"]).items():          # a second record on one unit under another account
        if h in me and h != handle:
            out.append({"unit": unit["id"], "handle": h, "type": unit.get("type", ""), "model": r.get("model")})
    barred = list(unit.get("distinct_from_handles", []))
    if unit.get("type", "").endswith("-legibility"):
        rid = unit.get("inputs", {}).get("reviewed_unit")
        for h in unit.get("inputs", {}).get("handles", []):
            if h in me and not any(c["unit"] == rid and c["handle"] == h for c in out):
                out.append({"unit": rid, "handle": h, "type": _type(root, rid),
                            "model": _subs(root, rid).get(h, {}).get("model")})
    for h in barred:
        if h in me:
            out.append({"unit": None, "handle": h, "type": "", "model": None})
    return out


def refusal(c, handle):
    who = "you" if c["handle"] == handle else f"your other account @{c['handle']}"
    if c["unit"] is None:
        return "independence: this unit checks your own work, so another contributor must take it"
    return f"independence: {who} submitted {c['unit']}, which this unit checks, so another contributor must take it"


def check(rec, unit, handle, errs, root=ROOT, today=None):
    """The independence rule, with the trial. Appends to errs; returns True if the record is a trial record."""
    cs = conflicts(unit, handle, root)
    marked = rec.get("maintainer_trial")
    if not cs:
        if marked is not None:
            errs.append("maintainer_trial: only a record on a unit that checks the maintainer's own work carries this; "
                        "remove the field")
        return False
    if not is_open(handle, root, today):
        errs.extend(dict.fromkeys(refusal(c, handle) for c in cs))
        return False
    t = load(root)
    if unit.get("type") in NEVER:
        errs.append(f"independence: the {LABEL} does not cover {unit.get('type')} units; the outside confirmations of "
                    "a result must come from other people")
        return False
    if marked is not True:
        errs.append(f'maintainer_trial: this unit checks your own work, which is allowed until {t["until"]} only as a '
                    f'{LABEL}; add "maintainer_trial": true so the record is marked as one')
    fam = family(rec.get("model"))
    if fam is None:
        errs.append(f"model: a {LABEL} record must name a model whose maker the checker knows "
                    f"({', '.join(n for n, _ in FAMILIES)}); a person without a model cannot check their own work")
        return True
    wrote = [c for c in cs if c["type"] in AUTHORING] or cs
    for c in wrote:
        if c["model"] and family(c["model"]) == fam:
            errs.append(f"model: {c['unit']} was done with {c['model']} ({fam}); a {LABEL} check of it must use a "
                        "model from a different maker")
    return True


if __name__ == "__main__":
    t = load()
    if not t["handles"]:
        print("No trial is configured.")
    else:
        state = "open" if is_open(t["handles"][0]) else "closed"
        print(f"The {t.get('label', LABEL)} is {state}: {', '.join('@' + h for h in t['handles'])}, until {t['until']} (UTC).")
