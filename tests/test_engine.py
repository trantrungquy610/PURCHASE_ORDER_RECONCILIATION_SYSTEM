import unittest
from copy import deepcopy

from src.backend.reconciliation.engine import reconcile


def source(**fields):
    return {"sheet": 1, "row": 2, "formulas": {}, "data": fields}


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        line = {
            "po": "A",
            "item": "X",
            "qty": "2",
            "unit": "EA",
            "price": "0.1",
            "amount": "0.20",
            "currency": "USD",
            "mfg": "M",
        }
        self.tables = {
            "invoice": [source(**line)],
            "packing": [source(**line)],
            "d365": [source(**line, line="01")],
            "ecus": [source(item="X", hs="H", customs="C", hq_unit="EA")],
        }

    def result(self):
        return reconcile(self.tables)[1][0]

    def test_exact_decimal_and_line(self):
        self.assertEqual(self.result()["status"], "MATCH")
        self.assertEqual(self.result()["selected"], "01")

    def test_same_key_two_sheets(self):
        copy = deepcopy(self.tables["d365"][0])
        self.tables["d365"].append(copy)
        self.assertEqual(self.result()["status"], "MATCH")
        copy["data"]["qty"] = "3"
        self.assertIsNone(self.result()["selected"])
        self.assertEqual(self.result()["status"], "REVIEW")

    def test_ambiguous_or_reused(self):
        self.tables["invoice"] *= 2
        self.assertTrue(all(not r["selected"] for r in reconcile(self.tables)[1]))
        self.tables["invoice"].pop()
        copy = deepcopy(self.tables["d365"][0])
        copy["data"]["line"] = "02"
        self.tables["d365"].append(copy)
        self.assertEqual(self.result()["checks"]["line"], "REVIEW")

    def test_unknown_unit_and_currency(self):
        self.tables["d365"][0]["data"].update(unit="BOX", qty="1", currency="")
        checks = self.result()["checks"]
        self.assertEqual(checks["qty"], "REVIEW")
        self.assertEqual(checks["amount"], "MISSING")

    def test_no_implicit_mfg(self):
        self.tables["invoice"][0]["data"].pop("mfg")
        self.assertEqual(self.result()["checks"]["mfg"], "MISSING")

    def test_master_missing_or_ambiguous(self):
        self.tables["ecus"] *= 2
        self.assertEqual(self.result()["status"], "REVIEW")
        self.tables["ecus"].clear()
        self.assertEqual(self.result()["status"], "NOT_FOUND")

    def test_dependent_pl(self):
        self.tables["packing"][0]["formulas"]["qty"] = "=Invoice!G2"
        self.assertEqual(self.result()["checks"]["independent_pl"], "REVIEW")

    def test_other_po_not_candidate(self):
        self.tables["d365"][0]["data"]["po"] = "B"
        self.assertEqual(self.result()["checks"]["po"], "NOT_FOUND")

    def test_same_item_in_two_orders(self):
        for kind in ("invoice", "packing", "d365"):
            other = deepcopy(self.tables[kind][0])
            other["row"] += 1
            other["data"]["po"] = "B"
            if kind == "d365":
                other["data"]["line"] = "02"
            self.tables[kind].append(other)
        self.tables["d365"].reverse()
        rows = reconcile(self.tables)[1]
        self.assertEqual([r["selected"] for r in rows], ["01", "02"])
        self.assertEqual([r["status"] for r in rows], ["MATCH", "MATCH"])
        for row in rows:
            evidence = row["evidence"]
            self.assertEqual(
                evidence["packing"][0]["data"]["po"], evidence["invoice"]["data"]["po"]
            )

    def test_ambiguous_packing_keeps_purchase_line(self):
        other = deepcopy(self.tables["packing"][0])
        other["row"] += 1
        self.tables["packing"].append(other)
        row = self.result()
        self.assertEqual(len(row["evidence"]["packing"]), 2)
        self.assertEqual(row["checks"]["packing"], "REVIEW")
        self.assertNotIn("pl_qty", row["checks"])
        self.assertEqual(row["selected"], "01")
        self.assertEqual(row["status"], "REVIEW")

    def test_status_priority_preserves_checks(self):
        self.tables["ecus"].clear()
        self.tables["invoice"][0]["data"].update(amount="1", mfg="")
        self.tables["packing"][0]["data"]["unit"] = "BOX"
        row = self.result()
        self.assertEqual(row["status"], "NOT_FOUND")
        self.assertEqual(row["checks"]["ecus"], "NOT_FOUND")
        self.assertEqual(row["checks"]["arithmetic"], "MISMATCH")
        self.assertEqual(row["checks"]["pl_unit"], "REVIEW")
        self.assertEqual(row["checks"]["mfg"], "MISSING")

    def test_quantity_difference(self):
        self.tables["packing"][0]["data"]["qty"] = "5"
        self.assertEqual(self.result()["status"], "MISMATCH")
