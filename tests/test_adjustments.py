import unittest
from copy import deepcopy

from src.backend.reconciliation.adjustments import apply_factor, edit_rows
from src.backend.reconciliation.engine import reconcile


def source(sheet, **values):
    return {
        "data": values,
        "raw": values.copy(),
        "row": 2,
        "sheet": sheet,
        "formulas": {},
    }


class CorrectionTests(unittest.TestCase):
    def setUp(self):
        fields = {
            "po": "A",
            "item": "X-001",
            "unit": "BOX",
            "qty": "2",
            "price": "12",
            "amount": "24",
            "currency": "USD",
            "mfg": "M",
        }
        self.tables = {
            "invoice": [source(1, **fields)],
            "packing": [source(2, **fields)],
            "d365": [
                source(
                    1,
                    **(
                        fields | {"unit": "EA", "qty": "24", "price": "1", "line": "01"}
                    ),
                )
            ],
            "ecus": [source(1, item=fields["item"], hs="H", customs="C", hq_unit="EA")],
        }
        self.rule = {
            "sheet": 1,
            "row": 2,
            "unit": "BOX",
            "target": "EA",
            "side": "d365",
            "factor": "12",
            "group": False,
        }

    def results(self):
        return reconcile(self.tables)[1]

    def apply(self, **kwargs):
        return apply_factor(self.tables, self.results(), self.rule | kwargs)

    def test_quantity_and_price_inverse(self):
        self.apply()
        row = self.results()[0]
        self.assertEqual(row["status"], "MATCH")
        self.assertEqual(row["evidence"]["converted"]["d365"]["qty"], "24")
        self.assertEqual(row["evidence"]["invoice"]["raw"]["qty"], "2")
        self.apply(factor="10")
        self.assertEqual(self.results()[0]["checks"]["price"], "MISMATCH")
        self.apply(factor=None)
        self.assertEqual(self.results()[0]["checks"]["unit"], "REVIEW")

    def test_packing_uses_own_rule(self):
        self.tables["packing"][0]["data"].update(unit="EA", qty="24")
        self.apply(side="packing")
        checks = self.results()[0]["checks"]
        self.assertEqual(checks["pl_qty"], "MATCH")
        self.assertEqual(checks["unit"], "REVIEW")

    def test_reject_bad_conversion(self):
        for factor in ("NaN", "0", "-1", "Infinity", "", "abc", "1e-15"):
            with self.subTest(factor=factor), self.assertRaises(ValueError):
                self.apply(factor=factor)
        with self.assertRaises(ValueError):
            self.apply(target="KG")

    def test_group_only_same_pair(self):
        for kind in ("invoice", "packing", "d365"):
            for i in (3, 4):
                other = deepcopy(self.tables[kind][0])
                other["row"] = i
                other["data"]["po"] = str(i)
                if kind == "d365" and i == 4:
                    other["data"]["unit"] = "BAG"
                self.tables[kind].append(other)
        self.assertEqual(len(self.apply()), 1)
        self.assertEqual(len(self.apply(group=True)), 1)
        self.assertEqual(
            [r["checks"]["unit"] for r in self.results()], ["MATCH", "MATCH", "REVIEW"]
        )

    def test_no_silent_item_replacement(self):
        self.tables["d365"][0]["data"].update(item="X-001A", qty="2", price="12")
        row = self.results()[0]
        self.assertEqual(row["status"], "NOT_FOUND")
        self.assertIsNone(row["selected"])
        self.assertEqual(row["evidence"]["suggestions"][0]["item"], "X-001A")
        self.tables["d365"][0]["data"]["po"] = "B"
        self.assertFalse(self.results()[0]["evidence"]["suggestions"])

    def test_edit_preserves_source_and_drops_factor(self):
        self.apply()
        changes = edit_rows(
            self.tables,
            [{"kind": "invoice", "sheet": 1, "row": 2, "values": {"item": " x-002 "}}],
        )
        self.assertEqual(changes[0]["before"], "X-001")
        self.assertEqual(changes[0]["after"], "X-002")
        self.assertEqual(changes[1]["field"], "d365_factor")
        row = self.results()[0]
        self.assertEqual(row["evidence"]["invoice"]["raw"]["item"], "X-001")
        self.assertEqual(row["checks"]["packing"], "NOT_FOUND")
        self.assertEqual(row["checks"]["ecus"], "NOT_FOUND")

    def test_no_master_edits(self):
        for kind, values in (
            ("invoice", {"hs": "0"}),
            ("d365", {"item": "A"}),
            ("invoice", {"price": "-2"}),
        ):
            with self.assertRaises(ValueError):
                edit_rows(
                    self.tables,
                    [{"kind": kind, "sheet": 1, "row": 2, "values": values}],
                )
