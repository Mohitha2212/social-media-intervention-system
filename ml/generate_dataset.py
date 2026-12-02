"""
Generate the SYNTHETIC training dataset for MindfulScroll.

IMPORTANT: This data is artificially generated with a fixed random seed.
It is NOT real-world teenager data and must not be presented as such.
The label ("usage_category") comes from a transparent scoring rule plus a
little random noise, so the model learns an *illustrative* pattern only.

Run from the project root:
    python ml/generate_dataset.py
    python ml/generate_dataset.py --rows 5000 --seed 7
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "data" / "usage_data.csv"

FEATURES = [
    "total_usage_minutes",
    "sessions",
    "avg_session_minutes",
    "late_night_minutes",
    "study_time_minutes",
    "usage_spikes",
]
LABELS = ["Low Concern", "Moderate Concern", "Needs Attention"]


def concern_score(df: pd.DataFrame, noise: np.ndarray) -> np.ndarray:
    """Transparent scoring rule: more/later/spikier use and less study => higher score."""
    return (
        0.30 * df["total_usage_minutes"] / 480
        + 0.25 * df["late_night_minutes"] / 90
        + 0.15 * df["usage_spikes"] / 6
        + 0.15 * df["sessions"] / 35
        + 0.10 * df["avg_session_minutes"] / 30
        - 0.20 * df["study_time_minutes"] / 180
        + noise
    )


def generate(rows: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    h = rng.beta(2, 2, rows)  # hidden "how heavy is this person's use" factor, 0..1

    total = np.clip(rng.normal(60 + 520 * h, 60), 15, 900)
    sessions = np.clip(np.round(rng.normal(6 + 45 * h, 5)), 1, 120)
    avg = np.clip(total / sessions * rng.normal(1.0, 0.08, rows), 1, total)
    late = np.clip(rng.normal(150 * h**1.5, 15), 0, total * 0.6)
    study = np.clip(rng.normal(240 - 150 * h, 70), 0, 600)
    spikes = np.clip(rng.poisson(0.5 + 7 * h), 0, 20)

    df = pd.DataFrame(
        {
            "total_usage_minutes": total.round(0),
            "sessions": sessions.astype(int),
            "avg_session_minutes": avg.round(1),
            "late_night_minutes": late.round(0),
            "study_time_minutes": study.round(0),
            "usage_spikes": spikes.astype(int),
        }
    )
    score = concern_score(df, rng.normal(0, 0.08, rows))
    df["usage_category"] = np.select(
        [score < 0.30, score < 0.60], [LABELS[0], LABELS[1]], default=LABELS[2]
    )
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic MindfulScroll dataset")
    parser.add_argument("--rows", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    df = generate(args.rows, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(f"Saved {len(df)} SYNTHETIC rows to {args.output} (seed={args.seed})")
    print(df["usage_category"].value_counts().to_string())


if __name__ == "__main__":
    main()
