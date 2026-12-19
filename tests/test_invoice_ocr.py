import unittest

from src.backend.extraction.pdf import refine_invoice


def line(po, other, amount=""):
    row = [{} for _ in range(9)]
    row[1] = {"text": po, "reads": {"pad": {"text": other}}}
    row[6] = {"text": "2"}
    row[7] = {"text": "1.10"}
    row[8] = {
        "text": amount,
        "reads": {"red": {"text": "2.20"}, "max": {"text": "2.20"}},
    }
    return row


class InvoiceTest(unittest.TestCase):
    def test_evidence(self):
        row = line("0I", "01", "22")
        refine_invoice([row] + [line("01", "01") for _ in range(4)])
        self.assertEqual(row[1]["refined"], "01")
        self.assertEqual(row[8]["refined"], "2.20")
        self.assertEqual(row[8]["text"], "22")

    def test_no_backfill(self):
        row = line("0I", "01")
        row[8]["reads"]["max"]["text"] = ""
        refine_invoice([row])
        self.assertNotIn("refined", row[1])
        self.assertNotIn("refined", row[8])
        row[7]["text"] = "3"
        row[8]["reads"]["max"]["text"] = "2.20"
        refine_invoice([row])
        self.assertNotIn("refined", row[8])
