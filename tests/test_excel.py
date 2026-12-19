import unittest
from io import BytesIO
from importlib.util import find_spec


@unittest.skipUnless(find_spec("openpyxl"), "Install requirements.txt for Excel tests")
class WorkbookTests(unittest.TestCase):
    def test_header_and_footer(self):
        from openpyxl import Workbook

        from src.backend.extraction.excel import extract

        wb = Workbook()
        sheet = wb.active
        sheet.append(["title only"])
        sheet.append(
            [
                "No.",
                "PO NO.",
                "Item Code",
                "Description",
                "Qty",
                "Unit",
                "Unit Price (USD)",
                "Amount (USD)",
            ]
        )
        sheet.append([1, " 00a ", "A-01", "Test", 1, "EA", 1, "=E3*G3"])
        sheet.append([2, "00b", None, "Test", 3, "EA", 2, 6])
        sheet.append([None, None, "Footer"])
        stream = BytesIO()
        wb.save(stream)
        tables, meta = extract(stream.getvalue(), ["invoice"])
        self.assertEqual(meta["sheets"][0]["header"], 2)
        a, b = tables["invoice"]
        self.assertEqual(a["data"]["po"], "00A")
        self.assertEqual(a["data"]["currency"], "USD")
        self.assertEqual(a["formulas"]["amount"], "=E3*G3")
        self.assertIsNone(a["raw"]["amount"])
        self.assertEqual(b["data"]["item"], "")
        with self.assertRaises(ValueError):
            extract(stream.getvalue(), ["ecus"])
