from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from app.services.scoring import compute_event_score, evidence_label


STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "near", "amid",
    "after", "before", "about", "says", "say", "told", "latest", "update", "war",
    "iran", "iranian", "global", "world", "news", "report", "reports", "reported",
}

CATEGORY_KEYWORDS = {
    "military": {"strike", "missile", "drone", "blockade", "airbase", "attack", "military", "naval"},
    "nuclear": {"nuclear", "reactor", "iaea", "bushehr", "radiation", "uranium"},
    "cyber": {"cyber", "spyware", "hacked", "malware", "network", "digital"},
    "misinformation": {"ai", "deepfake", "propaganda", "narrative", "meme", "misinformation"},
    "energy": {"oil", "energy", "hormuz", "shipping", "tankers", "lng", "supply"},
    "diplomacy": {"talks", "diplomatic", "sanctions", "negotiation", "envoy", "ceasefire"},
}

ACTOR_HINTS = {
    "Iran": {"iran", "tehran", "iranian"},
    "United States": {"u.s.", "us", "united states", "trump", "washington"},
    "IAEA": {"iaea", "grossi"},
    "Israel": {"israel", "israeli"},
    "CISA": {"cisa"},
    "UN": {"un", "united nations"},
    "Shipping Operators": {"shipping", "tankers", "maritime"},
}

LOCATION_HINTS = {
    "Bushehr": {"bushehr"},
    "Strait of Hormuz": {"hormuz"},
    "Tehran": {"tehran"},
    "Gulf": {"gulf", "persian gulf"},
    "Regional": {"regional", "middle east"},
}

SEVERITY_HINTS = {
    "blockade": 90,
    "strike": 85,
    "attack": 80,
    "projectile": 80,
    "missile": 85,
    "cyber": 72,
    "spyware": 70,
    "nuclear": 88,
    "hormuz": 82,
    "sanctions": 68,
    "talks": 55,
    "ai": 60,
    "propaganda": 60,
}


def normalize_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-]+", text.lower())
    return {token for token in tokens if len(token) > 2 and token not in STOPWORDS}


def detect_category(text: str, tags: list[str]) -> str:
    tokens = normalize_tokens(" ".join([text, *tags]))
    scores = {category: len(tokens & keywords) for category, keywords in CATEGORY_KEYWORDS.items()}
    best_category, best_score = max(scores.items(), key=lambda item: item[1])
    return best_category if best_score > 0 else "strategic-watch"


def detect_actors(text: str) -> list[str]:
    lowered = text.lower()
    actors = [actor for actor, hints in ACTOR_HINTS.items() if any(hint in lowered for hint in hints)]
    return actors or ["Regional actors"]


def detect_location(text: str) -> str:
    lowered = text.lower()
    for location, hints in LOCATION_HINTS.items():
        if any(hint in lowered for hint in hints):
            return location
    return "Regional"


def derive_impacts(category: str, text: str) -> dict[str, int]:
    impacts = {
        "energy": 20,
        "maritime": 15,
        "cyber": 15,
        "nuclear": 10,
        "diplomatic": 20,
    }
    if category == "energy":
        impacts.update({"energy": 92, "maritime": 78, "diplomatic": 55})
    elif category == "military":
        impacts.update({"energy": 60, "maritime": 58, "diplomatic": 72})
    elif category == "cyber":
        impacts.update({"cyber": 90, "diplomatic": 45})
    elif category == "nuclear":
        impacts.update({"nuclear": 95, "energy": 72, "diplomatic": 80})
    elif category == "misinformation":
        impacts.update({"cyber": 62, "diplomatic": 54})
    elif category == "diplomacy":
        impacts.update({"diplomatic": 88, "energy": 42})

    lowered = text.lower()
    if "hormuz" in lowered or "shipping" in lowered or "tankers" in lowered:
        impacts["maritime"] = max(impacts["maritime"], 85)
    if "oil" in lowered or "lng" in lowered:
        impacts["energy"] = max(impacts["energy"], 88)
    if "bushehr" in lowered or "reactor" in lowered:
        impacts["nuclear"] = max(impacts["nuclear"], 97)
    return impacts


def compute_severity(text: str, impacts: dict[str, int]) -> int:
    lowered = text.lower()
    severity = 45
    for token, score in SEVERITY_HINTS.items():
        if token in lowered:
            severity = max(severity, score)
    severity = max(severity, round(sum(impacts.values()) / len(impacts) * 0.9))
    return min(100, severity)


def jaccard_similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def top_terms(tokens: list[set[str]], limit: int = 6) -> list[str]:
    counter: Counter[str] = Counter()
    for token_set in tokens:
        counter.update(token_set)
    return [term for term, _ in counter.most_common(limit)]


