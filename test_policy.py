import copy
from datetime import date, timedelta
import unittest
from policy import build, compare, decide, grade, train, validate, load, tokens


class CheckPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = build()
        cls.cases = data["cases"]
        cls.rows, cls.model = data["policies"], data["model"]
        cls.catalog = {r["id"]: r for r in cls.rows}

    def run_case(self, index, strategy="effective", **updates):
        return decide(self.cases[index - 1] | updates, self.rows, self.model, strategy)

    def test_boundary_is_exclusive(self):
        self.assertEqual(self.run_case(1, date="2026-05-31")["decision"], "B14")
        self.assertEqual(self.run_case(1, date="2026-06-01")["decision"], "B21")

    def test_stale_answer_can_have_valid_citation(self):
        result = self.run_case(1, "latest")
        self.assertEqual(grade(self.cases[0], result, self.catalog),
                         dict(outcome="fail", current=False, supported=True, retrieved=True))

    def test_future_answer_is_not_current(self):
        result = self.run_case(6, "latest")
        self.assertFalse(grade(self.cases[5], result, self.catalog)["current"])

    def test_unsupported_and_unretrieved_answers_are_rejected(self):
        for patch in ({"matched": []}, {"quote": "Free for children."}):
            result = self.run_case(1) | patch
            row = grade(self.cases[0], result, self.catalog)
            self.assertFalse(row["supported"])
            self.assertEqual(row["outcome"], "fail")

    def test_wrong_route_is_never_valid(self):
        result = self.run_case(1, line="Summit")
        self.assertFalse(grade(self.cases[0], result, self.catalog)["current"])

    def test_gap_conflict_unsupported_and_mixed(self):
        for i, reason in [(2, "conflict"), (3, "gap"), (4, "unknown"), (22, "ambiguous")]:
            with self.subTest(i=i):
                result = self.run_case(i)
                self.assertEqual(result["decision"], reason)
                self.assertIsNone(result["quote"])
                self.assertEqual(grade(self.cases[i-1],result,self.catalog)["outcome"], "pass")

    def test_invented_text_is_not_an_abstention(self):
        result = self.run_case(3) | {"quote": "No pets."}
        self.assertEqual(grade(self.cases[2], result, self.catalog)["outcome"], "fail")

    def test_timeout_cannot_inflate_accuracy(self):
        for key in ("effective", "latest"):
            base = compare(self.cases, self.rows, self.model, key)
            partial = compare(self.cases, self.rows, self.model, key, timeout=["01","02"])
            self.assertEqual(partial["unavailable"], 2)
            self.assertEqual(partial["gate"], "incomplete")
            self.assertEqual(partial["total"], base["total"])
            self.assertLessEqual(partial["passed"], base["passed"])

    def test_missing_document_is_detected(self):
        report = compare(self.cases, self.rows, self.model, "effective", missing=["B21"])
        self.assertEqual(report["gate"], "hold")
        self.assertFalse(report["rows"][0]["retrieved"])
        self.assertEqual(report["rows"][0]["result"]["decision"], "gap")

    def test_fixed_population(self):
        for cases in (self.cases[:-1], self.cases[1:] + [self.cases[1]]):
            with self.assertRaises(ValueError):
                compare(cases, self.rows, self.model, "effective")

    def test_all_declared_reference_cases(self):
        current = compare(self.cases, self.rows, self.model, "effective")
        old = compare(self.cases, self.rows, self.model, "latest")
        self.assertEqual(current["gate"], "pass")
        self.assertEqual([r["id"] for r in old["rows"] if r["outcome"] == "fail"],
                         ["01", "02", "03", "05", "06", "11", "18", "19"])

    def test_bad_inputs(self):
        for values in (dict(date="2026-02-29"), dict(line="X"), dict(date="20260101")):
            with self.assertRaises(ValueError):
                self.run_case(1, **values)
        for patch in (dict(to="2020-01-01"), dict(id="B21"), dict(line="East"), dict(indexed="wrong")):
            rows = copy.deepcopy(self.rows)
            rows[0].update(patch)
            with self.assertRaises(ValueError):
                validate(rows, load("training"))

    def test_no_normalized_training_questions(self):
        examples = {tuple(tokens(s)) for group in load("training").values() for s in group}
        self.assertFalse(examples.intersection(tuple(tokens(c["question"])) for c in self.cases))
        self.assertEqual(train(load("training")), self.model)

    def test_only_topic_specific_words_can_authorize_an_answer(self):
        for text in ("Is coffee free?", "Can I reserve a seat?", "I need help",
                     "What time does the train arrive?", "bike, dog", "constructor"):
            self.assertIsNone(self.run_case(1, question=text)["quote"], text)
        for text, expected in [("bikes", "B21"), ("bag", "L11"), ("Wi‑Fi", "W11")]:
            self.assertEqual(self.run_case(1, question=text)["decision"], expected)

    def test_shared_language_probes(self):
        for question, expected in load("probes"):
            with self.subTest(question=question):
                answer = self.run_case(1, question=question)
                self.assertEqual(answer["decision"], expected)
                if expected in ("unknown", "ambiguous"):
                    self.assertIsNone(answer["quote"])

    def test_each_missing_policy_blocks_release(self):
        for doc in self.catalog:
            report = compare(self.cases, self.rows, self.model, "effective", missing=[doc])
            self.assertEqual(report["gate"], "hold", doc)

    def test_unknown_fault_ids_are_rejected(self):
        for fault in (dict(timeout=["99"]), dict(missing=["abc"])):
            with self.assertRaisesRegex(ValueError, "unknown fault"):
                compare(self.cases, self.rows, self.model, "effective", **fault)

    def test_a_trace_must_explain_the_decision(self):
        for i, updates in [(1, {"topic":"pet"}), (1, {"valid":[]}), (2, {"matched":[], "valid":[]})]:
            pred = self.run_case(i) | updates
            self.assertEqual(grade(self.cases[i-1], pred, self.catalog)["outcome"], "fail")

    def test_all_travel_days_against_independent_ranges(self):
        for day in range(365):
            d = (date(2026, 1, 1) + timedelta(days=day)).isoformat()
            for i, expected in [(1, "B14" if day < 151 else "B21"),
                                (2, "P14" if day < 181 else "conflict"),
                                (3, "P02" if day < 120 else "gap" if day < 151 else "P04"),
                                (6, "L01" if day < 273 else "L09")]:
                self.assertEqual(self.run_case(i, date=d)["decision"], expected, d)

    def test_document_order_does_not_change_the_decision(self):
        for case in self.cases:
            for strategy in ("latest", "effective"):
                self.assertEqual(decide(case,self.rows,self.model,strategy),
                                 decide(case,self.rows[::-1],self.model,strategy))


if __name__ == "__main__":
    unittest.main()
