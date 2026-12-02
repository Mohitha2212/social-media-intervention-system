"""API tests using FastAPI's TestClient (needs: pip install -r requirements.txt).
Run from the project root:  python -m unittest tests.test_api -v
They use a temporary history file, so your real history is untouched.
"""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend import service
from backend.main import app
from backend.storage import HistoryStore

VALID = dict(total_usage_minutes=420, sessions=38, avg_session_minutes=11,
             late_night_minutes=95, study_time_minutes=60, usage_spikes=6)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = service.store
        service.store = HistoryStore(Path(self.tmp.name) / "h.json")
        self.client = TestClient(app, raise_server_exceptions=False)

    def tearDown(self):
        service.store = self.original
        self.tmp.cleanup()

    def test_root_and_health(self):
        self.assertEqual(self.client.get("/").json()["success"], True)
        h = self.client.get("/health").json()["data"]
        self.assertTrue(h["model_loaded"])

    def test_predict_saves_history(self):
        r = self.client.post("/predict", json=VALID)
        self.assertEqual(r.status_code, 200)
        self.assertIn(r.json()["data"]["category"], ["Low Concern", "Moderate Concern", "Needs Attention"])
        hist = self.client.get("/history").json()["data"]
        self.assertEqual(hist["total"], 1)
        weekly = self.client.get("/history/weekly").json()["data"]
        self.assertEqual(weekly["weeks_returned"], 1)

    def test_invalid_inputs(self):
        for bad in [{}, dict(VALID, sessions=2.5), dict(VALID, total_usage_minutes=-1),
                    dict(VALID, late_night_minutes=9999), dict(VALID, total_usage_minutes="abc"),
                    dict(VALID, late_night_minutes=700, total_usage_minutes=100)]:
            r = self.client.post("/predict", json=bad)
            self.assertEqual(r.status_code, 422, bad)
            body = r.json()
            self.assertFalse(body["success"])
            self.assertTrue(body["error"]["details"])
            self.assertNotIn("Traceback", r.text)
        self.assertEqual(self.client.get("/history").json()["data"]["total"], 0)

    def test_cors_allows_live_server(self):
        r = self.client.get("/health", headers={"Origin": "http://127.0.0.1:5500"})
        self.assertEqual(r.headers.get("access-control-allow-origin"), "http://127.0.0.1:5500")


if __name__ == "__main__":
    unittest.main()
