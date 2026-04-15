from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Database
from app.schemas import (
    AskRequest,
    AskResponse,
    EventDetail,
    EventSummary,
    LiveRefreshResponse,
    OverviewResponse,
    PipelineRun,
    RefreshResponse,
    SourceSummary,
)
from app.services.briefing import compose_brief
from app.services.ingest import bootstrap, ingest_live_cycle
from app.services.qa import answer_question
from app.services.repository import Repository


database = Database(settings.db_path)
repository = Repository(database)
STATIC_DIR = Path(__file__).resolve().parent / "static"


def build_overview() -> OverviewResponse:
    events = repository.list_events(limit=6)
    sources = repository.list_sources()
    average_score = round(
        sum(event["evidence_score"] for event in events) / max(len(events), 1),
        1,
    )
    categories: dict[str, int] = {}
    for event in repository.list_events(limit=50):
        categories[event["category"]] = categories.get(event["category"], 0) + 1
    top_categories = [
        {"category": category, "count": count}
        for category, count in sorted(categories.items(), key=lambda item: item[1], reverse=True)
    ][:5]
    return OverviewResponse(
        active_events=len(repository.list_events(limit=100)),
        ingested_articles=repository.count_articles(),
        official_sources=sum(1 for source in sources if source["is_official"]),
        average_evidence_score=average_score,
        brief=compose_brief(events),
        top_categories=top_categories,
        hot_events=[EventSummary(**event) for event in events],
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    repository.init_schema()
    if settings.bootstrap_on_start and repository.count_articles() == 0:
        bootstrap(repository, settings)
    yield


app = FastAPI(title=settings.project_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "project": settings.project_name}


@app.get("/api/overview", response_model=OverviewResponse)
async def overview() -> OverviewResponse:
    return build_overview()


@app.get("/api/sources", response_model=list[SourceSummary])
async def sources() -> list[SourceSummary]:
    return [SourceSummary(**source) for source in repository.list_sources()]


@app.get("/api/events", response_model=list[EventSummary])
async def events(
    limit: int = Query(default=20, ge=1, le=100),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[EventSummary]:
    rows = repository.list_events(limit=limit, category=category, q=q)
    return [EventSummary(**row) for row in rows]


@app.get("/api/events/{event_id}", response_model=EventDetail)
async def event_detail(event_id: str) -> EventDetail:
    event = repository.get_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found.")
    event["claims"] = repository.get_event_claims(event_id)
    event["articles"] = repository.get_event_articles(event_id)
    return EventDetail(**event)


@app.get("/api/pipeline/runs", response_model=list[PipelineRun])
async def pipeline_runs() -> list[PipelineRun]:
    return [PipelineRun(**run) for run in repository.list_pipeline_runs()]


@app.post("/api/pipeline/refresh-bootstrap", response_model=RefreshResponse)
async def refresh_bootstrap() -> RefreshResponse:
    run = bootstrap(repository, settings)
    return RefreshResponse(
        message="Bootstrap dataset ingested and events rebuilt.",
        run=PipelineRun(**run),
        overview=build_overview(),
    )


@app.post("/api/pipeline/refresh-live", response_model=LiveRefreshResponse)
async def refresh_live() -> LiveRefreshResponse:
    runs, failures = ingest_live_cycle(repository, settings)
    return LiveRefreshResponse(
        message="Live providers executed.",
        runs=[PipelineRun(**run) for run in runs],
        failures=failures,
        overview=build_overview(),
    )


@app.post("/api/ask", response_model=AskResponse)
async def ask(payload: AskRequest) -> AskResponse:
    current_events = repository.list_events(limit=25)
    event_articles_lookup = {
        event["id"]: repository.get_event_articles(event["id"])
        for event in current_events
    }
    answer, matched_events, citations = answer_question(payload.question, current_events, event_articles_lookup)
    return AskResponse(
        answer=answer,
        matched_events=[EventSummary(**event) for event in matched_events],
        citations=[
            {
                "id": article["id"],
                "title": article["title"],
                "summary": article["summary"],
                "published_at": article["published_at"],
                "url": article["url"],
                "source_name": article["source_name"],
                "source_tier": article["source_tier"],
                "tags": article["tags"],
            }
            for article in citations
        ],
    )
