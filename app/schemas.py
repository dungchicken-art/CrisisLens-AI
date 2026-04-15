from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ImpactVector(BaseModel):
    energy: int = Field(default=0, ge=0, le=100)
    maritime: int = Field(default=0, ge=0, le=100)
    cyber: int = Field(default=0, ge=0, le=100)
    nuclear: int = Field(default=0, ge=0, le=100)
    diplomatic: int = Field(default=0, ge=0, le=100)


class SourceSummary(BaseModel):
    id: str
    name: str
    source_type: str
    reliability_tier: str
    is_official: bool
    homepage: str | None = None


class ClaimRecord(BaseModel):
    id: str
    actor: str
    action: str
    target: str | None = None
    location: str | None = None
    occurred_at: str | None = None
    polarity: str = "reported"
    confidence: float = 0.5
    sentence: str
    article_id: str


class ArticleSummary(BaseModel):
    id: str
    title: str
    summary: str
    published_at: str
    url: str
    source_name: str
    source_tier: str
    tags: list[str] = Field(default_factory=list)


class EventSummary(BaseModel):
    id: str
    title: str
    summary: str
    category: str
    severity: int
    evidence_score: float
    confidence_label: str
    started_at: str
    updated_at: str
    geography: str
    actor_summary: str
    impacts: ImpactVector
    sources: list[SourceSummary] = Field(default_factory=list)
    article_count: int = 0


class EventDetail(EventSummary):
    query_terms: list[str] = Field(default_factory=list)
    claims: list[ClaimRecord] = Field(default_factory=list)
    articles: list[ArticleSummary] = Field(default_factory=list)


class PipelineRun(BaseModel):
    id: str
    provider: str
    started_at: str
    finished_at: str
    articles_discovered: int
    articles_stored: int
    events_built: int
    status: str
    notes: str | None = None


class OverviewResponse(BaseModel):
    active_events: int
    ingested_articles: int
    official_sources: int
    average_evidence_score: float
    brief: str
    top_categories: list[dict[str, Any]]
    hot_events: list[EventSummary]


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)


class AskResponse(BaseModel):
    answer: str
    matched_events: list[EventSummary]
    citations: list[ArticleSummary]


class RefreshResponse(BaseModel):
    message: str
    run: PipelineRun
    overview: OverviewResponse


class LiveRefreshResponse(BaseModel):
    message: str
    runs: list[PipelineRun]
    failures: list[str] = Field(default_factory=list)
    overview: OverviewResponse
