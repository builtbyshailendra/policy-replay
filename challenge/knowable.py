"""What could support have known on the day? Compare three views of the same question.

  today     the released date-aware strategy on the archive as it stands now
  knowable  only records published on or before the day the question was asked,
            with an end date only once that end was public (uses published.json)
  indexed   the same, but using the archive's 'indexed' date as if it were publication

Run from the repository root: python challenge/knowable.py   (writes challenge/knowable-results.json)
policy.py is not changed; this builds a filtered record list and calls policy.decide.
"""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import policy  # noqa: E402


def as_of(policies, asked, published):
    rows = []
    for p in policies:
        pub = published[p["id"]]
        if pub["published"] > asked:
            continue
        end_known = pub.get("end_published") and pub["end_published"] <= asked
        rows.append({**p, "to": p["to"] if end_known else None})
    return rows


def as_of_indexed(policies, asked):
    return [p for p in policies if p["indexed"] <= asked]


def main():
    data = policy.build()
    model, policies = data["model"], data["policies"]
    published = json.loads((ROOT / "challenge" / "published.json").read_text())["records"]
    assert set(published) == {p["id"] for p in policies}, "every record needs a publication date"
    cases = json.loads((ROOT / "challenge" / "knowable.json").read_text())["cases"]
    rows, tally = [], {"today": 0, "knowable": 0, "indexed_vs_knowable": 0}
    for c in cases:
        q = {"question": c["question"], "date": c["date"], "line": c["line"]}
        today = policy.decide(q, policies, model)["decision"]
        known = policy.decide(q, as_of(policies, c["asked"], published), model)["decision"]
        indexed = policy.decide(q, as_of_indexed(policies, c["asked"]), model)["decision"]
        row = {"id": c["id"], "asked": c["asked"], "date": c["date"], "today": today, "knowable": known,
               "indexed": indexed, "today_ok": today == c["today"], "knowable_ok": known == c["knowable"],
               "indexed_agrees_with_knowable": indexed == c["knowable"]}
        tally["today"] += row["today_ok"]
        tally["knowable"] += row["knowable_ok"]
        tally["indexed_vs_knowable"] += row["indexed_agrees_with_knowable"]
        rows.append(row)
    differ = [r["id"] for r in rows if r["knowable"] != r["today"]]
    out = {"total": len(rows), **tally, "today_differs_from_knowable": differ, "rows": rows}
    (ROOT / "challenge" / "knowable-results.json").write_text(json.dumps(out, indent=2) + "\n")
    for r in rows:
        print(r["id"], "asked", r["asked"], "travel", r["date"], "| today", r["today"], "| knowable", r["knowable"],
              "| indexed", r["indexed"], "" if r["knowable_ok"] and r["today_ok"] else "<- MISMATCH WITH LABEL")
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    main()
