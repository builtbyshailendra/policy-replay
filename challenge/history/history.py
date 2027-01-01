"""A versioned history of the policy archive, and what support could have known on any day.

Every change is an event with the day it became readable ('recorded'):
  publish   a new record, version 1
  correct   new text or travel dates for a record, next version
  end       the record's last travel date becomes public (no new text)
  reindex   the search index picks records up again; changes nothing anyone can read

state(log, day) replays the events recorded on or before that day. The answer
support could have given is policy.decide on that state; policy.py is unchanged.

Run from the repository root:
  python challenge/history/history.py          # print the ticket, audit and checks
  python challenge/history/history.py --write  # also write results.json and docs/history-data.js
  python challenge/history/history.py --check  # fail if results.json differs from a fresh run
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import policy  # noqa: E402

KINDS = ("publish", "correct", "end", "reindex")
ORDER = {k: i for i, k in enumerate(KINDS)}  # same day: content first, reindex last
TODAY = "2027-01-01"


def base_events(policies, published):
    """The 16 released records as events: first publication, public end date, archive's index date."""
    out = []
    for p in policies:
        pub = published[p["id"]]
        out.append({"recorded": pub["published"], "kind": "publish", "id": p["id"], "line": p["line"],
                    "topic": p["topic"], "from": p["from"], "to": None, "text": p["text"]})
        if p["to"] is not None:
            out.append({"recorded": pub["end_published"], "kind": "end", "id": p["id"], "to": p["to"]})
        out.append({"recorded": p["indexed"], "kind": "reindex", "ids": [p["id"]]})
    return out


def order(events):
    """Sort by the day a change became readable, keeping file order within a day; number them."""
    for e in events:
        if e["kind"] not in KINDS:
            raise ValueError(f"unknown event kind {e['kind']!r}")
        date.fromisoformat(e["recorded"])
    ranked = sorted(enumerate(events), key=lambda ie: (ie[1]["recorded"], ORDER[ie[1]["kind"]], ie[0]))
    return [{**e, "seq": n + 1} for n, (_, e) in enumerate(ranked)]


def load():
    policies = policy.load("policies")
    published = json.loads((ROOT / "challenge" / "published.json").read_text())["records"]
    scenario = json.loads((HERE / "scenario.json").read_text())["events"]
    return order(base_events(policies, published) + scenario)


def state(log, day):
    """Records as anyone could read them on `day`, each with its version and the day that version was recorded."""
    rows = {}
    for e in log:
        if e["recorded"] > day:
            break
        k = e["kind"]
        if k == "publish":
            if e["id"] in rows:
                raise ValueError(f"{e['id']} published twice")
            rows[e["id"]] = {"id": e["id"], "line": e["line"], "topic": e["topic"], "from": e["from"],
                             "to": e["to"], "text": e["text"], "indexed": e["recorded"],
                             "version": 1, "recorded": e["recorded"]}
        elif k in ("correct", "end"):
            if e["id"] not in rows:
                raise ValueError(f"{k} for {e['id']} before it was published")
            r = rows[e["id"]]
            if k == "correct":
                r.update({"from": e["from"], "to": e["to"], "text": e["text"],
                          "version": r["version"] + 1, "recorded": e["recorded"]})
            else:
                r["to"] = e["to"]
            r["indexed"] = e["recorded"]
        else:
            ids = rows if e["ids"] == "all" else e["ids"]
            for i in ids:
                if i in rows:
                    rows[i]["indexed"] = e["recorded"]
    return list(rows.values())


def versions(log, rid):
    """Every version of one record, oldest first, with the end dates it was given."""
    out = []
    for e in log:
        if e.get("id") != rid:
            continue
        if e["kind"] in ("publish", "correct"):
            out.append({"version": len(out) + 1, "recorded": e["recorded"], "from": e["from"],
                        "to": e["to"], "text": e["text"], "reason": e.get("reason")})
        elif e["kind"] == "end":
            out[-1] = {**out[-1], "to": e["to"], "end_recorded": e["recorded"]}
    return out


def label(row):
    return f"{row['id']} v{row['version']}"


# Four ways to decide what the answer should have been on `asked`.

def view_history(log, asked):
    return state(log, asked)


def view_travel_date_only(log, asked):
    """Today's archive, filtered only by travel date: what a review run today would use."""
    return state(log, TODAY)


def view_first_publication(log, asked):
    """Today's text, shown from a record's first publication, with its end once the latest end was public.

    This is the earlier knowable view (knowable.py) applied to this history: it knows when a
    record first appeared, not that its text changed later."""
    now = {r["id"]: r for r in state(log, TODAY)}
    first, end_at = {}, {}
    for e in log:
        if e["kind"] == "publish":
            first[e["id"]] = e["recorded"]
        elif e["kind"] == "end":
            end_at[e["id"]] = e["recorded"]
    rows = []
    for rid, r in now.items():
        if first[rid] > asked:
            continue
        rows.append({**r, "to": r["to"] if end_at.get(rid, "9999") <= asked else None})
    return rows


