"""Request-scoped principal for MCP tools (HTTP middleware or stdio bind)."""

from __future__ import annotations

import contextvars

from app.auth.principal import Principal

_current_principal: contextvars.ContextVar[Principal | None] = contextvars.ContextVar(
    "mcp_principal",
    default=None,
)
_stdio_principal: Principal | None = None


def set_request_principal(principal: Principal) -> contextvars.Token[Principal | None]:
    return _current_principal.set(principal)


def reset_request_principal(token: contextvars.Token[Principal | None]) -> None:
    _current_principal.reset(token)


def bind_stdio_principal(principal: Principal) -> None:
    global _stdio_principal
    _stdio_principal = principal


def active_principal() -> Principal:
    principal = _current_principal.get()
    if principal is not None:
        return principal
    if _stdio_principal is not None:
        return _stdio_principal
    raise RuntimeError("No authenticated principal for MCP tool call")


def clear_stdio_principal() -> None:
    global _stdio_principal
    _stdio_principal = None