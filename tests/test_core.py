"""Tests for the model, storage, stats and service logic (no web server needed).
Run from the project root:  python -m unittest tests.test_core -v
"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend import service
from backend.limits import FEATURES, cross_field_errors
from backend.stats import summarize, weekly
from backend.storage import HistoryStore
from ml.predict import FEATURES as ML_FEATURES, predict_usage

LOW = dict(total_usage_minutes=60, sessions=6, avg_session_minutes=10, late_night_minutes=0, study_time_minutes=240, usage_spikes=0)
HIGH = dict(total_usage_minutes=600, sessions=55, avg_session_minutes=11, late_night_minutes=140, study_time_minutes=30, usage_spikes=9)


class ModelTests(unittest.TestCase):
    def test_feature_names_match(self):
        self.assertEqual(FEATURES, ML_FEATURES)

    def test_extremes_are_classified_sensibly(self):
        self.assertEqual(predict_usage(LOW)["category"], "Low Concern")
        self.assertEqual(predict_usage(HIGH)["category"], "Needs Attention")

    def test_probabilities_sum_to_one(self):
        p = predict_usage(HIGH)["probabilities"]
        self.assertAlmostEqual(sum(p.values()), 1.0, places=2)
        self.assertEqual(set(p), {"Low Concern", "Moderate Concern", "Needs Attention"})


class RuleTests(unittest.TestCase):
    def test_cross_field_rules(self):
        bad = dict(LOW, late_night_minutes=999)
        self.assertEqual(cross_field_errors(bad)[0]["field"], "late_night_minutes")
        self.assertEqual(cross_field_errors(dict(LOW, sessions=0))[0]["field"], "sessions")
        self.assertEqual(cross_field_errors(LOW), [])


class StorageAndServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "storage" / "h.json"
        self.original = service.store
        service.store = HistoryStore(self.path)

    def tearDown(self):
        service.store = self.original
        self.tmp.cleanup()

    def test_empty_history(self):
        h = service.history()
        self.assertEqual(h["total"], 0)
        self.assertIsNone(h["summary"]["latest"])
        self.assertEqual(service.weekly_stats()["weeks"], [])

    def test_analyze_saves_and_history_returns_newest_first(self):
        a = service.analyze(LOW)
        b = service.analyze(HIGH)
        self.assertEqual(b["category"], "Needs Attention")
        self.assertTrue(b["recommendations"]["tips"])
        h = service.history()
        self.assertEqual(h["total"], 2)
        self.assertEqual([r["id"] for r in h["records"]], [b["id"], a["id"]])
        self.assertEqual(h["summary"]["latest_category"], "Needs Attention")
        self.assertEqual(h["summary"]["category_counts"]["Low Concern"], 1)
        self.assertEqual(json.loads(self.path.read_text())["version"], 1)

    def test_corrupted_file_is_backed_up_not_fatal(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ not json")
        self.assertEqual(service.history()["total"], 0)
        self.assertTrue(list(self.path.parent.glob("*.bak")))
        service.analyze(LOW)  # can write again afterwards
        self.assertEqual(service.history()["total"], 1)

    def test_weekly_grouping(self):
        def rec(days_ago, total):
            ts = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")
            return {"timestamp": ts, "category": "Low Concern",
                    "inputs": dict(LOW, total_usage_minutes=total)}
        weeks = weekly([rec(0, 100), rec(0, 200), rec(14, 50)])["weeks"]
        self.assertEqual(len(weeks), 2)
        self.assertEqual(weeks[-1]["analyses"], 2)
        self.assertEqual(weeks[-1]["avg_total_usage_minutes"], 150)
        self.assertEqual(summarize([])["total_analyses"], 0)


if __name__ == "__main__":
    unittest.main()
