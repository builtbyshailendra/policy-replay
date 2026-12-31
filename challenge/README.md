# New synthetic challenges for Policy Replay

28 dated support questions written on 31 Dec 2026, after the release at a5f7fa4 and before running the system on them. They are **new synthetic challenges**, not independent data: an assistant wrote them from `data/policies.json`, and nobody outside development reviewed them. Nothing in `policy.py`, the training set or the 24 cases was changed.

Each case has a route, a travel date, the expected source ID or handoff reason, a group and a one-line explanation (`cases.json`).

## How they were chosen

| Group | Cases | What it tests |
|---|---:|---|
| Paraphrase | 8 | Wording not in training, including one misspelling |
| Boundary | 7 | First and last days of a rule, the Coast pet gap, the day Summit's two pet rules overlap, and a travel date before B14 was indexed again |
| Incomplete | 4 | Questions that are too short to answer, and one that is short but clear |
| Conflict | 3 | Two rules in force at once, and two topics in one question |
| Out of scope | 6 | Questions that share a keyword with a covered topic but ask something else |

`run.py` compares each question with all 58 training examples, the 24 cases and the 16 probes, after the same normalisation the classifier uses. Seven cases share every remaining word with an earlier example: X11 to X13, X14, X15, X16 and X19. Those seven reuse wording on purpose to test dates or context, so they say nothing about language coverage. X14 and X15 are exact training sentences.

## Fixed inputs

Commit a5f7fa4. SHA-256 prefixes for every input file are in `baseline.json`. The release numbers were checked again first: latest 16/24 (exit 1), date-aware 24/24 (exit 0), without B21 22/24 (exit 1), timeout on case 01 23/24 incomplete (exit 2). Unit tests pass.

## Baseline, before any change

| Strategy | All 28 | The 21 with new wording |
|---|---:|---:|
| Latest index | 12 | 10 |
| Date-aware | 20 | 13 |

Date-aware by group: paraphrase 4/8, boundary 7/7, incomplete 4/4, conflict 3/3, out of scope 2/6.

Every date-aware failure is a classifier error. None is a retrieval error, an expired citation or a wrong date decision. They split by cost:

- **Wrong answer quoted (3):** X23 bike damage got the £9 fare (B21), X27 station left-luggage got the Summit bag allowance (L01), X28 Wi-Fi compensation got the Wi-Fi rule (W11).
- **Handoff for the wrong reason (1):** X25 assistance dog was handed off as a pet-rule conflict. The outcome is safe but the reason is wrong.
- **Unnecessary handoff (4):** X02 "money for a cancelled trip", X04 "get online", X05 "moving my reservation", X07 "bycicle".

The latest-index strategy adds six expired citations (X01, X09, X11, X12, X14, X16), two conflicts resolved silently (X13, X20) and the same classifier errors.

## What this does not show

These numbers are not an estimate of real support accuracy. The cases are few, written by the same kind of process that built the system, and chosen with knowledge of the rules. A fix tuned on any case here makes that case a development case: it cannot be reported as unseen afterwards.

## Next

A change needs a failing case, the smallest fix and a replay against the same inputs. The cheapest candidate is the three wrong quotes, where a keyword pulls in a rule for a different question. That would need held-back cases written before the fix to say anything about generalisation.
