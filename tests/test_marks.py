import unittest

import numpy as np

from src.backend.extraction.pdf import restores_marks, strips
from src.backend.extraction.review import initial_value


class MarksTest(unittest.TestCase):
    def test_detached_stroke_without_next_line(self):
        image = np.full((48, 50), 255, np.uint8)
        image[6:19, 6:15] = 0
        image[24, 18:34] = 0
        image[28:42, 6:15] = 0
        first, second = strips(image, preserve_marks=True)
        self.assertEqual(np.count_nonzero(first[:, :, 0] == 0), 13 * 9 + 16)
        self.assertEqual(np.count_nonzero(second[:, :, 0] == 0), 14 * 9)

    def test_preserve_identifiers(self):
        self.assertTrue(restores_marks("00-X_Y", "00-_X_Y"))
        for base, new in [
            ("", "_"),
            ("0B", "O_B"),
            ("A_B", "_AB_"),
            ("A-B", "A_B"),
            ("ABC", "AB_C1"),
        ]:
            self.assertFalse(restores_marks(base, new))
        cell = {
            "text": "00-x\nY",
            "use_expanded": True,
            "expanded": {"text": "00-x_\nY"},
        }
        self.assertEqual(initial_value("item", cell), "00-X_Y")
        self.assertEqual(initial_value("po", cell), "00-XY")
        self.assertEqual(initial_value("item", {"text": "001"}), "001")
