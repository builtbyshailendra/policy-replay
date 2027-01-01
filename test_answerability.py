"""P01: a real, current quote can still be the wrong answer. One failing test per class,
written before the classifier changed. Wording comes from the frozen discovery set."""
import unittest

from policy import build, decide


class Answerability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = build()
        cls.rows, cls.model = data["policies"], data["model"]

    def ask(self, question, line="Coast", day="2026-06-12"):
        return decide({"question": question, "line": line, "date": day}, self.rows, self.model)

    def test_a_problem_report_is_handed_off_not_quoted(self):
        for question in ("The Wi-Fi login screen keeps looping.",
                         "A wheel snapped on my bike near platform four.",
                         "My suitcase handle came off on the escalator.",
                         "My receipt lists a refund I never requested."):
            answer = self.ask(question)
            self.assertEqual((answer["decision"], answer["quote"]), ("unknown", None), question)

    def test_a_real_entitlement_question_still_gets_the_rule(self):
        self.assertEqual(self.ask("Is there Wi-Fi on board?")["decision"], "W11")
        self.assertEqual(self.ask("I need a refund")["decision"], "R06")
        self.assertEqual(self.ask("Bring my bicycle aboard")["decision"], "B21")

    def test_an_inflected_booking_verb_is_understood(self):
        answer = self.ask("What is the cutoff for switching my reservation to a later departure?")
        self.assertEqual(answer["decision"], "C19")

    def test_abstaining_on_everything_is_not_a_fix(self):
        answered = [q for q in ("Is there Wi-Fi on board?", "How many bags can I bring?", "Can my dog come along?")
                    if self.ask(q)["quote"]]
        self.assertEqual(len(answered), 3)


if __name__ == "__main__":
    unittest.main()
