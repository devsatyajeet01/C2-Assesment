"""HTTP middleware for MCP routes."""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.auth.errors import Unauthorized
from app.auth.http import extract_api_key
from app.auth.keys import authenticate
from app.config import get_settings
from app.core.audit import AuditLogger
from app.mcp_server.principal import reset_request_principal, set_request_principal

UNAUTHORIZED_BODY = {"detail": "Unauthorized"}


class McpAuthMiddleware(BaseHTTPMiddleware):
    """Reject unauthenticated MCP HTTP traffic before the MCP transport runs."""

    def __init__(self, app: object, *, audit: AuditLogger | None = None) -> None:
        super().__init__(app)
        self._audit = audit or AuditLogger()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if not path.startswith("/mcp"):
            return await call_next(request)

        start = time.perf_counter()
        raw_key = extract_api_key(
            request.headers.get("authorization"),
            request.headers.get("x-api-key"),
        )
        try:
            principal = authenticate(raw_key, get_settings())
        except Unauthorized:
            self._audit.log(
                tool="mcp",
                outcome="unauthorized",
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            return JSONResponse(UNAUTHORIZED_BODY, status_code=401)

        token = set_request_principal(principal)
        try:
            return await call_next(request)
        finally:
            reset_request_principal(token)