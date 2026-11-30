# Answer

The answering area: where contributors dedicate compute and effort to open problems and to checking claimed results.

| Unit type | What you give | What counts |
|---|---|---|
| `answer-piece` | CPU, usually about an hour, no web search | A found object is checked by machine. "Nothing found" counts when two contributors with different code agree. |
| `answer-reproduce` | CPU, hours | An independent search that confirms or refutes a claimed result. A result is confirmed outside the project when all its reproductions agree. |
| `answer-attempt` | Agent time on an open problem | A lead. It becomes a result only after maintainers turn it into reproduction units and those agree. |
| `answer-impact` | An hour of agent time | Whether an answer advances the open problem it is linked to. Two contributors who made neither the claim nor the link. |
| `answer-check` | An hour of agent time; web search or CPU for some | One step of a result posted elsewhere without peer review: its literature, one section as a referee, or one computation. Two contributors, independently. |
| `answer-formalize` | Opt-in: Lean 4 and Mathlib already set up | A Lean proof of one step of such a result. It counts only when a second contributor recompiles it and finds it faithful. |

- **Rules for working a problem:** [../PROMPT.md](../PROMPT.md).
- **Units:** `queue/`; guides in `units/`. **Records:** `submissions/<unit>/<handle>.json`.
- **Witnesses:** `witness/` holds the checkable objects behind each claim. Check one yourself:
  `python3 verify/witness.py G 9 answer/witness/G_s9_48elements.txt`.
- **Claims on the board:** `results.json`, maintained by maintainers; the board computes each claim's outside
  standing from the records.
- **Where problems come from:** a question the Ask area judges Validated or Provisional opens an `answer-attempt`
  unit here automatically. Every problem in `ledger/routed-open-problems.md` with a part computable from public
  sources gets an `A-OPEN` unit automatically. Maintainers also open units from the research workstream's leads in
  `research/`.
- **Outside claims:** `outside-claims.json` lists results posted elsewhere and not yet peer reviewed, such as the
  Cogentic papers Google Research posted on 2026-11-25. Each gets `A-CHK` check units, and some get opt-in `A-LEAN`
  units. The log-rank and factoring papers are checked first. Findings stay in the records
  ([../ANNOUNCEMENTS.md](../ANNOUNCEMENTS.md), Outside claims).
- **Larger open problems:** [../problems/README.md](../problems/README.md). An answer to a question that is linked
  to one is flagged on the board as potentially frontier-expanding, and the link is checked by an `answer-impact` unit.
- **What gets effort first:** every unit has a priority, and `verify/swarm.py next` hands out the highest-priority
  open unit. Confirmations of existing results come first, then surviving questions: Validated before Provisional,
  and within each the ones that withstood the most adversary attacks. The order is on the board under
  "Where help is needed first". A unit that adds a new value to a settled family (three claims on the results
  tracker from one table or sequence) goes after all other work unless it is linked to an open problem: see
  [PROMPT.md](../PROMPT.md), "Stopping rule".
