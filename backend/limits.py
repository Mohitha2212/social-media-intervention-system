"""Input limits and cross-field rules, shared by the API and the tests."""

FEATURES = [
    "total_usage_minutes",
    "sessions",
    "avg_session_minutes",
    "late_night_minutes",
    "study_time_minutes",
    "usage_spikes",
]

# One day has 1440 minutes, so minute values are capped there.
LIMITS = {
    "total_usage_minutes": {"min": 0, "max": 1440, "integer": False},
    "sessions": {"min": 0, "max": 500, "integer": True},
    "avg_session_minutes": {"min": 0, "max": 1440, "integer": False},
    "late_night_minutes": {"min": 0, "max": 720, "integer": False},
    "study_time_minutes": {"min": 0, "max": 1440, "integer": False},
    "usage_spikes": {"min": 0, "max": 100, "integer": True},
}


def cross_field_errors(v: dict) -> list:
    """Rules that involve more than one field. Returns [{'field':..., 'message':...}]."""
    errors = []
    if v["late_night_minutes"] > v["total_usage_minutes"]:
        errors.append({"field": "late_night_minutes",
                       "message": "Late-night usage can't be more than your total usage."})
    if v["avg_session_minutes"] > v["total_usage_minutes"]:
        errors.append({"field": "avg_session_minutes",
                       "message": "Average session length can't be more than your total usage."})
    if v["total_usage_minutes"] > 0 and v["sessions"] < 1:
        errors.append({"field": "sessions",
                       "message": "If you used social media, you had at least 1 session."})
    return errors
