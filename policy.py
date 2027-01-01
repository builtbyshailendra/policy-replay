"""Fit a local intent model, query dated records and compare two release candidates."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from math import log, sqrt
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
STOP = set("how do i we you my your me a the to it is what on per aboard in are will does there can of take for allowed travel train trains with bring much many when long may ticket tickets day included before be and get".split())
LINES = ["Coast", "Summit"]
MIN_SIMILARITY = 0.26
MIN_GAP = 0.105
CASE_IDS = [f"{i:02d}" for i in range(1, 25)]
ALIASES = dict(bag="bags", suitcase="suitcases", bicycles="bicycle", cycles="cycle",
               bikes="bike", cats="cat", pets="pet", dogs="dog", refunds="refund")
ANCHORS = {
    "bags": "suitcases baggage luggage bags",
    "bike": "bicycle bike cycle pushbike",
    "refund": "refund reimbursement money",
    "pet": "pet dog cat",
    "change": "change rebook changing switch amend reschedule move",
    "wifi": "wifi internet wireless",
}
# Context words include stop words (e.g. "train" and "ticket"). They can
# disambiguate a verb without contributing to its similarity score.
REQUIRES = {
    word: "booking bookings ticket tickets train trains departure date reservation reservations".split()
    for word in ("change", "changing", "switch", "amend", "move")
}
REQUIRES["money"] = ["back", "return", "returned"]
# Closed-class words, not topic phrases. A sentence that opens with a subject, has no
# question mark and asks for nothing reports something that happened. A rule can't
# answer it, however well its words match.
SUBJECTS = "a an the my our his her their this someone somebody i we it they".split()
REQUESTS = "need want like know tell please looking wondering".split()


def lexicon():
    return sorted({w for words in ANCHORS.values() for w in words.split()} | set(REQUIRES))


def inflect(word, known):
    """Map an inflected form onto a known topic word: switching -> switch, moved -> move."""
    if word in known:
        return word
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) > len(suffix) + 2:
            base = word[:-len(suffix)]
            for candidate in (base, base + "e", base[:-1] if base[-1:] == base[-2:-1] else None):
                if candidate in known:
                    return candidate
    return word


def load(name):
    return json.loads((ROOT / "data" / (name + ".json")).read_text(encoding="utf8"))


def words_in(text):
    return re.findall("[a-z]+", re.sub(r"wi[- ‐‑]fi", "wifi", text.lower()))


def tokens(text):
    words = words_in(text)
    known = set(lexicon())
    return sorted({inflect(ALIASES.get(w, w), known) for w in words if len(w) > 1 and w not in STOP})


def reports_an_event(question, model):
    words = words_in(question)
    return (len(words) >= 4 and not question.strip().endswith("?") and words[0] in model["subjects"]
            and not set(words) & set(model["requests"]))


def train(rows):
    """A TF-IDF nearest-neighbour classifier, fitted only on labelled examples."""
    examples = [(topic, tokens(text)) for topic in sorted(rows) for text in rows[topic]]
    if not examples or any(not features for _, features in examples):
        raise ValueError("training requires a non-empty feature set for every example")
    counts = Counter(term for _, terms in examples for term in terms)
    weights = {w: (1 + log((1 + len(examples)) / (1 + n))) ** 2 for w, n in sorted(counts.items())}
    return {"examples": examples, "weights": weights, "stop": sorted(STOP),
            "aliases": ALIASES, "anchors": {key: val.split() for key, val in ANCHORS.items()},
            "requires": REQUIRES, "lexicon": lexicon(), "subjects": SUBJECTS, "requests": REQUESTS,
            "threshold": MIN_SIMILARITY, "margin": MIN_GAP}


def classify(question, model):
    weights = model["weights"]
    terms = set(tokens(question))
    norm = sum(weights.get(w, 0) for w in sorted(terms))
    scores = {}
    for label, doc in model["examples"]:
        overlap = sum(weights[w] for w in doc if w in terms)
        similarity = overlap / sqrt(norm * sum(weights[w] for w in doc)) if norm else 0
        scores[label] = max(scores.get(label, 0), similarity)
    ranks = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
    topic, best = ranks[0]
    if reports_an_event(question, model):
        return "unknown", ranks
    # Shared words such as "free" and "reserve" alone are not evidence of a topic.
    context = set(words_in(question))
    evidence = {term for term in terms if term not in model["requires"]
                or context.intersection(model["requires"][term])}
    topics = {k for k, words in model["anchors"].items() if evidence.intersection(words)}
    if len(topics) > 1:
        return "ambiguous", ranks
    if topic not in topics or best < model["threshold"]:
        return "unknown", ranks
    if len(ranks) > 1 and best - ranks[1][1] < model["margin"]:
        return "ambiguous", ranks
    return topic, ranks


def active(row, day):
    return row["from"] <= day and (row["to"] is None or day < row["to"])


def validate(policies, training):
    ids = set()
    for row in policies:
        if not row["id"] or row["id"] in ids or not row["text"].strip():
            raise ValueError("missing or duplicate document")
        ids.add(row["id"])
        if row["line"] not in LINES or row["topic"] not in training:
            raise ValueError("unknown route or topic")
        for value in [row["from"], row["indexed"]] + ([] if row["to"] is None else [row["to"]]):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("date must be YYYY-MM-DD")
        if row["to"] is not None and row["from"] >= row["to"]:
            raise ValueError("invalid policy interval")


def decide(query, policies, model, strategy="effective"):
    day = query["date"]
    if date.fromisoformat(day).isoformat() != day or query["line"] not in LINES:
        raise ValueError("invalid travel date or route")
    if strategy not in ("effective", "latest"):
        raise ValueError("unknown strategy")
    topic, ranks = classify(query["question"], model)
    docs = sorted((p for p in policies if p["topic"] == topic and p["line"] == query["line"]),
                  key=lambda d: (d["indexed"], d["id"]), reverse=True)
    current = [d for d in docs if active(d, day)]
    reason = topic if topic in ("unknown", "ambiguous") else "gap"
    selected = None
    if strategy == "latest" and docs:
        selected = docs[0]
    elif len(current) == 1:
        selected = current[0]
    elif len(current) > 1:
        reason = "conflict"
    return {"topic": topic, "matched": [d["id"] for d in docs],
            "valid": [d["id"] for d in current], "similarity": round(ranks[0][1], 5),
            "decision": selected["id"] if selected else reason,
            "quote": selected["text"] if selected else None}


def grade(case, prediction, catalog):
    """The expected citation comes from the frozen case, independent of the retriever."""
    if prediction is None:
        return {"outcome": "unavailable", "retrieved": None, "current": None, "supported": None}
    expected, actual = case["expected"], prediction["decision"]
    matched = prediction["matched"]
    consistent = len(set(matched)) == len(matched) and all(
        doc in catalog and catalog[doc]["topic"] == prediction["topic"]
        and catalog[doc]["line"] == case["line"] for doc in matched)
    dates = [doc for doc in matched if doc in catalog and active(catalog[doc], case["date"])]
    consistent = consistent and dates == prediction["valid"]
    target = catalog.get(expected)
    source = catalog.get(actual)
    retrieved = expected in prediction["matched"] if target else None
    current = active(source, case["date"]) and source["line"] == case["line"] if source else None
    supported = actual in prediction["matched"] and source["text"] == prediction["quote"] if source else None
    if source:
        ok = actual == expected and current and supported and dates == [actual]
    else:
        reason = prediction["topic"] if prediction["topic"] in ("unknown", "ambiguous") else (
            "conflict" if len(dates) > 1 else "gap" if not dates else None)
        ok = not target and actual == expected == reason and prediction["quote"] is None
    ok = ok and consistent
    return {"outcome": "pass" if ok else "fail", "retrieved": retrieved,
            "current": current, "supported": supported}


def compare(cases, policies, model, strategy, *, timeout=(), missing=()):
    catalog = {p["id"]: p for p in policies}
    if sorted(c["id"] for c in cases) != CASE_IDS:
        raise ValueError("incomplete or duplicated evaluation cases")
    if not set(timeout) <= set(CASE_IDS) or not set(missing) <= set(catalog):
        raise ValueError("unknown fault injection")
    rows = []
    for case in cases:
        if case["expected"] not in catalog and case["expected"] not in ("ambiguous", "gap", "unknown", "conflict"):
            raise ValueError("unrecognized reference")
        observed = None if case["id"] in timeout else decide(
            case, [d for d in policies if d["id"] not in missing], model, strategy)
        rows.append({"id": case["id"], "result": observed, **grade(case, observed, catalog)})
    passed = sum(r["outcome"] == "pass" for r in rows)
    incomplete = sum(r["outcome"] == "unavailable" for r in rows)
    return {"strategy": strategy, "total": len(rows), "passed": passed, "unavailable": incomplete,
            "failed": len(rows) - passed - incomplete,
            "gate": "incomplete" if incomplete else "hold" if passed < len(rows) else "pass",
            "rows": rows}


def build():
    training, policies, cases = [load(k) for k in ("training", "policies", "cases")]
    validate(policies, training)
    model = train(training)
    return {"model": model, "policies": policies, "cases": cases,
            "reports": {key: compare(cases, policies, model, key) for key in ("latest", "effective")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "check", "ask", "eval"])
    parser.add_argument("--question", default="How much to bring a bike?")
    parser.add_argument("--date", default="2026-06-12")
    parser.add_argument("--line", choices=LINES, default="Coast")
    parser.add_argument("--strategy", choices=["latest", "effective"], default="effective")
    parser.add_argument("--timeout", action="append", default=[], metavar="CASE")
    parser.add_argument("--omit", action="append", default=[], metavar="DOCUMENT")
    args = parser.parse_args()
    data = build()
    if args.action in ("build", "check"):
        target = ROOT / "docs" / "bundle.js"
        script = "const replay = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
        if args.action == "check":
            if target.read_text(encoding="utf8") != script:
                sys.exit("Stale bundle. Run python policy.py build and review the diff.")
        else:
            target.write_bytes(script.encode("utf8"))
        for row in data["reports"].values():
            print(row["strategy"], row["passed"], "/", row["total"], row["gate"],
                  [r["id"] for r in row["rows"] if r["outcome"] != "pass"])
        return 0
    if args.action == "ask":
        answer = decide(vars(args), data["policies"], data["model"], args.strategy)
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return 0
    report = compare(data["cases"], data["policies"], data["model"], args.strategy,
                     timeout=args.timeout, missing=args.omit)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return {"pass": 0, "hold": 1, "incomplete": 2}[report["gate"]]


if __name__ == "__main__":
    sys.exit(main())
