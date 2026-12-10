"""FastAPI application (MCP at /mcp; POST /ask in Phase 6)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.middleware import McpAuthMiddleware
from app.api.rate_limit import PerKeyRateLimiter
from app.api.routes import router as api_router
from app.config import get_settings
from app.core.audit import AuditLogger
from app.core.deps import warmup_knowledge_runtime
from app.mcp_server.server import mcp

# Initialize session manager before mounting (streamable HTTP).
_mcp_http = mcp.streamable_http_app()


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    warmup_knowledge_runtime()
    async with mcp.session_manager.run():
        yield


def create_app(*, audit: AuditLogger | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Secure Knowledge Assistant", lifespan=_lifespan)
    app.state.audit_logger = audit or AuditLogger()
    app.state.rate_limiter = PerKeyRateLimiter(max_per_minute=settings.ask_rate_limit_per_minute)
    app.add_middleware(McpAuthMiddleware, audit=app.state.audit_logger)
    app.include_router(api_router)
    app.mount("/mcp", _mcp_http)
    return app


app = create_app()