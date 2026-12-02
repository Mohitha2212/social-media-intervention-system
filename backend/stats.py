"""Summary and weekly statistics computed from the real saved history."""
from collections import Counter
from datetime import datetime, timedelta, timezone

CATEGORIES = ["Low Concern", "Moderate Concern", "Needs Attention"]
AVG_FIELDS = ["total_usage_minutes", "sessions", "avg_session_minutes",
              "late_night_minutes", "study_time_minutes", "usage_spikes"]


def _avg(records, field):
    return round(sum(r["inputs"][field] for r in records) / len(records), 1) if records else 0


def _counts(records):
    c = Counter(r["category"] for r in records)
    return {cat: c.get(cat, 0) for cat in CATEGORIES}


def summarize(records: list) -> dict:
    latest = records[-1] if records else None
    return {
        "total_analyses": len(records),
        "latest": latest,
        "latest_category": latest["category"] if latest else None,
        "category_counts": _counts(records),
        "averages": {f: _avg(records, f) for f in AVG_FIELDS},
    }


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def weekly(records: list, max_weeks: int = 8) -> dict:
    """Group analyses by week (Monday-Sunday, UTC); return the most recent weeks, oldest first."""
    groups = {}
    for r in records:
        try:
            when = _parse(r["timestamp"]).astimezone(timezone.utc)
        except (KeyError, ValueError):
            continue
        start = (when - timedelta(days=when.weekday())).date()
        groups.setdefault(start, []).append(r)

    weeks = []
    for start in sorted(groups)[-max_weeks:]:
        recs = groups[start]
        counts = _counts(recs)
        weeks.append({
            "week_start": start.isoformat(),
            "week_end": (start + timedelta(days=6)).isoformat(),
            "analyses": len(recs),
            "avg_total_usage_minutes": _avg(recs, "total_usage_minutes"),
            "avg_late_night_minutes": _avg(recs, "late_night_minutes"),
            "avg_study_time_minutes": _avg(recs, "study_time_minutes"),
            "avg_sessions": _avg(recs, "sessions"),
            "avg_usage_spikes": _avg(recs, "usage_spikes"),
            "category_counts": counts,
            "dominant_category": max(CATEGORIES, key=lambda c: counts[c]),
        })
    return {"weeks": weeks, "weeks_returned": len(weeks)}
