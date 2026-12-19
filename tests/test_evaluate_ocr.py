import unittest

from src.backend.extraction.metrics import distance, report
from tools.evaluate_ocr import template, verified_labels


class EvaluationTest(unittest.TestCase):
    def setUp(self):
        self.first = ("digest", "invoice", 1, 1)
        self.second = ("digest", "invoice", 1, 2)
        self.records = {
            self.first: {
                "po": "01",
                "baseline": "00B",
                "draft": "00_B",
                "expanded": "00_B",
            },
            self.second: {"po": "02", "baseline": "X", "draft": "X_", "expanded": "X_"},
        }
        self.entries = template(self.records)

    def test_catalog_does_not_supply_labels(self):
        self.assertEqual(verified_labels(self.records, self.entries), {})
        summary = report(self.records, {}, {("01", "00_B"), ("03", "X_")})["invoice"]
        self.assertEqual(summary["draft"]["catalog_item_hits"], 2)
        self.assertEqual(summary["draft"]["catalog_pair_hits"], 1)
        self.assertNotIn("cer", summary["draft"])
        self.assertNotIn("exact_rate", summary["baseline"])

    def test_partial_and_full(self):
        self.entries[0].update(verified=True, item="00_\nb")
        labels = verified_labels(self.records, self.entries)
        partial = report(self.records, labels)["invoice"]
        self.assertEqual(partial["verified"], 1)
        self.assertEqual(partial["baseline"]["cer"], 0.25)
        self.assertEqual(partial["draft"]["exact_rate"], 1)
        self.entries[1].update(verified=True, item="X")
        full = report(self.records, verified_labels(self.records, self.entries))[
            "invoice"
        ]
        self.assertEqual(full["draft"]["cer"], 0.2)
        self.assertEqual(full["regressions"], 1)
        self.assertEqual(full["either_crop_rate"], 1)
        self.assertEqual(distance("AX", ""), 2)
        self.assertEqual(distance("00B", "00"), 1)
        self.assertEqual(distance("I", "1"), 1)

    def test_reject_ambiguous_or_invalid(self):
        one, two = self.entries
        for entries in (
            [one],
            [one, one],
            [one, {**two, "sha256": "other"}],
            [one, {**two, "verified": True}],
            [one, {**two, "item": 1}],
        ):
            with self.assertRaises(ValueError):
                verified_labels(self.records, entries)
