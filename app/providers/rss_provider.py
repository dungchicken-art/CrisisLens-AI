from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import feedparser
import httpx


class RSSProvider:
    def __init__(
        self,
        *,
        name: str,
        feed_url: str,
        source_id: str,
        source_name: str,
        source_type: str,
        reliability_tier: str,
        is_official: bool,
        homepage: str,
        default_tags: list[str] | None = None,
    ) -> None:
        self.name = name
        self.feed_url = feed_url
        self.source = {
            "id": source_id,
            "name": source_name,
            "source_type": source_type,
            "reliability_tier": reliability_tier,
            "is_official": is_official,
            "homepage": homepage,
        }
        self.default_tags = default_tags or []

    def fetch(self) -> list[dict]:
        response = httpx.get(self.feed_url, timeout=20.0, follow_redirects=True)
        response.raise_for_status()
        parsed = feedparser.parse(response.text)
        articles: list[dict] = []
        for index, entry in enumerate(parsed.entries):
            published = None
            if entry.get("published"):
                try:
                    published = parsedate_to_datetime(entry.published).astimezone(UTC).isoformat()
                except (TypeError, ValueError):
                    published = None
            published = published or datetime.now(UTC).isoformat()
            summary = entry.get("summary") or entry.get("description") or entry.get("title") or "No summary."
            article_url = entry.get("link") or f"{self.name}-{index}-{published}"
            digest = hashlib.md5(article_url.encode("utf-8")).hexdigest()[:16]
            articles.append(
                {
                    "id": f"{self.name}-{digest}",
                    "provider": self.name,
                    "source": self.source,
                    "url": article_url,
                    "title": entry.get("title") or "Untitled",
                    "summary": summary,
                    "body": summary,
                    "language": "en",
                    "region": "global",
                    "published_at": published,
                    "tags": list(self.default_tags),
                    "claim": {
                        "actor": self.source["name"],
                        "action": "reported",
                        "target": "crisis developments",
                        "location": None,
                        "occurred_at": published,
                        "polarity": "reported",
                        "confidence": 0.58,
                        "sentence": summary,
                    },
                }
            )
        return articles
