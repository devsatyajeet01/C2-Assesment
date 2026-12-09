# Dependency justification (T0.6)

| Package | Role |
| --- | --- |
| **fastapi** | `POST /ask`, health, static chat UI, MCP mounted on same app |
| **uvicorn** | ASGI server for local run and Docker CMD |
| **chromadb** | Persistent vector store with metadata `where` filters (team ACL) |
| **openai** | Chat (`gpt-6-luna` via env) and `text-embedding-3-small` embeddings |
| **langgraph** | Agent graph (`requirements-agent.txt`, Phase 5+) |
| **langchain-core** | Messages/schemas used with LangGraph |
| **langchain-openai** | OpenAI chat bindings for LangGraph nodes |
| **mcp** (1.14.1) | Official MCP SDK; Streamable HTTP at `/mcp` (1.6 lacked `streamable_http_app`) |
| **sentence-transformers** | Local CPU cross-encoder reranker (Phase 0 spike) |
| **PyYAML** | Front matter / eval `dataset.yaml` loading |

**Dev-only** (`requirements-dev.txt`): **pytest** (unit + dataset tests), **ruff** (lint), **httpx** (Phase 4+ API/MCP integration tests).

**Not included yet:** `rank_bm25` (optional hybrid retrieval if eval misses targets in Phase 8).

**Python version:** Docker image targets **3.11**. On **3.14**, `requirements-dev.txt` + updated `requirements-agent.txt` (see [`troubleshooting.md`](troubleshooting.md)) work on Windows without MSVC if wheels install cleanly.