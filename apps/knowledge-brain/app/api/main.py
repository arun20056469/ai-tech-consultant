"""FastAPI entrypoint for the Knowledge Brain."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_settings
from ..db import init_db, json_dumps, json_loads, new_id, rows_to_dicts, session, utcnow
from ..ingestion.service import (
    IngestResult,
    ingest_fixtures,
    ingest_sitemap,
    seed_text_document,
)
from ..retrieval.answerer import answer_question
from .schemas import (
    EscalationResolveRequest,
    FeedbackRequest,
    IngestRequest,
    IngestResponse,
    QueryRequest,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AI Tech Consultant - Knowledge Brain",
    version=settings.version,
    description="Grounded product knowledge with citations, abstention and escalation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")] if settings.cors_origins else ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_admin(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    if not settings.api_key:
        return
    token = x_api_key
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    if token != settings.api_key:
        raise HTTPException(status_code=401, detail={"error": "unauthorized", "message": "Valid API key required"})


@app.get("/health", tags=["ops"])
def health() -> dict:
    try:
        with session() as conn:
            articles = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"]
            chunks = conn.execute("SELECT COUNT(*) AS n FROM chunks c JOIN articles a ON a.article_id=c.article_id AND a.version=c.version WHERE a.active=1").fetchone()["n"]
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": settings.version,
            "database": "ok",
            "active_articles": articles,
            "active_chunks": chunks,
            "llm": "claude" if settings.llm_active else "extractive-offline",
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"error": "unhealthy", "message": str(exc)}) from exc


@app.post("/v1/query", tags=["knowledge"])
def query(request: QueryRequest) -> dict:
    try:
        return answer_question(
            question=request.question,
            top_k=request.top_k,
            filters=request.filters,
            conversation_id=request.conversation_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail={"error": "query_failed", "message": str(exc)}) from exc


@app.post("/v1/ingest", response_model=IngestResponse, tags=["admin"], dependencies=[Depends(require_admin)])
def ingest(request: IngestRequest) -> IngestResponse:
    try:
        if request.source == "sitemap":
            if not request.sitemap_url:
                raise HTTPException(status_code=400, detail={"error": "missing_sitemap_url"})
            result: IngestResult = ingest_sitemap(request.sitemap_url)
        else:
            result = ingest_fixtures()
        return IngestResponse(**result.as_dict())
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail={"error": "no_source", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"error": "ingest_failed", "message": str(exc)}) from exc


@app.get("/v1/ingest/{job_id}", tags=["admin"], dependencies=[Depends(require_admin)])
def ingest_status(job_id: str) -> dict:
    with session() as conn:
        job = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail={"error": "job_not_found"})
        items = conn.execute("SELECT * FROM job_items WHERE job_id=? ORDER BY updated_at", (job_id,)).fetchall()
    payload = dict(job)
    payload["summary"] = json_loads(payload.get("summary"), {})
    payload["items"] = rows_to_dicts(items)
    return payload


@app.post("/v1/feedback", tags=["knowledge"])
def feedback(request: FeedbackRequest) -> dict:
    feedback_id = new_id("fb")
    with session() as conn:
        conn.execute(
            "INSERT INTO feedback(feedback_id, question, answer, rating, correction, status, citations, request_id, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                feedback_id,
                request.question,
                request.answer,
                request.rating,
                request.correction,
                "open",
                json_dumps(request.citations),
                request.request_id,
                utcnow(),
            ),
        )
        conn.commit()
    return {"feedback_id": feedback_id, "status": "stored"}


@app.get("/v1/escalations", tags=["admin"], dependencies=[Depends(require_admin)])
def list_escalations(status: str = Query(default="open", pattern="^(open|resolved|all)$")) -> dict:
    query = "SELECT * FROM escalations"
    params: list[str] = []
    if status != "all":
        query += " WHERE status=?"
        params.append(status)
    query += " ORDER BY created_at DESC LIMIT 100"
    with session() as conn:
        rows = conn.execute(query, params).fetchall()
    return {"escalations": rows_to_dicts(rows), "count": len(rows)}


@app.post("/v1/escalations/{escalation_id}/resolve", tags=["admin"], dependencies=[Depends(require_admin)])
def resolve_escalation(escalation_id: str, request: EscalationResolveRequest) -> dict:
    with session() as conn:
        row = conn.execute("SELECT * FROM escalations WHERE escalation_id=?", (escalation_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": "escalation_not_found"})
        conn.execute(
            "UPDATE escalations SET status='resolved', expert_answer=?, resolved_at=? WHERE escalation_id=?",
            (request.expert_answer, utcnow(), escalation_id),
        )
        conn.commit()
    ingested = None
    if request.add_to_knowledge:
        title = f"Expert answer: {row['question'][:70]}"
        result = seed_text_document(
            url=f"expert://{escalation_id}",
            title=title,
            body=request.expert_answer,
        )
        ingested = result.as_dict()
    return {"escalation_id": escalation_id, "status": "resolved", "ingested": ingested}


@app.get("/v1/articles/{article_id}", tags=["admin"], dependencies=[Depends(require_admin)])
def get_article(article_id: str) -> dict:
    with session() as conn:
        versions = conn.execute(
            "SELECT * FROM articles WHERE article_id=? ORDER BY version DESC", (article_id,)
        ).fetchall()
        if not versions:
            raise HTTPException(status_code=404, detail={"error": "article_not_found"})
        images = conn.execute(
            "SELECT * FROM images WHERE article_id=? ORDER BY version DESC", (article_id,)
        ).fetchall()
    return {"article_id": article_id, "versions": rows_to_dicts(versions), "images": rows_to_dicts(images)}


@app.get("/v1/stats", tags=["ops"])
def stats() -> dict:
    with session() as conn:
        articles = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"]
        chunks = conn.execute(
            "SELECT COUNT(*) AS n FROM chunks c JOIN articles a ON a.article_id=c.article_id AND a.version=c.version WHERE a.active=1"
        ).fetchone()["n"]
        images = conn.execute(
            "SELECT COUNT(*) AS n FROM images i JOIN articles a ON a.article_id=i.article_id AND a.version=i.version WHERE a.active=1"
        ).fetchone()["n"]
        queries = conn.execute("SELECT COUNT(*) AS n FROM query_log").fetchone()["n"]
        answered = conn.execute("SELECT COUNT(*) AS n FROM query_log WHERE status='answered'").fetchone()["n"]
        avg_latency = conn.execute("SELECT COALESCE(AVG(latency_ms), 0) AS v FROM query_log").fetchone()["v"]
        open_escalations = conn.execute("SELECT COUNT(*) AS n FROM escalations WHERE status='open'").fetchone()["n"]
        last_job = conn.execute("SELECT * FROM jobs ORDER BY started_at DESC LIMIT 1").fetchone()
    return {
        "active_articles": articles,
        "active_chunks": chunks,
        "active_images": images,
        "queries": queries,
        "answered": answered,
        "answer_rate": round(answered / queries, 3) if queries else 0.0,
        "avg_latency_ms": round(avg_latency, 1),
        "open_escalations": open_escalations,
        "last_job": json_loads(last_job["summary"], {}) if last_job else None,
    }
