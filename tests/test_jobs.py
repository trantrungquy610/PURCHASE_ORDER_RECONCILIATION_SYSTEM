import unittest

from src.backend.api.jobs import Job, dashboard


class JobsTests(unittest.TestCase):
    def test_po_strings(self):
        body = Job(label=" A ", declared_pos=["001", " x-9 ", "X-9"])
        self.assertEqual(body.declared_pos, ["001", "X-9"])
        self.assertEqual(body.label, "A")
        with self.assertRaises(ValueError):
            Job(label="  ")

    def test_latest_summary(self):
        draft = {
            "run_id": None,
            "status": "DRAFT",
            "matched": 0,
            "mismatched": 0,
            "missing": 0,
            "uncertain": 0,
            "lines": 0,
        }
        active = dict(
            draft,
            run_id=4,
            status="REVIEW",
            matched=1,
            mismatched=2,
            missing=3,
            uncertain=4,
            lines=10,
        )
        done = dict(draft, run_id=5, status="DONE", matched=2, lines=2)
        self.assertEqual(
            dashboard([draft, active, done]),
            {
                "total": 3,
                "processed": 2,
                "review": 1,
                "matched": 3,
                "mismatched": 2,
                "missing": 3,
                "uncertain": 4,
                "lines": 12,
            },
        )
        self.assertEqual(dashboard([])["processed"], 0)
