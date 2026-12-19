import unittest

from src.backend.extraction.pdf import classify, header, normalize, read_document


class PDFTests(unittest.TestCase):
    def test_content_not_filename(self):
        self.assertEqual(classify("Commercial invoice\nUnit Price")[0], "invoice")
        self.assertEqual(classify("Invoice No. Packing list Net Weight")[0], "packing")
        self.assertEqual(classify("PO No Item code Qty")[0], "unknown")
        self.assertEqual(
            classify("Commercial Invoice Amount Packing List Gross Weight")[0],
            "unknown",
        )

    def test_numeric_formats_and_invalid_ocr(self):
        for text, value in [
            ("12,50", "12.50"),
            ("1.234,56", "1234.56"),
            ("1,234.56", "1234.56"),
            ("2,300", ""),
            ("2O", ""),
            ("0", "0"),
        ]:
            self.assertEqual(normalize("price", text), value)
        self.assertEqual(normalize("item", " 00-x_\n2 "), "00-X_2")

    def test_header_same_baseline(self):
        words = [
            {"text": "Buyer:", "box": [0, 100, 50, 110]},
            {"text": "Example", "box": [60, 101, 140, 110]},
            {"text": "Amount (USD)", "box": [0, 300, 90, 330]},
        ]
        self.assertEqual(header(words)["buyer"]["text"], "Example")
        self.assertEqual(header(words)["currency"]["text"], "USD")

    def test_reject_other_formats(self):
        with self.assertRaises(ValueError):
            read_document(b"not a PDF")
