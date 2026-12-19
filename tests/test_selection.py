import unittest

from src.backend.reconciliation.selection import PurchaseLine, select_candidate


class SelectionTests(unittest.TestCase):
    def test_scope_to_po(self):
        rows = [PurchaseLine("A", "1", "X"), PurchaseLine("B", "2", "X")]
        self.assertEqual(select_candidate("B", "X", rows), ("CANDIDATE", rows[1]))

    def test_ambiguous_item(self):
        rows = [PurchaseLine("A", n, "X") for n in ("1", "2")]
        self.assertEqual(select_candidate("A", "X", rows), ("REVIEW", None))

    def test_unknown_po(self):
        self.assertEqual(select_candidate("B", "X", [PurchaseLine("A", "1", "X")]), ("NOT_FOUND", None))

    def test_missing_fields(self):
        self.assertEqual(select_candidate("", "X", []), ("MISSING", None))
        self.assertEqual(select_candidate("A", "X", [PurchaseLine("A", "", "X")]), ("MISSING", None))
