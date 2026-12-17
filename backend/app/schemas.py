from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    publisher: str = ""
    source_type: str = "other"
    original_url: str | None = None
    publication_date: str | None = None
    effective_date: str | None = None
    region: str | None = None
    language: str = "English"
    licence_terms: str | None = None
    permission_status: Literal["pending", "approved", "excluded"] = "pending"
    sensitive: bool = False
    notes: str | None = None


class ResearchRequest(BaseModel):
    question: str = Field(min_length=8, max_length=2000)
    language: Literal["auto", "English", "Hindi", "Kannada"] = "auto"
    region: str | None = None
    category: str = "general"
    approved_only: bool = True
    workflow_variant: Literal["B1", "B2", "B3"] = "B3"


class ReviewRequest(BaseModel):
    decision: Literal["approved", "rejected", "revision_requested"]
    reviewer: str = Field(min_length=1, max_length=120)
    note: str = ""


class ReportEdit(BaseModel):
    markdown: str = Field(min_length=1)
