"""Keep the handover API inventory in sync with the application."""

import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from src.backend.api.main import app


class ContractTest(unittest.TestCase):
    def test_published_contract(self):
        published = json.loads(
            (Path(__file__).resolve().parents[1] / "docs/openapi.json").read_text(
                encoding="utf8"
            )
        )
        actual = app.openapi()
        self.assertEqual(published["paths"], actual["paths"])
        self.assertEqual(published["components"], actual["components"])

    def test_private_endpoints_require_session(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/jobs").status_code, 401)
            self.assertEqual(client.get("/api/trash").status_code, 401)
            self.assertEqual(client.post("/api/trash/jobs/1/purge").status_code, 401)
            for path in ("/api/jobs/1", "/api/extractions/1"):
                self.assertEqual(client.delete(path + "?revision=0").status_code, 401)
                self.assertEqual(client.post(path + "/restore").status_code, 401)
            self.assertEqual(
                client.post("/api/runs/1/lookup", json={"po": "ABC"}).status_code, 401
            )
            self.assertEqual(client.get("/api/extractions/1").status_code, 401)
            self.assertEqual(
                client.get(
                    "/api/jobs", headers={"origin": "https://example.invalid"}
                ).status_code,
                403,
            )
