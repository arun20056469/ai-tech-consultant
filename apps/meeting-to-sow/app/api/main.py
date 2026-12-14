"""FastAPI entrypoint for Meeting-to-SOW."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_settings
from ..knowledge_client import HttpKnowledgeClient
from ..service import ApprovalRequiredError, NotFoundError, SowService
from .schemas import AnalyzeRequest, ApproveRequest, CompareRequest, TranscriptCreate

settings = get_settings()
service = SowService(HttpKnowledgeClient())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    service.init()
    yield


app = FastAPI(
    title="AI Tech Consultant - Meeting to Scope of Work",
    version=settings.version,
    description="Turn meeting transcripts into reviewed scope, estimates, proposals and change logs.",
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
        raise HTTPException(status_code=401, detail={"error": "unauthorized"})


def _handle(error: Exception) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail={"error": "not_found", "message": str(error)})
    if isinstance(error, ApprovalRequiredError):
        return HTTPException(status_code=409, detail={"error": "approval_required", "message": str(error)})
    if isinstance(error, ValueError):
        return HTTPException(status_code=400, detail={"error": "invalid_request", "message": str(error)})
    return HTTPException(status_code=500, detail={"error": "internal_error", "message": str(error)})


@app.get("/health", tags=["ops"])
def health() -> dict:
    stats = service.stats()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.version,
        "transcripts": stats["transcripts"],
        "knowledge_api": settings.knowledge_base_url,
        "llm": "claude" if settings.llm_active else "deterministic-offline",
    }


@app.get("/v1/transcripts", tags=["transcripts"])
def list_transcripts() -> dict:
    transcripts = service.list_transcripts()
    return {"transcripts": transcripts, "count": len(transcripts)}


@app.get("/v1/transcripts/{transcript_id}", tags=["transcripts"])
def get_transcript(transcript_id: str) -> dict:
    try:
        return service.get_transcript(transcript_id)
    except Exception as error:
        raise _handle(error) from error


@app.post("/v1/transcripts", tags=["transcripts"], dependencies=[Depends(require_admin)])
def create_transcript(request: TranscriptCreate) -> dict:
    try:
        return service.create_transcript(request.name, request.content, request.source)
    except Exception as error:
        raise _handle(error) from error


@app.post("/v1/analyze", tags=["analysis"])
def analyze(request: AnalyzeRequest) -> dict:
    try:
        return service.analyze(request.transcript_id, request.project_name)
    except Exception as error:
        raise _handle(error) from error


@app.get("/v1/projects", tags=["projects"])
def list_projects() -> dict:
    projects = service.list_projects()
    return {"projects": projects, "count": len(projects)}


@app.get("/v1/projects/{project_id}", tags=["projects"])
def get_project(project_id: str) -> dict:
    try:
        return service.get_project(project_id)
    except Exception as error:
        raise _handle(error) from error


@app.post("/v1/projects/{project_id}/compare", tags=["analysis"])
def compare(project_id: str, request: CompareRequest) -> dict:
    try:
        return service.compare(project_id, request.transcript_id, request.apply)
    except Exception as error:
        raise _handle(error) from error


@app.get("/v1/projects/{project_id}/changes", tags=["analysis"])
def list_changes(project_id: str) -> dict:
    try:
        changes = service.list_changes(project_id)
        return {"changes": changes, "count": len(changes)}
    except Exception as error:
        raise _handle(error) from error


@app.post("/v1/projects/{project_id}/approve", tags=["approval"])
def approve(project_id: str, request: ApproveRequest) -> dict:
    try:
        return service.approve(project_id, request.approved_by)
    except Exception as error:
        raise _handle(error) from error


@app.get("/v1/projects/{project_id}/proposal", tags=["approval"])
def get_proposal(
    project_id: str,
    require_approval: bool = Query(default=True),
) -> dict:
    try:
        return service.export_proposal(project_id, require_approval)
    except Exception as error:
        raise _handle(error) from error


@app.get("/v1/stats", tags=["ops"])
def stats() -> dict:
    return service.stats()
