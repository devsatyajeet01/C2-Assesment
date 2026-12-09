"""API request/response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)


class CitationResponse(BaseModel):
    doc_id: str
    title: str
    section: str
    version: str
    date: str


class AskResponse(BaseModel):
    status: Literal["answered", "not_found"]
    answer: str
    citations: list[CitationResponse]