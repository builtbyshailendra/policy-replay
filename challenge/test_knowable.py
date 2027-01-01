import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import knowable  # noqa: E402

REC = [{"id": "A", "line": "Coast", "topic": "bike", "from": "2025-01-01", "to": "2026-06-01", "indexed": "2026-06-10", "text": "a"},
       {"id": "B", "line": "Coast", "topic": "bike", "from": "2026-06-01", "to": None, "indexed": "2026-05-15", "text": "b"}]
PUB = {"A": {"published": "2024-12-01", "end_published": "2026-05-10"}, "B": {"published": "2026-05-10"}}


class AsOf(unittest.TestCase):
    def test_an_unpublished_end_date_is_not_applied(self):
        rows = knowable.as_of(REC, "2026-05-01", PUB)
        self.assertEqual([(r["id"], r["to"]) for r in rows], [("A", None)])

    def test_after_publication_both_records_and_the_end_are_known(self):
        rows = knowable.as_of(REC, "2026-05-20", PUB)
        self.assertEqual([(r["id"], r["to"]) for r in rows], [("A", "2026-06-01"), ("B", None)])

    def test_indexing_date_is_not_publication_date(self):
        self.assertEqual(knowable.as_of_indexed(REC, "2026-05-01"), [])


if __name__ == "__main__":
    unittest.main()
