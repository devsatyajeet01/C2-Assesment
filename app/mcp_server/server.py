"""MCP server: three team-scoped knowledge tools (no team in tool inputs)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from app.core.deps import get_knowledge_service
from app.mcp_server.principal import active_principal
from app.mcp_server.serialize import serialize_search, serialize_section, serialize_source

mcp = FastMCP(
    "Secure Knowledge Assistant",
    json_response=True,
    stateless_http=True,
    streamable_http_path="/",
)


@mcp.tool(
    description="Search team-accessible knowledge chunks by natural-language query.",
)
def search_knowledge(query: str, top_k: int | None = None) -> dict:
    """Return ranked hits with citation strings, or a generic not-found payload."""
    principal = active_principal()
    service = get_knowledge_service()
    result = service.search_knowledge(principal, query, top_k=top_k)
    return serialize_search(result)


@mcp.tool(
    description="Fetch one document section the caller is allowed to see.",
)
def get_document_section(doc_id: str, section: str) -> dict:
    """Return section text and citation, or the same generic not-found message as search."""
    principal = active_principal()
    service = get_knowledge_service()
    result = service.get_document_section(principal, doc_id, section)
    return serialize_section(result)


@mcp.tool(
    description="List document titles and metadata visible to the caller.",
)
def list_sources() -> dict:
    """Return accessible sources for the authenticated team."""
    principal = active_principal()
    service = get_knowledge_service()
    sources = service.list_sources(principal)
    return {"status": "ok", "sources": [serialize_source(item) for item in sources]}