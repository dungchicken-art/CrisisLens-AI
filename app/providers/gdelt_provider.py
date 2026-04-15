from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx


class GDELTProvider:
    name = "gdelt"
    base_url = "https://api.gdeltproject.org/api/v2/doc/doc"

    def __init__(self, query: str, mode: str = "ArtList", max_records: int = 50, timespan: str = "1day") -> None:
        self.query = query
        self.mode = mode
        self.max_records = max_records
        self.timespan = timespan

    def build_url(self) -> str:
        params = {
            "query": self.query,
            "mode": self.mode,
            "maxrecords": self.max_records,
            "timespan": self.timespan,
            "format": "json",
        }
        return f"{self.base_url}?{urlencode(params)}"

    def fetch(self) -> list[dict]:
        response = httpx.get(self.build_url(), timeout=20.0)
        response.raise_for_status()
        payload = response.json()
        articles: list[dict] = []
        for item in payload.get("articles", []):
            source_name = item.get("domain") or item.get("sourceCountry") or "Unknown"
            published_at = item.get("seendate") or datetime.now(UTC).isoformat()
            article_url = item.get("url") or f"{source_name}-{published_at}"
            digest = hashlib.md5(article_url.encode("utf-8")).hexdigest()[:16]
            articles.append(
                {
                    "id": f"gdelt-{digest}",
                    "provider": self.name,
                    "source": {
                        "id": f"source-{source_name.lower().replace('.', '-')}",
                        "name": source_name,
                        "source_type": "news",
                        "reliability_tier": "B",
                        "is_official": False,
                        "homepage": item.get("url"),
                    },
                    "url": article_url,
                    "title": item.get("title") or "Untitled",
                    "summary": item.get("snippet") or "No summary available.",
                    "body": item.get("snippet") or "",
                    "language": "en",
                    "region": item.get("sourceCountry") or "global",
                    "published_at": published_at,
                    "tags": [tag for tag in [item.get("theme"), item.get("tone")] if tag],
                    "claim": {
                        "actor": source_name,
                        "action": "reported",
                        "target": "Iran crisis",
                        "location": item.get("sourceCountry"),
                        "occurred_at": published_at,
                        "polarity": "reported",
                        "confidence": 0.52,
                        "sentence": item.get("snippet") or item.get("title") or "Reported by provider.",
                    },
                }
            )
        return articles
