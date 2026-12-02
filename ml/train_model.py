"""
Train the MindfulScroll classifier.

Run from the project root:
    python ml/train_model.py

Steps: load CSV -> validate -> split train/test -> train RandomForest ->
evaluate -> save model, label encoder and metadata into models/.

NOTE: The data is synthetic, so the scores below show that the model learned
the synthetic pattern. They say nothing about accuracy on real teenagers.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "usage_data.csv"
MODELS_DIR = ROOT / "models"

FEATURES = [
    "total_usage_minutes",
    "sessions",
    "avg_session_minutes",
    "late_night_minutes",
    "study_time_minutes",
    "usage_spikes",
]
TARGET = "usage_category"
ALLOWED_LABELS = {"Low Concern", "Moderate Concern", "Needs Attention"}
RANDOM_STATE = 42


def validate_dataset(df: pd.DataFrame) -> None:
    """Stop early with a clear message if the data is not usable."""
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing columns: {missing}")
    if len(df) < 300:
        raise ValueError(f"Dataset too small ({len(df)} rows). Need at least 300.")
    if df[FEATURES + [TARGET]].isnull().any().any():
        raise ValueError("Dataset contains missing values.")
    for col in FEATURES:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ValueError(f"Column '{col}' must be numeric.")
        if (df[col] < 0).any():
            raise ValueError(f"Column '{col}' contains negative values.")
    unknown = set(df[TARGET].unique()) - ALLOWED_LABELS
    if unknown:
        raise ValueError(f"Unknown labels in dataset: {unknown}")
    counts = df[TARGET].value_counts()
    if set(counts.index) != ALLOWED_LABELS or counts.min() < 30:
        raise ValueError(f"Each class needs at least 30 rows. Got:\n{counts}")


def main() -> int:
    if not DATA_PATH.exists():
        print(f"ERROR: {DATA_PATH} not found. Run: python ml/generate_dataset.py")
        return 1

    df = pd.read_csv(DATA_PATH)
    try:
        validate_dataset(df)
    except ValueError as err:
        print(f"ERROR: dataset validation failed: {err}")
        return 1
    print(f"Dataset OK: {len(df)} rows")

    X = df[FEATURES]  # same names + order as the API uses
    encoder = LabelEncoder()
    y = encoder.fit_transform(df[TARGET])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )

    model = RandomForestClassifier(
        n_estimators=200, max_depth=12, min_samples_leaf=3, random_state=RANDOM_STATE, n_jobs=-1
    )
    model.fit(X_train, y_train)

    pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, pred)
    macro_f1 = f1_score(y_test, pred, average="macro")
    cv = cross_val_score(model, X_train, y_train, cv=5, scoring="accuracy")
    cm = confusion_matrix(y_test, pred)

    print(f"\nTest accuracy : {accuracy:.3f}")
    print(f"Test macro F1 : {macro_f1:.3f}")
    print(f"5-fold CV acc : {cv.mean():.3f} (+/- {cv.std():.3f}) on the training split")
    print("\nClassification report:")
    print(classification_report(y_test, pred, target_names=encoder.classes_))
    print("Confusion matrix (rows = true, columns = predicted):")
    print(f"classes: {list(encoder.classes_)}")
    print(cm)
    importances = dict(zip(FEATURES, model.feature_importances_.round(4).tolist()))
    print("\nFeature importances:", importances)

    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODELS_DIR / "usage_model.joblib")
    joblib.dump(encoder, MODELS_DIR / "label_encoder.joblib")
    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "features": FEATURES,
        "classes": list(encoder.classes_),
        "algorithm": "RandomForestClassifier",
        "rows": int(len(df)),
        "test_accuracy": round(float(accuracy), 4),
        "test_macro_f1": round(float(macro_f1), 4),
        "cv_accuracy_mean": round(float(cv.mean()), 4),
        "confusion_matrix": cm.tolist(),
        "feature_importances": importances,
        "sklearn_version": sklearn.__version__,
        "data_note": "Trained on SYNTHETIC data. Experimental usage-pattern estimate, not a diagnosis.",
    }
    (MODELS_DIR / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"\nSaved model, label encoder and metadata to {MODELS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
