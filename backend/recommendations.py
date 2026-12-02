"""Personalized, supportive recommendations for MindfulScroll."""

SUMMARY = {
    "Low Concern": (
        "Your current usage pattern looks relatively balanced. "
        "Keep making time for study, sleep, hobbies and relationships."
    ),
    "Moderate Concern": (
        "Some parts of your usage pattern may benefit from small changes. "
        "Choose one practical step that feels manageable."
    ),
    "Needs Attention": (
        "Your usage pattern may be affecting your daily routine. "
        "Small changes and support from someone you trust can help."
    ),
}


def build_recommendations(v: dict, category: str) -> dict:
    """Generate and rank suggestions from the user's current inputs."""
    tips = []

    def add(tag, title, message, reason, priority):
        tips.append({
            "tag": tag,
            "title": title,
            "message": message,
            "reason": reason,
            "priority": priority,
        })

    total = v["total_usage_minutes"]
    sessions = v["sessions"]
    average = v["avg_session_minutes"]
    late_night = v["late_night_minutes"]
    study = v["study_time_minutes"]
    spikes = v["usage_spikes"]

    # Screen time
    if total >= 240:
        add(
            "Screen Time",
            "Reduce screen time gradually",
            "Try spending 15 fewer minutes on social media tomorrow.",
            f"Your recorded social media usage is {total:g} minutes.",
            5,
        )
    elif total >= 120:
        add(
            "Screen Time",
            "Set a small daily goal",
            "Choose one 10-minute period to take a break from social media.",
            f"Your recorded social media usage is {total:g} minutes.",
            3,
        )

    # Sleep
    if late_night >= 45:
        add(
            "Sleep",
            "Create a screen-free bedtime routine",
            "Try putting your phone away 30 minutes before bedtime.",
            f"You recorded {late_night:g} minutes of late-night usage.",
            5,
        )
    elif late_night >= 20:
        add(
            "Sleep",
            "Reduce late-night scrolling",
            "Try finishing your last social media session a little earlier.",
            f"You recorded {late_night:g} minutes of late-night usage.",
            3,
        )

    # Study
    if study < 60:
        add(
            "Study",
            "Start with a short study session",
            "Try one 25-minute study session with notifications turned off.",
            f"You recorded {study:g} minutes of study time.",
            5,
        )
    elif study < 90:
        add(
            "Study",
            "Protect your study time",
            "Schedule one focused study block and take a short break afterwards.",
            f"You recorded {study:g} minutes of study time.",
            4,
        )
    elif study >= 180:
        add(
            "Study",
            "Maintain your study routine",
            "Keep your study schedule and remember to take breaks when needed.",
            f"You recorded {study:g} minutes of study time.",
            2,
        )

    # Frequent sessions
    if sessions >= 30:
        add(
            "Focus",
            "Batch your social media check-ins",
            "Choose a few convenient times to check your feeds instead of checking repeatedly.",
            f"You recorded {sessions} social media sessions.",
            5,
        )
    elif sessions >= 20:
        add(
            "Focus",
            "Reduce interruptions",
            "Try grouping some of your social media check-ins together.",
            f"You recorded {sessions} social media sessions.",
            4,
        )

    # Long sessions
    if average >= 40:
        add(
            "Focus",
            "Take a mindful pause",
            "After 20 minutes, pause and decide whether you want to continue scrolling.",
            f"Your average session duration is {average:g} minutes.",
            5,
        )
    elif average >= 25:
        add(
            "Focus",
            "Try a gentle reminder",
            "Set an optional reminder to check whether you still want to be on the app.",
            f"Your average session duration is {average:g} minutes.",
            3,
        )

    # Usage spikes
    if spikes >= 7:
        add(
            "Mindful Use",
            "Identify your scrolling triggers",
            "Notice what happens before you open social media, such as boredom or a notification.",
            f"You recorded {spikes} usage spikes.",
            5,
        )
    elif spikes >= 4:
        add(
            "Mindful Use",
            "Pause before opening an app",
            "Try a short pause and decide what you want to do before opening social media.",
            f"You recorded {spikes} usage spikes.",
            4,
        )

    # Category-specific encouragement
    if category == "Needs Attention":
        add(
            "Wellbeing",
            "Choose one manageable change",
            "Start with the suggestion that feels easiest. If social media is disrupting daily life, consider talking to someone you trust.",
            "Your model classified this pattern as Needs Attention.",
            4,
        )
    elif category == "Moderate Concern":
        add(
            "Wellbeing",
            "Build one mindful habit",
            "Choose one small change to practise today and review how it feels.",
            "Your model classified this pattern as Moderate Concern.",
            3,
        )
    else:
        add(
            "Wellbeing",
            "Maintain your balance",
            "Continue making room for sleep, study, hobbies and time with other people.",
            "Your model classified this pattern as Low Concern.",
            2,
        )

    # General suggestion if no specific usage rules were triggered
    if not tips:
        add(
            "Mindful Use",
            "Keep checking in with yourself",
            "Notice how social media fits into your day and keep the habits that work for you.",
            "Your current inputs did not trigger a specific usage recommendation.",
            1,
        )

    # Sort by priority, remove duplicate titles, and return up to five.
    tips.sort(key=lambda item: item["priority"], reverse=True)

    unique_tips = []
    seen_titles = set()

    for tip in tips:
        if tip["title"] in seen_titles:
            continue

        seen_titles.add(tip["title"])
        tip.pop("priority")
        unique_tips.append(tip)

        if len(unique_tips) == 5:
            break

    return {
        "summary": SUMMARY.get(category, SUMMARY["Moderate Concern"]),
        "tips": unique_tips,
    }