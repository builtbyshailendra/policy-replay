import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history  # noqa: E402

PUB = {"recorded": "2026-01-01", "kind": "publish", "id": "X1", "line": "Coast", "topic": "bike",
       "from": "2026-02-01", "to": None, "text": "£5"}


def log(*events):
    return history.order([PUB, *events])


def readable(rows):
    return [{k: v for k, v in r.items() if k != "indexed"} for r in rows]


class State(unittest.TestCase):
    def test_nothing_recorded_after_the_day_is_visible(self):
        lg = log({"recorded": "2026-03-01", "kind": "correct", "id": "X1", "from": "2026-02-01", "to": None, "text": "£7"})
        self.assertEqual([r["text"] for r in history.state(lg, "2026-02-28")], ["£5"])
        self.assertEqual([r["text"] for r in history.state(lg, "2026-03-01")], ["£7"])

    def test_an_end_date_applies_only_once_it_was_recorded(self):
        lg = log({"recorded": "2026-05-01", "kind": "end", "id": "X1", "to": "2026-03-01"})
        self.assertIsNone(history.state(lg, "2026-04-30")[0]["to"])
        self.assertEqual(history.state(lg, "2026-05-01")[0]["to"], "2026-03-01")

    def test_a_correction_adds_a_version_and_keeps_the_old_one(self):
        lg = log({"recorded": "2026-03-01", "kind": "correct", "id": "X1", "from": "2026-01-15", "to": None,
                  "text": "£4", "reason": "typo"})
        self.assertEqual(history.label(history.state(lg, "2026-03-02")[0]), "X1 v2")
        vs = history.versions(lg, "X1")
        self.assertEqual([(v["version"], v["recorded"], v["text"]) for v in vs],
                         [(1, "2026-01-01", "£5"), (2, "2026-03-01", "£4")])

    def test_reindexing_changes_nothing_anyone_can_read(self):
        lg = log()
        again = history.with_extra_reindex(lg, ["2026-01-02", "2026-06-01"])
        for day in ("2026-01-01", "2026-01-05", "2026-07-01"):
            self.assertEqual(readable(history.state(lg, day)), readable(history.state(again, day)))
        self.assertEqual(history.state(again, "2026-07-01")[0]["indexed"], "2026-06-01")

    def test_a_reindex_before_publication_does_not_reveal_a_record(self):
        lg = history.order([{"recorded": "2026-01-01", "kind": "reindex", "ids": ["X1"]},
                            {**PUB, "recorded": "2026-02-01"}])
        self.assertEqual(history.state(lg, "2026-01-15"), [])

    def test_a_correction_before_publication_is_refused(self):
        with self.assertRaises(ValueError):
            history.state(history.order([{"recorded": "2025-12-01", "kind": "correct", "id": "X1",
                                          "from": "2026-02-01", "to": None, "text": "£1"}, PUB]), "2026-01-01")

    def test_an_unknown_event_kind_is_refused(self):
        with self.assertRaises(ValueError):
            history.order([{**PUB, "kind": "delete"}])


class Ticket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, _, _ = history.run()

    def test_the_frozen_expectations_hold(self):
        import json
        doc = json.loads((history.HERE / "ticket.json").read_text())
        self.assertEqual(history.check_expected(self.res, doc), [])

    def test_a_reader_that_filters_only_by_travel_date_fails(self):
        m = self.res["measures"]["travel_date_only"]
        self.assertEqual((m["ticket_wrong"], m["ticket_leaks"]), (3, 3))

    def test_an_always_conflict_or_gap_reader_cannot_pass(self):
        answers = {row["history"]["answer"].split(" ")[0] for row in self.res["rows"]}
        self.assertTrue(answers <= {"B21", "B30"} and "gap" not in answers and "conflict" not in answers)


if __name__ == "__main__":
    unittest.main()
