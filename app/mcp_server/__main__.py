"""Stdio MCP entry for Claude Desktop (authenticate once via KNOWLEDGE_API_KEY)."""

from __future__ import annotations

import os
import sys

from app.auth.errors import Unauthorized
from app.auth.keys import authenticate
from app.config import get_settings
from app.mcp_server.principal import bind_stdio_principal
from app.mcp_server.server import mcp


def main() -> int:
    raw_key = os.environ.get("KNOWLEDGE_API_KEY")
    try:
        principal = authenticate(raw_key, get_settings())
    except Unauthorized:
        print("KNOWLEDGE_API_KEY is missing, invalid, or revoked", file=sys.stderr)
        return 1
    bind_stdio_principal(principal)
    mcp.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())