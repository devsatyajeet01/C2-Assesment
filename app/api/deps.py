"""FastAPI dependencies for /ask."""

from __future__ import annotations

import time

from fastapi import HTTPException, Request

from app.auth.errors import Unauthorized
from app.auth.http import extract_api_key
from app.auth.keys import authenticate
from app.auth.principal import Principal
from app.clients.openai_chat import OpenAIChatLLM
from app.clients.protocols import ChatLLM
from app.config import get_settings
from app.core.audit import AuditLogger
from app.core.deps import get_knowledge_service

_chat_llm: ChatLLM | None = None


def set_chat_llm(llm: ChatLLM | None) -> None:
    global _chat_llm
    _chat_llm = llm


def get_chat_llm() -> ChatLLM:
    if _chat_llm is not None:
        return _chat_llm
    return OpenAIChatLLM(settings=get_settings())


def get_audit_logger(request: Request) -> AuditLogger:
    audit = getattr(request.app.state, "audit_logger", None)
    if audit is None:
        audit = AuditLogger()
    return audit


def require_principal(request: Request) -> Principal:
    start = time.perf_counter()
    audit = get_audit_logger(request)
    raw_key = extract_api_key(
        request.headers.get("authorization"),
        request.headers.get("x-api-key"),
    )
    try:
        principal = authenticate(raw_key, get_settings())
    except Unauthorized:
        audit.log(
            tool="ask",
            outcome="unauthorized",
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        raise HTTPException(status_code=401, detail="Unauthorized") from None

    limiter = getattr(request.app.state, "rate_limiter", None)
    if limiter is not None and not limiter.allow(principal.key_id):
        audit.log(
            tool="ask",
            outcome="error",
            key_id=principal.key_id,
            team=principal.team,
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        raise HTTPException(status_code=429, detail="Too many requests") from None

    request.state.ask_start = start
    request.state.principal = principal
    return principal


def get_knowledge_service_for_request(_request: Request):
    return get_knowledge_service()