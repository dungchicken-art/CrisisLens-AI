from __future__ import annotations

from collections import Counter


def compose_brief(events: list[dict]) -> str:
    if not events:
        return "No active events have been clustered yet."
    top_categories = Counter(event["category"] for event in events).most_common(3)
    top_event = events[0]
    category_summary = ", ".join(f"{category} x{count}" for category, count in top_categories)
    return (
        f"Current posture is led by '{top_event['title']}' with evidence score "
        f"{top_event['evidence_score']}. Dominant categories: {category_summary}."
    )

