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

# What support could have known on the day

Written 1 Jan 2027. The archive records when a rule was **indexed**, not when customers could first read it. So `published.json` adds **invented** publication dates for the 16 fictional records. A record's end date counts only once its replacement was published. `knowable.json` holds 12 dated questions, each with the day it was asked, the travel date and two expected answers: what the archive says today, and what was knowable on the day. The wording reuses phrasings the classifier already handles, so only dates are tested. `knowable.py` leaves `policy.py` unchanged.

| View | Matches the hand-written answer |
|---|---:|
| Archive today (released date-aware) | 12 of 12 |
| Knowable on the day | 12 of 12 |
| Indexed date used as if it were publication | agrees with knowable in 7 of 12 |

The archive today gives a different answer from what was knowable in 6 of 12 cases. A review that used today's archive would mark four correct answers as wrong. On 1 May, for example, £5 was the only published fare (K01, K05, K07, K09). It would also blame support for a conflict nobody could see yet (K03), and expect an answer before anything was published (K12).

The indexed date is a poor stand-in. Its view keeps today's end dates, and it misses rules that were published long before the index picked them up again. B14 was public from December 2024 but indexed again only on 10 June 2026.

Limits: the publication dates are made up, the 12 cases reuse known wording, and one person wrote both the rules and the answers.

# The wrong-quote fix, and whether it generalises

Written 1 Jan 2027. The three wrong quotes (X23, X27, X28) share a cause: the question names a covered topic but asks something else. The fix is data only. `data/training.json` gets a sixth label, `other`, with six examples written from those three cases (damage, left luggage, compensation). A question nearest to `other` has no topic anchor to authorise an answer, so it is handed off. `policy.py` and the browser engine are unchanged.

Before the fix, 11 held-back cases were written and committed (`heldback/cases.json`, commit 40b7363): six out-of-scope questions in new words (theft, lost property, a complaint, an injury, station parking) and five in-scope controls containing words a fix might wrongly block. The fix was then tuned only on development cases and run once on the held-back set.

| Set | Before | After |
|---|---:|---:|
| Released 24 cases (date-aware) | 24 | 24 |
| 16 language probes | 16 | 16 |
| 28 challenge cases (date-aware), now development | 20 | 23 |
| Held-back out-of-scope, answered correctly | 0 of 6 | 1 of 6 |
| Held-back out-of-scope, wrong rule quoted | 6 of 6 | 4 of 6 |
| Held-back controls still answered | 4 of 5 | 4 of 5 |

The fix mostly memorises. It catches station parking (H06, close to "left luggage at the station") and turns the injured-dog question (H05) into a handoff, though for the wrong reason. Theft, lost property, a Wi-Fi complaint and a lost-property office still get a quoted rule. H07 ("bike space if I board at the station") was an unnecessary handoff before the fix and still is.

So a keyword classifier cannot recognise a new kind of problem from a few examples. The honest options are a reject class trained on many real out-of-scope questions, or a second check that the quoted rule answers what was asked. Both need real questions, which this project does not have. The held-back cases are now development cases too; `heldback/after-fix.json` keeps the single run.
