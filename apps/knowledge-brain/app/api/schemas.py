"""Request/response schemas for the public Knowledge API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=20)
    filters: dict[str, Any] = Field(default_factory=dict)
    conversation_id: str | None = None


class Citation(BaseModel):
    article_id: str
    title: str
    url: str
    section: str
    quote: str
    image_refs: list[str] = Field(default_factory=list)


class Escalation(BaseModel):
    created: bool
    ticket_id: str | None = None


class QueryResponse(BaseModel):
    answer: str
    status: Literal["answered", "needs_human", "no_evidence"]
    confidence: float
    citations: list[Citation]
    escalation: Escalation
    request_id: str
    conversation_id: str | None = None
    latency_ms: float
    evidence_ids: list[str] = Field(default_factory=list)
    model: str


class IngestRequest(BaseModel):
    source: Literal["fixtures", "sitemap"] = "fixtures"
    sitemap_url: str | None = None


class IngestResponse(BaseModel):
    job_id: str
    source: str
    status: str
    added: int
    updated: int
    unchanged: int
    removed: int
    failed: int
    chunks: int
    images: int
    duration_ms: float


class FeedbackRequest(BaseModel):
    question: str
    answer: str | None = None
    rating: Literal["up", "down", "correction"] = "up"
    correction: str | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    request_id: str | None = None


class EscalationResolveRequest(BaseModel):
    expert_answer: str = Field(min_length=2)
    add_to_knowledge: bool = True
