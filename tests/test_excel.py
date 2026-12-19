import unittest
from importlib.util import find_spec
from io import BytesIO


@unittest.skipUnless(find_spec("openpyxl"), "Install requirements.txt for Excel tests")
class WorkbookTests(unittest.TestCase):
    def test_reordered_reference_columns_and_incomplete_sheet(self):
        from openpyxl import Workbook

        from src.backend.extraction.excel import extract

        headers = [
            "Net Amount",
            "MFG Part Number",
            "Currency",
            "Line Number",
            "Purchase Order",
            "Item Number",
            "Unit Price",
            "Quantity",
            "Unit",
        ]
        values = [8, "00-M", "USD", "007", "00-A", "01_X", 4, 2, "EA"]
        wb = Workbook()
        wb.active.append(headers[:-1])
        for order in (headers, headers[::-1]):
            sheet = wb.create_sheet()
            sheet.append(order)
            sheet.append([values[headers.index(name)] for name in order])
        stream = BytesIO()
        wb.save(stream)
        tables, meta = extract(stream.getvalue(), ["d365"])
        first, second = tables["d365"]
        self.assertEqual(first["data"], second["data"])
        self.assertEqual(first["data"]["line"], "007")
        self.assertEqual(first["data"]["item"], "01_X")
        self.assertEqual(first["data"]["mfg"], "00-M")
        self.assertEqual(meta["sheets"][0]["kind"], "unknown")
        self.assertEqual([s["fields"]["amount"] for s in meta["sheets"][1:]], [1, 9])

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
