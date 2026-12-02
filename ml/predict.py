"""
Prediction logic. Loads the saved model once and predicts a usage category.

Quick check from the project root:
    python ml/predict.py
"""
import json
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
MODEL_PATH = MODELS_DIR / "usage_model.joblib"
ENCODER_PATH = MODELS_DIR / "label_encoder.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

# Must match the feature names AND order used in train_model.py
FEATURES = [
    "total_usage_minutes",
    "sessions",
    "avg_session_minutes",
    "late_night_minutes",
    "study_time_minutes",
    "usage_spikes",
]


class ModelNotAvailableError(Exception):
    """Raised when the trained model files are missing or unusable."""


_cache = {}


def load_artifacts(force: bool = False):
    if _cache and not force:
        return _cache["model"], _cache["encoder"]
    if not (MODEL_PATH.exists() and ENCODER_PATH.exists()):
        raise ModelNotAvailableError("Model files not found. Run: python ml/train_model.py")
    try:
        model = joblib.load(MODEL_PATH)
        encoder = joblib.load(ENCODER_PATH)
        if METADATA_PATH.exists():
            meta = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
            if meta.get("features") != FEATURES:
                raise ModelNotAvailableError("Model was trained with different features. Retrain it.")
    except ModelNotAvailableError:
        raise
    except Exception as err:  # corrupted file, version mismatch, ...
        raise ModelNotAvailableError(f"Could not load model ({type(err).__name__}). Retrain it.") from err
    _cache.update(model=model, encoder=encoder)
    return model, encoder


def model_is_available() -> bool:
    try:
        load_artifacts()
        return True
    except ModelNotAvailableError:
        return False


def predict_usage(values: dict) -> dict:
    """values must contain the six FEATURES. Returns category, confidence, probabilities."""
    model, encoder = load_artifacts()
    row = pd.DataFrame([[float(values[name]) for name in FEATURES]], columns=FEATURES)
    probabilities = model.predict_proba(row)[0]
    best = int(probabilities.argmax())
    labels = encoder.inverse_transform(model.classes_)
    return {
        "category": str(encoder.inverse_transform([model.classes_[best]])[0]),
        "confidence": round(float(probabilities[best]), 4),
        "probabilities": {str(l): round(float(p), 4) for l, p in zip(labels, probabilities)},
    }


if __name__ == "__main__":
    sample = {
        "total_usage_minutes": 420, "sessions": 38, "avg_session_minutes": 11,
        "late_night_minutes": 95, "study_time_minutes": 60, "usage_spikes": 6,
    }
    print(predict_usage(sample))
