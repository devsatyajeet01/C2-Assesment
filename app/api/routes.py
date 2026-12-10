"""HTTP routes: /health, /ask, /. """

from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from app.agent.service import run_question
from app.api.deps import (
    get_audit_logger,
    get_chat_llm,
    get_knowledge_service_for_request,
    require_principal,
)
from app.api.schemas import AskRequest, AskResponse, CitationResponse
from app.auth.principal import Principal
from app.core.constants import IDK_MESSAGE

_STATIC_DIR = Path(__file__).resolve().parent / "static"
router = APIRouter()


@router.get("/health")
def health() -> JSONResponse:
    return JSONResponse(content={})


@router.get("/")
def chat_ui() -> FileResponse:
    return FileResponse(
        _STATIC_DIR / "index.html",
        media_type="text/html",
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    request: Request,
    principal: Principal = Depends(require_principal),
) -> AskResponse:
    audit = get_audit_logger(request)
    start = getattr(request.state, "ask_start", time.perf_counter())
    question = body.question.strip()
    try:
        result = run_question(
            principal,
            question,
            knowledge=get_knowledge_service_for_request(request),
            llm=get_chat_llm(),
        )
    except Exception:
        audit.log(
            tool="ask",
            outcome="error",
            key_id=principal.key_id,
            team=principal.team,
            query=question,
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        raise HTTPException(
            status_code=503,
            detail="Service temporarily unavailable",
        ) from None

    if result.status == "answered":
        audit.log(
            tool="ask",
            outcome="ok",
            key_id=principal.key_id,
            team=principal.team,
            query=question,
            result_count=len(result.citations),
            latency_ms=(time.perf_counter() - start) * 1000,
            ask_phases=result.ask_phases,
        )
        citations = [
            CitationResponse(
                doc_id=item["doc_id"],
                title=item["title"],
                section=item["section"],
                version=item["version"],
                date=item["date"],
            )
            for item in result.citations
        ]
        return AskResponse(status="answered", answer=result.answer, citations=citations)

    audit.log(
        tool="ask",
        outcome="not_found",
        key_id=principal.key_id,
        team=principal.team,
        query=question,
        result_count=0,
        latency_ms=(time.perf_counter() - start) * 1000,
        ask_phases=result.ask_phases,
    )
    return AskResponse(status="not_found", answer=IDK_MESSAGE, citations=[])