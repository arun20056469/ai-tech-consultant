"""API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TranscriptCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=20)
    source: str = Field(default="upload", max_length=200)


class AnalyzeRequest(BaseModel):
    transcript_id: str
    project_name: str | None = Field(default=None, max_length=200)


class CompareRequest(BaseModel):
    transcript_id: str
    apply: bool = False


class ApproveRequest(BaseModel):
    approved_by: str = Field(min_length=2, max_length=120)