def view_indexed(log, asked):
    """Today's archive, with the index date used as if it were publication."""
    return [r for r in state(log, TODAY) if r["indexed"] <= asked]


VIEWS = {"history": view_history, "travel_date_only": view_travel_date_only,
         "first_publication": view_first_publication, "indexed": view_indexed}


def answer(log, asked, ticket, model, view="history"):
    rows = VIEWS[view](log, asked)
    q = {"question": ticket["question"], "date": ticket["date"], "line": ticket["line"]}
    got = policy.decide(q, rows, model)
    if got["decision"] not in {r["id"] for r in rows}:
        return {"answer": got["decision"], "quote": None, "recorded": None}
    row = next(r for r in rows if r["id"] == got["decision"])
    return {"answer": label(row), "quote": row["text"], "recorded": row["recorded"]}


def leaked(result, asked):
    """The answer rests on a version nobody could read yet."""
    return result["recorded"] is not None and result["recorded"] > asked


def without(log, pred):
    return order([{k: v for k, v in e.items() if k != "seq"} for e in log if not pred(e)])


def with_extra_reindex(log, days):
    extra = [{"recorded": d, "kind": "reindex", "ids": "all"} for d in days]
    return order([{k: v for k, v in e.items() if k != "seq"} for e in log] + extra)


def days(start, end):
    d, last = date.fromisoformat(start), date.fromisoformat(end)
    while d <= last:
        yield d.isoformat()
        d += timedelta(days=1)


def run():
    model = policy.train(policy.load("training"))
    log = load()
    ticket_doc = json.loads((HERE / "ticket.json").read_text())
    t = ticket_doc["ticket"]
    times = ticket_doc["answer_times"]
    after = ticket_doc["after_control"]
    kcases = json.loads((ROOT / "challenge" / "knowable.json").read_text())["cases"]

    # 1. The ticket at each answer time, in every view.
    ticket_rows = []
    for at in times + [after]:
        row = {"asked": at["asked"], "expected": at["expected"]}
        for v in VIEWS:
            r = answer(log, at["asked"], t, model, v)
            row[v] = {**r, "right": r["answer"] == at["expected"], "leak": leaked(r, at["asked"])}
        ticket_rows.append(row)

    # 2. Measures per view over the three answer times and the 12 earlier dated questions.
    measures = {}
    for v in VIEWS:
        wrong = sum(not r[v]["right"] for r in ticket_rows[:3])
        leaks = sum(r[v]["leak"] for r in ticket_rows[:3])
        k_wrong = k_leaks = 0
        for c in kcases:
            q = {**t, "question": c["question"], "date": c["date"], "line": c["line"]}
            r = answer(log, c["asked"], q, model, v)
            k_wrong += r["answer"].split(" ")[0] != c["knowable"]
            k_leaks += leaked(r, c["asked"])
        measures[v] = {"ticket_wrong": wrong, "ticket_leaks": leaks,
                       "earlier_questions_wrong": k_wrong, "earlier_questions_leaks": k_leaks}

    # 3. Reindexing alone changes no historical answer; the late correction changes none of the three.
    def answers(lg, v):
        out = [answer(lg, at["asked"], t, model, v)["answer"] for at in times]
        for c in kcases:
            q = {"question": c["question"], "date": c["date"], "line": c["line"]}
            out.append(answer(lg, c["asked"], q, model, v)["answer"])
        return out

    variants = {
        "no_reindex_events": without(log, lambda e: e["kind"] == "reindex"),
        "without_the_12_september_reindex": without(log, lambda e: e["kind"] == "reindex" and e["ids"] == "all"),
        "extra_reindex_on_each_answer_day": with_extra_reindex(log, [at["asked"] for at in times]
                                                               + [c["asked"] for c in kcases]),
    }
    reindex = {}
    for v in VIEWS:
        base = answers(log, v)
        reindex[v] = {name: sum(a != b for a, b in zip(base, answers(lg, v))) for name, lg in variants.items()}
    before_control = without(log, lambda e: e["recorded"] == "2026-10-01")
    control = {v: {"changed_by_late_correction": sum(
        answer(before_control, at["asked"], t, model, v)["answer"] != answer(log, at["asked"], t, model, v)["answer"]
        for at in times)} for v in VIEWS}

    # 4. Audit of four recorded agent answers: judged on the day, and judged with a later archive.
    review_day = after["asked"]
    audit = []
    for a in ticket_doc["agent_answers"]:
        on_day = answer(log, a["asked"], t, model, "history")["answer"]
        retro = answer(log, review_day, t, model, "history")["answer"]
        audit.append({"id": a["id"], "asked": a["asked"], "quoted": a["quoted"],
                      "correct_on_the_day": on_day, "contemporaneous": "right" if a["quoted"] == on_day else "wrong",
                      "archive_on_review_day": retro, "retrospective": "right" if a["quoted"] == retro else "wrong"})
    score = {"contemporaneous": {"right": sum(x["contemporaneous"] == "right" for x in audit)},
             "retrospective_on_" + review_day: {"right": sum(x["retrospective"] == "right" for x in audit)}}
    for s in score.values():
        s["wrong"] = len(audit) - s["right"]

    return {
        "ticket": t, "today": TODAY, "rows": ticket_rows, "measures": measures,
        "reindex_changes": reindex, "late_correction": control,
        "audit": audit, "audit_score": score,
        "b30_versions": versions(log, "B30"), "b21_versions": versions(log, "B21"),
        "events_in_log": len(log),
    }, log, model