def build_event_clusters(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    enriched_articles = []
    for article in articles:
        text = " ".join([article["title"], article["summary"], " ".join(article.get("tags", []))])
        category = detect_category(text, article.get("tags", []))
        actors = detect_actors(text)
        location = detect_location(text)
        impacts = derive_impacts(category, text)
        tokens = normalize_tokens(text)
        claim = article["raw_payload"].get("claim") or {
            "actor": actors[0],
            "action": "reported",
            "target": category,
            "location": location,
            "occurred_at": article["published_at"],
            "polarity": "reported",
            "confidence": 0.55,
            "sentence": article["summary"],
        }
        enriched_articles.append(
            {
                **article,
                "category": category,
                "actors": actors,
                "location": location,
                "impacts": impacts,
                "tokens": tokens,
                "severity": compute_severity(text, impacts),
                "claim": claim,
            }
        )

    def parse_dt(value: str) -> datetime:
        return datetime.fromisoformat(value).astimezone(UTC)

    enriched_articles.sort(key=lambda item: parse_dt(item["published_at"]), reverse=True)
    clusters: list[dict[str, Any]] = []

    for article in enriched_articles:
        published_at = parse_dt(article["published_at"])
        match = None
        for cluster in clusters:
            cluster_dt = parse_dt(cluster["updated_at"])
            hours_delta = abs((cluster_dt - published_at).total_seconds()) / 3600
            overlap = jaccard_similarity(article["tokens"], cluster["tokens"])
            shared_actors = len(set(article["actors"]) & set(cluster["actors"]))
            location_match = article["location"] == cluster["location"]
            if article["category"] != cluster["category"]:
                continue
            if hours_delta > 96:
                continue
            if overlap >= 0.18 or shared_actors >= 1 or location_match:
                match = cluster
                break

        if match is None:
            clusters.append(
                {
                    "category": article["category"],
                    "actors": list(article["actors"]),
                    "location": article["location"],
                    "updated_at": article["published_at"],
                    "started_at": article["published_at"],
                    "articles": [article],
                    "tokens": set(article["tokens"]),
                    "impacts": dict(article["impacts"]),
                    "severity": article["severity"],
                }
            )
            continue

        match["articles"].append(article)
        match["tokens"].update(article["tokens"])
        match["actors"] = list(set(match["actors"]) | set(article["actors"]))
        match["updated_at"] = max(match["updated_at"], article["published_at"])
        match["started_at"] = min(match["started_at"], article["published_at"])
        match["severity"] = max(match["severity"], article["severity"])
        for key, value in article["impacts"].items():
            match["impacts"][key] = max(match["impacts"][key], value)

    finalized_clusters: list[dict[str, Any]] = []
    for cluster in clusters:
        articles_in_cluster = sorted(cluster["articles"], key=lambda item: item["published_at"], reverse=True)
        token_list = [article["tokens"] for article in articles_in_cluster]
        common_terms = top_terms(token_list, limit=7)
        articles_count = len(articles_in_cluster)
        source_count = len({article["source_id"] for article in articles_in_cluster})
        actor_summary = ", ".join(cluster["actors"][:3])
        headline = articles_in_cluster[0]["title"]
        title = headline if len(headline) <= 90 else f"{cluster['category'].title()} signal in {cluster['location']}"
        digest = hashlib.md5("|".join(sorted(article["id"] for article in articles_in_cluster)).encode("utf-8")).hexdigest()[:12]
        event_id = f"event-{digest}"
        claims = []
        for index, article in enumerate(articles_in_cluster, start=1):
            claim = article["claim"]
            claims.append(
                {
                    "id": f"claim-{digest}-{index}",
                    "event_id": event_id,
                    "article_id": article["id"],
                    "actor": claim.get("actor") or actor_summary,
                    "action": claim.get("action") or "reported",
                    "target": claim.get("target"),
                    "location": claim.get("location") or cluster["location"],
                    "occurred_at": claim.get("occurred_at") or article["published_at"],
                    "polarity": claim.get("polarity", "reported"),
                    "confidence": float(claim.get("confidence", 0.55)),
                    "sentence": claim.get("sentence") or article["summary"],
                }
            )
        score = compute_event_score(articles_in_cluster, claims)
        summary = (
            f"{articles_count} reports from {source_count} sources point to a "
            f"{cluster['category']} development centered on {cluster['location']}. "
            f"Primary actors: {actor_summary}."
        )
        finalized_clusters.append(
            {
                "id": event_id,
                "slug": f"{cluster['category']}-{digest}",
                "title": title,
                "summary": summary,
                "category": cluster["category"],
                "severity": cluster["severity"],
                "evidence_score": score,
                "confidence_label": evidence_label(score),
                "started_at": cluster["started_at"],
                "updated_at": cluster["updated_at"],
                "actor_summary": actor_summary,
                "geography": cluster["location"],
                "impacts": cluster["impacts"],
                "query_terms": common_terms,
                "article_ids": [article["id"] for article in articles_in_cluster],
                "claims": claims,
            }
        )

    finalized_clusters.sort(key=lambda item: (item["severity"], item["evidence_score"], item["updated_at"]), reverse=True)
    return finalized_clusters

