from __future__ import annotations

from datetime import UTC, datetime


TIER_WEIGHT = {
    "A": 1.0,
    "B": 0.8,
    "C": 0.45,
    "D": 0.2,
}


def evidence_label(score: float) -> str:
    if score >= 80:
        return "high"
    if score >= 60:
        return "medium"
    return "low"


def compute_event_score(articles: list[dict], claims: list[dict]) -> float:
    tiers = [TIER_WEIGHT.get(article.get("source_tier", "D"), 0.2) for article in articles]
    tier_score = 25 * (sum(tiers) / max(len(tiers), 1))

    source_count = len({article["source_id"] for article in articles})
    independent_score = min(20, max(0, source_count - 1) * 6 + 2)

    locations = {claim.get("location") for claim in claims if claim.get("location")}
    consistency_score = 15 if len(locations) <= 2 else 9

    official_confirmations = sum(1 for article in articles if article.get("is_official"))
    official_score = min(15, official_confirmations * 7.5)

    latest = max(datetime.fromisoformat(article["published_at"]) for article in articles)
    hours_since_update = max(
        0.0,
        (datetime.now(UTC) - latest.astimezone(UTC)).total_seconds() / 3600,
    )
    recency_score = 10 if hours_since_update <= 24 else 7 if hours_since_update <= 72 else 4

    claim_confidence = sum(claim["confidence"] for claim in claims) / max(len(claims), 1)
    clarity_score = min(10, claim_confidence * 10)

    contradictions = sum(1 for article in articles if article.get("contradiction_flag"))
    noise_penalty = min(5, contradictions * 2)

    return round(
        max(
            0.0,
            tier_score + independent_score + consistency_score + official_score + recency_score + clarity_score - noise_penalty,
        ),
        1,
    )