def demo_data(log, model, ticket, agents):
    """One answer per day for the ticket: the page compares any answer day with any review day."""
    out = []
    for d in days("2026-08-01", "2026-10-31"):
        r = answer(log, d, ticket, model, "history")
        out.append({"day": d, **r})
    events = [{k: e.get(k) for k in ("seq", "recorded", "kind", "id", "from", "to", "text", "reason")}
              for e in log if e.get("id") in ("B21", "B30") or (e["kind"] == "reindex" and e["ids"] == "all")]
    agents = [{k: a[k] for k in ("id", "asked", "quoted")} for a in agents]
    return {"ticket": ticket, "days": out, "events": events, "agents": agents}


def check_expected(res, ticket_doc):
    problems = []
    for row in res["rows"]:
        if not row["history"]["right"]:
            problems.append(f"history view gives {row['history']['answer']} on {row['asked']}, expected {row['expected']}")
        if row["history"]["leak"]:
            problems.append(f"history view leaks on {row['asked']}")
    if len({row["expected"] for row in res["rows"][:3]}) != 3:
        problems.append("the three answer times should have three different answers")
    if any(res["reindex_changes"]["history"].values()):
        problems.append(f"reindexing changed a historical answer: {res['reindex_changes']['history']}")
    if res["late_correction"]["history"]["changed_by_late_correction"]:
        problems.append("the late correction changed an earlier answer")
    if res["measures"]["travel_date_only"]["ticket_wrong"] != 3:
        problems.append("the travel-date-only control should fail at all three answer times")
    want = ticket_doc["expected_audit"]
    if res["audit_score"]["contemporaneous"] != {k: want["contemporaneous"][k] for k in ("right", "wrong")}:
        problems.append(f"contemporaneous audit {res['audit_score']['contemporaneous']}")
    retro_key = next(k for k in res["audit_score"] if k.startswith("retrospective"))
    if res["audit_score"][retro_key] != {k: want["retrospective_on_2026-10-05"][k] for k in ("right", "wrong")}:
        problems.append(f"retrospective audit {res['audit_score'][retro_key]}")
    for a in ticket_doc["agent_answers"]:
        got = next(x for x in res["audit"] if x["id"] == a["id"])
        if got["contemporaneous"] != a["contemporaneous"]:
            problems.append(f"{a['id']} judged {got['contemporaneous']} on the day, expected {a['contemporaneous']}")
    if res["measures"]["history"]["earlier_questions_wrong"]:
        problems.append("the history reader disagrees with the earlier 12 dated questions")
    return problems


def main(argv):
    res, log, model = run()
    ticket_doc = json.loads((HERE / "ticket.json").read_text())
    for row in res["rows"]:
        print(row["asked"], "expected", row["expected"], "|",
              " | ".join(f"{v} {row[v]['answer']}{'' if row[v]['right'] else ' WRONG'}{' LEAK' if row[v]['leak'] else ''}"
                         for v in VIEWS))
    print("measures", json.dumps(res["measures"]))
    print("reindex changes", json.dumps(res["reindex_changes"]))
    print("late correction", json.dumps(res["late_correction"]))
    print("audit", json.dumps(res["audit_score"]))
    problems = check_expected(res, ticket_doc)
    for p in problems:
        print("PROBLEM:", p)
    text = json.dumps(res, indent=2, ensure_ascii=False) + "\n"
    if "--write" in argv:
        (HERE / "results.json").write_text(text)
        data = json.dumps(demo_data(log, model, res["ticket"], ticket_doc["agent_answers"]), ensure_ascii=False, separators=(",", ":"))
        (ROOT / "docs" / "history-data.js").write_text("window.HISTORY = " + data + ";\n")
        print("wrote results.json and docs/history-data.js")
    if "--check" in argv:
        stored = (HERE / "results.json").read_text()
        if stored != text:
            print("results.json differs from a fresh run")
            return 1
        print("results.json matches a fresh run")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
