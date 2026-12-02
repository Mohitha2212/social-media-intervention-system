"""App logic with no web-framework code, so it is easy to test."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.limits import FEATURES
from backend.recommendations import build_recommendations
from backend.stats import summarize, weekly
from backend.storage import HistoryStore
from ml.predict import predict_usage

ROOT = Path(__file__).resolve().parent.parent
store = HistoryStore(ROOT / "storage" / "usage_history.json")

DISCLAIMER = ("This is an experimental usage-pattern estimate from a model trained on synthetic data. "
              "It is not a medical or psychological diagnosis.")


def analyze(values: dict) -> dict:
    """Predict with the real ML model, save to history, return the result."""
    inputs = {name: values[name] for name in FEATURES}
    result = predict_usage(inputs)  # may raise ModelNotAvailableError
    record = {
        "id": uuid.uuid4().hex,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs,
        "category": result["category"],
        "confidence": result["confidence"],
        "probabilities": result["probabilities"],
    }
    store.add(record)  # may raise StorageError
    return {**record, "recommendations": build_recommendations(inputs, result["category"]),
            "disclaimer": DISCLAIMER}


def history(limit: int = 200) -> dict:
    records = store.read_all()
    return {"total": len(records), "records": list(reversed(records[-limit:])),  # newest first
            "summary": summarize(records)}


def weekly_stats() -> dict:
    return weekly(store.read_all())
