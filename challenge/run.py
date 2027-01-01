"""Score the new synthetic challenge set against policy.py without changing it.

Run from the repository root: python challenge/run.py
Writes challenge/baseline.json, or the file named as the first argument. Nothing here feeds back into training.
"""
from __future__ import annotations
import hashlib, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import policy  # noqa: E402

HANDOFFS = ("unknown", "ambiguous", "gap", "conflict")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def near_duplicates(cases, training, dev_cases, probes):
    pool = [("training/" + t, q) for t, qs in training.items() for q in qs]
    pool += [("case " + c["id"], c["question"]) for c in dev_cases]
    pool += [("probe", q) for q, _ in probes]
    out = {}
    for case in cases:
        toks = policy.tokens(case["question"])
        best = max(pool, key=lambda p: jaccard(toks, policy.tokens(p[1])))
        score = jaccard(toks, policy.tokens(best[1]))
        exact = " ".join(policy.words_in(case["question"])) == " ".join(policy.words_in(best[1]))
        out[case["id"]] = {"closest": best[0], "text": best[1], "token_jaccard": round(score, 3),
                           "exact_after_normalising": exact, "flag": exact or score >= 0.8}
    return out


def failure_kind(case, pred, catalog):
    """Separate the four kinds of error the brief asks for."""
    expected, actual = case["expected"], pred["decision"]
    exp_doc = catalog.get(expected)
    if exp_doc and pred["topic"] != exp_doc["topic"]:
        return "classifier"
    if expected in ("unknown", "ambiguous") and pred["topic"] not in ("unknown", "ambiguous"):
        return "classifier"
    if exp_doc and expected not in pred["matched"]:
        return "retrieval"
    if actual in catalog and not policy.active(catalog[actual], case["date"]):
        return "expired_citation"
    return "decision"


def main():
    data = policy.build()
    model, policies = data["model"], data["policies"]
    catalog = {p["id"]: p for p in policies}
    spec = json.loads((ROOT / "challenge" / "cases.json").read_text(encoding="utf8"))
    cases = spec["cases"]
    for c in cases:
        if c["expected"] not in catalog and c["expected"] not in HANDOFFS:
            raise SystemExit("unrecognised reference in " + c["id"])
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    inputs = {"commit": head, **{f"data/{n}.json": sha(ROOT / "data" / f"{n}.json")
                                 for n in ("training", "policies", "cases", "probes")},
              "policy.py": sha(ROOT / "policy.py"), "challenge/cases.json": sha(ROOT / "challenge" / "cases.json")}
    report = {"inputs": inputs, "label": "new synthetic challenges", "strategies": {}}
    for strategy in ("latest", "effective"):
        rows = []
        for case in cases:
            try:
                pred = policy.decide(case, policies, model, strategy)
            except Exception as exc:  # keep the failure, never drop the case
                rows.append({"id": case["id"], "outcome": "error", "error": repr(exc)})
                continue
            g = policy.grade(case, pred, catalog)
            row = {"id": case["id"], "group": case["group"], "expected": case["expected"],
                   "decision": pred["decision"], "topic": pred["topic"], "matched": pred["matched"],
                   "valid": pred["valid"], "similarity": pred["similarity"], **g}
            if g["outcome"] != "pass":
                row["kind"] = failure_kind(case, pred, catalog)
            rows.append(row)
        passed = sum(r["outcome"] == "pass" for r in rows)
        report["strategies"][strategy] = {"total": len(rows), "passed": passed, "rows": rows}
    report["near_duplicates"] = near_duplicates(cases, policy.load("training"), data["cases"], policy.load("probes"))
    (ROOT / "challenge" / (sys.argv[1] if len(sys.argv) > 1 else "baseline.json")).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    for s, r in report["strategies"].items():
        print(s, r["passed"], "/", r["total"])
        for row in r["rows"]:
            if row["outcome"] != "pass":
                print("  ", row["id"], row.get("group"), "expected", row.get("expected"), "got", row.get("decision"),
                      "topic", row.get("topic"), row.get("kind"), row.get("error", ""))
    print("near-duplicates flagged:", [k for k, v in report["near_duplicates"].items() if v["flag"]])


if __name__ == "__main__":
    main()
