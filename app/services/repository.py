from __future__ import annotations

import json
from typing import Any

from app.database import Database


class Repository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def init_schema(self) -> None:
        schema = """
        CREATE TABLE IF NOT EXISTS sources (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            reliability_tier TEXT NOT NULL,
            is_official INTEGER NOT NULL DEFAULT 0,
            homepage TEXT
        );

        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            provider TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            body TEXT NOT NULL,
            language TEXT NOT NULL,
            region TEXT,
            published_at TEXT NOT NULL,
            collected_at TEXT NOT NULL,
            tags_json TEXT NOT NULL,
            raw_payload_json TEXT NOT NULL,
            source_tier TEXT NOT NULL,
            contradiction_flag INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(source_id) REFERENCES sources(id)
        );

        CREATE TABLE IF NOT EXISTS events (
            id TEXT PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            category TEXT NOT NULL,
            severity INTEGER NOT NULL,
            evidence_score REAL NOT NULL,
            confidence_label TEXT NOT NULL,
            started_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            actor_summary TEXT NOT NULL,
            geography TEXT NOT NULL,
            impacts_json TEXT NOT NULL,
            query_terms_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS event_articles (
            event_id TEXT NOT NULL,
            article_id TEXT NOT NULL,
            PRIMARY KEY(event_id, article_id),
            FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE,
            FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS claims (
            id TEXT PRIMARY KEY,
            event_id TEXT NOT NULL,
            article_id TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            location TEXT,
            occurred_at TEXT,
            polarity TEXT NOT NULL,
            confidence REAL NOT NULL,
            sentence TEXT NOT NULL,
            FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE,
            FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT NOT NULL,
            articles_discovered INTEGER NOT NULL,
            articles_stored INTEGER NOT NULL,
            events_built INTEGER NOT NULL,
            status TEXT NOT NULL,
            notes TEXT
        );
        """
        with self.database.connect() as connection:
            connection.executescript(schema)

    def upsert_source(self, source: dict[str, Any]) -> None:
        query = """
        INSERT INTO sources (id, name, source_type, reliability_tier, is_official, homepage)
        VALUES (:id, :name, :source_type, :reliability_tier, :is_official, :homepage)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            source_type = excluded.source_type,
            reliability_tier = excluded.reliability_tier,
            is_official = excluded.is_official,
            homepage = excluded.homepage;
        """
        with self.database.connect() as connection:
            connection.execute(
                query,
                {
                    **source,
                    "is_official": int(bool(source.get("is_official"))),
                },
            )

    def upsert_article(self, article: dict[str, Any]) -> bool:
        query = """
        INSERT INTO articles (
            id, source_id, provider, url, title, summary, body, language, region,
            published_at, collected_at, tags_json, raw_payload_json, source_tier, contradiction_flag
        )
        VALUES (
            :id, :source_id, :provider, :url, :title, :summary, :body, :language, :region,
            :published_at, :collected_at, :tags_json, :raw_payload_json, :source_tier, :contradiction_flag
        )
        ON CONFLICT(id) DO UPDATE SET
            source_id = excluded.source_id,
            provider = excluded.provider,
            url = excluded.url,
            title = excluded.title,
            summary = excluded.summary,
            body = excluded.body,
            language = excluded.language,
            region = excluded.region,
            published_at = excluded.published_at,
            collected_at = excluded.collected_at,
            tags_json = excluded.tags_json,
            raw_payload_json = excluded.raw_payload_json,
            source_tier = excluded.source_tier,
            contradiction_flag = excluded.contradiction_flag;
        """
        payload = {
            "id": article["id"],
            "source_id": article["source"]["id"],
            "provider": article["provider"],
            "url": article["url"],
            "title": article["title"],
            "summary": article["summary"],
            "body": article.get("body") or article["summary"],
            "language": article.get("language", "en"),
            "region": article.get("region"),
            "published_at": article["published_at"],
            "collected_at": article["collected_at"],
            "tags_json": json.dumps(article.get("tags", [])),
            "raw_payload_json": json.dumps(article),
            "source_tier": article["source"]["reliability_tier"],
            "contradiction_flag": int(bool(article.get("contradiction_flag"))),
        }
        with self.database.connect() as connection:
            existed = connection.execute("SELECT 1 FROM articles WHERE id = ?", (article["id"],)).fetchone()
            connection.execute(query, payload)
        return not bool(existed)

    def list_articles(self) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT articles.*, sources.name AS source_name, sources.source_type, sources.is_official, sources.homepage
                FROM articles
                JOIN sources ON sources.id = articles.source_id
                ORDER BY published_at DESC
                """
            ).fetchall()
        return [self._decode_article_row(row) for row in rows]

    def replace_events(self, events: list[dict[str, Any]]) -> None:
        with self.database.connect() as connection:
            connection.execute("DELETE FROM claims")
            connection.execute("DELETE FROM event_articles")
            connection.execute("DELETE FROM events")

            for event in events:
                connection.execute(
                    """
                    INSERT INTO events (
                        id, slug, title, summary, category, severity, evidence_score, confidence_label,
                        started_at, updated_at, actor_summary, geography, impacts_json, query_terms_json
                    )
                    VALUES (
                        :id, :slug, :title, :summary, :category, :severity, :evidence_score, :confidence_label,
                        :started_at, :updated_at, :actor_summary, :geography, :impacts_json, :query_terms_json
                    )
                    """,
                    {
                        **event,
                        "impacts_json": json.dumps(event["impacts"]),
                        "query_terms_json": json.dumps(event["query_terms"]),
                    },
                )
                for article_id in event["article_ids"]:
                    connection.execute(
                        "INSERT INTO event_articles (event_id, article_id) VALUES (?, ?)",
                        (event["id"], article_id),
                    )
                for claim in event["claims"]:
                    connection.execute(
                        """
                        INSERT INTO claims (
                            id, event_id, article_id, actor, action, target, location, occurred_at,
                            polarity, confidence, sentence
                        )
                        VALUES (
                            :id, :event_id, :article_id, :actor, :action, :target, :location,
                            :occurred_at, :polarity, :confidence, :sentence
                        )
                        """,
                        claim,
                    )

    def create_pipeline_run(self, run: dict[str, Any]) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO pipeline_runs (
                    id, provider, started_at, finished_at, articles_discovered, articles_stored,
                    events_built, status, notes
                )
                VALUES (
                    :id, :provider, :started_at, :finished_at, :articles_discovered, :articles_stored,
                    :events_built, :status, :notes
                )
                """,
                run,
            )

    def list_pipeline_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM pipeline_runs
                ORDER BY finished_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return rows

    def count_articles(self) -> int:
        with self.database.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM articles").fetchone()
        return int(row["count"])

    def list_sources(self) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM sources
                ORDER BY is_official DESC, reliability_tier ASC, name ASC
                """
            ).fetchall()
        for row in rows:
            row["is_official"] = bool(row["is_official"])
        return rows

    def list_events(
        self,
        *,
        limit: int = 20,
        category: str | None = None,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if category:
            clauses.append("category = ?")
            params.append(category)
        if q:
            clauses.append("(title LIKE ? OR summary LIKE ? OR query_terms_json LIKE ?)")
            query = f"%{q}%"
            params.extend([query, query, query])
        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.database.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM events
                {where_clause}
                ORDER BY severity DESC, evidence_score DESC, updated_at DESC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return [self._decorate_event(row) for row in rows]

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        if not row:
            return None
        return self._decorate_event(row)

    def get_event_articles(self, event_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT articles.*, sources.name AS source_name
                FROM event_articles
                JOIN articles ON articles.id = event_articles.article_id
                JOIN sources ON sources.id = articles.source_id
                WHERE event_articles.event_id = ?
                ORDER BY articles.published_at DESC
                """,
                (event_id,),
            ).fetchall()
        return [self._decode_article_row(row) for row in rows]

    def get_event_claims(self, event_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM claims
                WHERE event_id = ?
                ORDER BY confidence DESC, occurred_at DESC
                """,
                (event_id,),
            ).fetchall()
        return rows

    def _decode_article_row(self, row: dict[str, Any]) -> dict[str, Any]:
        row["tags"] = json.loads(row.pop("tags_json"))
        row["raw_payload"] = json.loads(row.pop("raw_payload_json"))
        row["is_official"] = bool(row.get("is_official", 0))
        return row

    def _decorate_event(self, row: dict[str, Any]) -> dict[str, Any]:
        row["impacts"] = json.loads(row.pop("impacts_json"))
        row["query_terms"] = json.loads(row.pop("query_terms_json"))
        articles = self.get_event_articles(row["id"])
        sources_by_id = {source["id"]: source for source in self.list_sources()}
        source_ids_seen: set[str] = set()
        sources: list[dict[str, Any]] = []
        for article in articles:
            source_id = article["source_id"]
            if source_id in source_ids_seen:
                continue
            source_ids_seen.add(source_id)
            source = sources_by_id.get(source_id)
            if source:
                sources.append(source)
        row["sources"] = sources
        row["article_count"] = len(articles)
        return row
