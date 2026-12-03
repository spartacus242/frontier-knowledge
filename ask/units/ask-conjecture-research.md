# ask-conjecture-research: tests C0, C1, C2 and C5 on one conjecture

**Input:** `inputs.conjecture`, one draft from an ask-conjecture record. **Replicas:** 1. **Independence:** not the
drafter. **Cost:** like ask-research: 8 to 20 web searches and an hour or two of agent time.

Follow `CONJECTURES.md`, tests C0, C1, C2 and C5. The question that matters most is C2: is this already a theorem,
already refuted, or already someone's published conjecture? Search for the statement and for its negation, in the
field's own notation and in plain words, and search OEIS with the actual numbers for anything numeric.

```json
"c0": {"depth": {"object_test": "The answer would be a fact about ...", "deletion_test": "...", "result": "Pass | Fail"},
       "quantifiers_explicit": true, "note": "what you checked about the statement's wording"},
"c1": {"falsifiable": "Yes | No", "how": "what result would count against it, and whether it could be found"},
"c2": {"queries": [{"query": "...", "returned": "one line on what came back"}],
       "nearest": [{"citation": {"id": "doi:... | arxiv:... | url:...", "first_author": "Surname", "year": 2019, "title": "..."},
                    "states": "what that source states, in its own terms",
                    "relation": "same statement | implies it | implied by it | contradicts it | neighbour",
                    "difference": "how the conjecture differs from it"}],
       "outcome": "Not found | Known theorem | Known false | Published conjecture"},
"c5": {"ambition": 2, "if_yes": "what would change if it is true", "if_no": "what would change if it is false"},
"bears_on": [],
"recommended": "Proceed | Reject | Route",
"reason": "which test decided it"
```
At least 8 distinct queries and 3 nearest sources. Proceed needs every test passed: depth Pass, falsifiable Yes,
outcome Not found, Ambition 2 or more. Known theorem or Known false is Reject; Published conjecture is Route. Keep,
correct or drop the drafter's `bears_on` links as ask-research does; only yours travel on.
