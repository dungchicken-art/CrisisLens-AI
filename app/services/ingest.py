from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.config import Settings
from app.providers.bootstrap_feed import BootstrapProvider
from app.providers.gdelt_provider import GDELTProvider
from app.providers.rss_provider import RSSProvider
from app.services.clustering import build_event_clusters
from app.services.repository import Repository


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def build_live_providers(settings: Settings) -> list:
    return [
        GDELTProvider(query=settings.default_query, max_records=50, timespan="1day"),
        RSSProvider(
            name="iaea-rss",
            feed_url="https://www.iaea.org/newscenter/rss",
            source_id="source-iaea",
            source_name="IAEA",
            source_type="official",
            reliability_tier="A",
            is_official=True,
            homepage="https://www.iaea.org/newscenter",
            default_tags=["nuclear", "official"],
        ),
    ]


def ingest_from_provider(repo: Repository, provider) -> dict:
    started_at = utc_now()
    articles = provider.fetch()
    discovered = len(articles)
    stored = 0
    for article in articles:
        article["provider"] = article.get("provider", provider.name)
        article["collected_at"] = article.get("collected_at", utc_now())
        repo.upsert_source(article["source"])
        if repo.upsert_article(article):
            stored += 1

    events_built = rebuild_events(repo)
    run = {
        "id": f"run-{uuid4().hex[:12]}",
        "provider": provider.name,
        "started_at": started_at,
        "finished_at": utc_now(),
        "articles_discovered": discovered,
        "articles_stored": stored,
        "events_built": events_built,
        "status": "success",
        "notes": None,
    }
    repo.create_pipeline_run(run)
    return run


def bootstrap(repo: Repository, settings: Settings) -> dict:
    provider = BootstrapProvider(settings.bootstrap_data_path)
    return ingest_from_provider(repo, provider)


def ingest_live_cycle(repo: Repository, settings: Settings) -> tuple[list[dict], list[str]]:
    runs: list[dict] = []
    failures: list[str] = []
    for provider in build_live_providers(settings):
        try:
            runs.append(ingest_from_provider(repo, provider))
        except Exception as exc:  # pragma: no cover - intended as operational guardrail
            failures.append(f"{provider.name}: {exc}")
    return runs, failures


def rebuild_events(repo: Repository) -> int:
    articles = repo.list_articles()
    events = build_event_clusters(articles)
    repo.replace_events(events)
    return len(events)
