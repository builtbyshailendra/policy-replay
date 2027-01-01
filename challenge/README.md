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

# A first fix that didn't generalise (dropped)

On 1 January 2027 a sixth training label, `other`, with six examples written from X23, X27 and X28, fixed those three cases and kept every earlier result. Run once on 11 held-back cases written before it (`heldback/`), it cut wrong quotes only from 6 to 4 of 6. On the four problem reports in a separate frozen discovery set (X15 to X18 there, such as "The Wi-Fi login screen keeps looping."), it fixed none. It memorised its examples, so it was removed. `heldback/after-fix.json` and `after-fix.json` keep what it scored.

# When a correct quote is a bad answer

A passenger whose Wi-Fi login keeps looping doesn't need to hear that Wi-Fi is included. The quote is real and current, and it still doesn't help.

Two general rules, in `policy.py` and the browser engine alike, with no topic phrases:

- **A report isn't a question.** A sentence of four or more words that opens with a subject word (a, the, my, I, someone...), has no question mark and asks for nothing (no need, want, please...) reports something that happened. No rule is quoted; it goes to a person.
- **Inflected verbs count.** An -ing or -ed form maps onto a known topic word: switching to switch, amending to amend, moved to move.

Each rule had a failing test first (`test_answerability.py`), written from the frozen discovery set's wording. 20 fresh cases were then frozen before any code changed (`p01-fresh/cases.json`, commit 7fef108) and run once after the candidate was committed (`p01-fresh/after.json`).

| Set | Before (a5f7fa4) | After |
|---|---:|---:|
| Released 24 cases, date-aware | 24 | 24 |
| 16 language probes, date-aware | 16 | 16 |
| Latest-index control: 24 cases / 16 probes | 16 / 13 | 16 / 13 |
| Frozen discovery set (20), date-aware, now development | 15 | 20 |
| **Fresh P01 cases (20), run once** | **9** | **19** |
| of which problem reports handed off | 2 of 10 | 10 of 10 |
| of which entitlement questions answered | 7 of 8 | 7 of 8 |
| of which inflected verbs answered | 0 of 2 | 2 of 2 |

No entitlement question lost its answer. The one miss, "How many bags come with a ticket?" (F16), was a near-tie handoff before the change too.

What it still gets wrong:

- **A report phrased as a question is still quoted.** "My bicycle was damaged in the rack, who do I contact?" gets the £9 fare, and so do the held-back theft and lost-property questions. The rule only looks at the form of the sentence.
- **The fresh reports share the form the rule looks for.** They were written before the code, but by someone who knew the failure, so 10 of 10 is an upper bound.
- **A noun phrase that opens with "the" or "my" and has four words or more**, such as "My bike fee on Coast", would be handed off. None of the 98 earlier entries looks like that, but real users might type it.

# Corrections, reindexing and two audit scores

`knowable.py` above knows when a record first appeared, not that its text changed. `history/` replaces the two date files with one event log (publish, correct, end, reindex), each event carrying the day it became readable, and adds one ticket with a publication, a correction, a reindex and a late retroactive correction. The ticket and its expected answers were committed before the reader. Results are in the main [README](../README.md#which-answer-could-support-have-known) and `history/results.json`.
