# Policy Replay

[![Verify Policy Replay](https://github.com/builtbyshailendra/policy-replay/actions/workflows/check.yml/badge.svg)](https://github.com/builtbyshailendra/policy-replay/actions/workflows/check.yml)

**A passenger was quoted £5 for a bicycle space. The correct fare was £9.** Both amounts came from genuine records in the same fictional archive.

[Run the interactive comparison](https://builtbyshailendra.github.io/policy-replay/) · [Read the case labels](data/cases.json) · [Check the grading logic](policy.py)

[![Two citations from a fictional rail company give different fares for the same travel date.](docs/preview.png)](https://builtbyshailendra.github.io/policy-replay/)

## Try it in a minute

Use **Link to this example** to share a built-in case, such as [two conflicting rules](https://builtbyshailendra.github.io/policy-replay/#case-02). Only the public case ID appears in the link. Editing a question clears the previous quote until you compare again.

1. Change the Coast journey from 12 June to 31 May 2026. Both strategies now find the same fare. The old rule was indexed again after its replacement.
2. Choose **Conflicting rules**. Two policies apply to the same route on the same date. Only a human can resolve which to trust.
3. Under **Test suite**, hide B21. Two questions lose their required source. Simulate a timeout and download the report. You can still see every missing execution.

## What the system does

A small supervised text classifier fits a vocabulary and inverse document frequencies on [58 labeled questions](data/training.json). It normalizes common variants, compares binary TF-IDF vectors by cosine similarity, then chooses the nearest example per class. A low score, near tie, missing topic word or multiple topics triggers a handoff, and so does a sentence that reports something that happened rather than asking (see [when a correct quote is a bad answer](challenge/README.md#when-a-correct-quote-is-a-bad-answer)). The [browser](docs/engine.js) runs the model locally with the same weights as Python. There is no remote inference call.

Some words need context. “Can I switch seats?” and “Can I switch trains?” look similar to the classifier. Only the second question has enough evidence for the booking policy. Both engines run the same [16 language probes](data/probes.json) to check cases like this. These development checks are separate from the 24 scored cases.

Both strategies see the same available [16 records](data/policies.json). The baseline picks the most recently indexed match. The candidate filters the same route and topic by **start ≤ travel date < end**, then requires exactly one applicable record. Both quote the chosen source verbatim. This is extractive retrieval. The archive represents what is available today for a retrospective question. Answering what the operator could have known on a particular past date would additionally require publication times.

The grader checks whether the expected record was retrieved, whether the selected citation was in force, whether the quote came from that record, and whether the answer or handoff reason matches the reference. A supported quote can still fail. Inspect a case under **Case log** to see those checks separately.

## Reproduce the release decision

Python 3.12 and Node 24 work without additional packages for the core checks. Run from this directory.

```sh
python -m unittest -v
python policy.py check
node parity.cjs
python policy.py ask --line Coast --date 2026-06-12 --question "How much for a bike?"
python policy.py eval
```

| Run | Passes / fixed 24 | Outcome | Exit |
|---|---:|---|---:|
| `python policy.py eval --strategy latest` | 16 | Hold | 1 |
| `python policy.py eval` | 24 | Pass | 0 |
| `python policy.py eval --omit B21` | 22 | Hold | 1 |
| `python policy.py eval --timeout 01` | 23 | Incomplete | 2 |

The last two commands inject faults. An unavailable case stays in the denominator and blocks release. The CLI returns JSON with the trace for every case. The web app exports those results together with its inputs and citations. Switches only affect the batch comparison.

Run `python policy.py build` after editing fixtures or changing the model. Review the generated diff in `docs/bundle.js`. The CI check rebuilds in memory and fails on drift. The parity check compares every decision and trace field across Python and JavaScript. To run the optional browser smoke test in an isolated environment, install Playwright, run `python -m playwright install chromium`, then `python browser_check.py`.

## Boundaries

These are synthetic regression examples used during development. The 24/24 result is not an estimate of real-world support accuracy. The classifier only covers six English topics, has no independent language understanding and can mistake a shared keyword for intent. For example, an unrelated question about damage to a bicycle can still bring up the fare. Exact citation checks only support verbatim extracts. A real deployment would need reviewed policies, independent evaluation data, review routing and monitoring.

A practical extension would freeze an anonymized test set before changing the model, track the cost of wrong answers separately from unnecessary handoffs, and compare that cost by route.

The rail illustration is original SVG. Local fonts retain their [licenses](docs/fonts-license.txt). Code is MIT licensed. Built with AI coding assistance.
