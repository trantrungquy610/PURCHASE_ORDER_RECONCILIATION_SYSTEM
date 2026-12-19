import unittest
from copy import deepcopy

from src.backend.extraction.review import changes, draft, prepared
from src.backend.reconciliation.engine import reconcile


class ReviewTests(unittest.TestCase):
    def setUp(self):
        def page(index, kind, values):
            return {
                "file": index,
                "page": 1,
                "kind": kind,
                "header": {"currency": {"text": "USD"}},
                "rows": [
                    [{"text": v, "score": 0.8, "box": [1, 2, 3, 4]} for v in values]
                ],
            }

        self.raw = [
            page(1, "packing", ["1", "PO", "X", "Test", "EA", "2", "4", "5", "PK"]),
            page(
                2, "invoice", ["1", "PO", "Y", "Test", "US", "EA", "2", "1,50", "3,00"]
            ),
        ]
        self.pages = draft(self.raw)

    def test_trace_and_correct(self):
        edited = deepcopy(self.pages)
        edited[1]["rows"][0][2] = "X"
        delta = changes(self.pages, edited)
        self.assertEqual(
            delta, [{"page": 2, "row": 1, "field": "item", "before": "Y", "after": "X"}]
        )
        tables, _ = prepared(self.raw, edited)
        inv = tables["invoice"][0]
        self.assertEqual(inv["raw"]["item"], "Y")
        self.assertEqual(inv["data"]["price"], "1.50")
        self.assertEqual(inv["sheet"], 2)
        self.assertEqual(inv["ocr"]["item"]["score"], 0.8)
        tables.update(d365=[], ecus=[])
        self.assertEqual(reconcile(tables)[1][0]["checks"]["packing"], "MATCH")

    def test_classification_required(self):
        unknown = deepcopy(self.pages)
        unknown[0]["kind"] = "unknown"
        with self.assertRaises(ValueError):
            prepared(self.raw, unknown)
        self.assertEqual(changes(unknown, self.pages)[0]["field"], "kind")
        self.pages[0]["kind"] = "invoice"
        with self.assertRaises(ValueError):
            prepared(self.raw, self.pages)

    def test_no_silent_row_loss(self):
        with self.assertRaises(ValueError):
            changes(self.pages, self.pages[:1])
        old = deepcopy(self.pages)
        self.pages[0]["rows"].clear()
        with self.assertRaises(ValueError):
            changes(old, self.pages)

    def test_reject_bad_number(self):
        self.pages[1]["rows"][0][6] = "Oops"
        with self.assertRaises(ValueError):
            prepared(self.raw, self.pages)
