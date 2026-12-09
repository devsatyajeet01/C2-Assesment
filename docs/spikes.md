# Phase 0 technical spikes (T0.5)

Recorded **2026-11-30** on Windows (Python 3.14). Re-run scripts after dependency install in T0.6.

## (a) Local reranker in Docker

**Goal:** CPU cross-encoder loads once; scoring ~25 query–passage pairs in under 1 second after warm-up.

| Item | Result |
| --- | --- |
| Script | `python scripts/spike_reranker_timing.py` |
| Backends tried | `sentence-transformers` (`CrossEncoder`); `fastembed` not installed (optional compare later) |
| Model | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| First load (cold, downloads weights) | ~10.7 s (one-time per machine / bake into image) |
| 25 pairs after load | ~0.50 s (~20 ms/pair) |
| **Decision** | **Use `sentence-transformers` `CrossEncoder`** implementing `app.clients.Reranker`. Load a **singleton at process startup** (API + MCP share one process). **Pre-download model in Docker build** so cold start is not at user request time. |

**Docker implication:** multi-stage build runs a small `RUN python -c "..."` to cache Hugging Face weights; runtime image stays CPU-only (no CUDA).

**Fallback:** If image size is too large, compare `fastembed` + ONNX in T0.6; spike script supports both.

---

## (b) MCP HTTP 401 before tools run

**Goal:** Missing / invalid API key returns **401** before any MCP tool handler executes (attacks A5, A6).

| Item | Result |
| --- | --- |
| Spike run | **Design-time** in Phase 0; **runtime proof** in Phase 4 |
| **Decision** | Mount MCP on the **same FastAPI app** at `/mcp`. Add **Starlette/FastAPI middleware** (or dependency) that: reads `Authorization: Bearer` or `X-API-Key`, calls `app.auth.authenticate`, returns **401** JSON if unauthorized. Only then pass through to the MCP HTTP transport. Tool handlers **never** read team from the request body. |
| Stdio MCP | Separate entry `python -m app.mcp_server` reads `KNOWLEDGE_API_KEY` once at startup; invalid key → exit code 1 (desktop use). |
| Verification (Phase 4) | `httpx` tests: `POST /mcp` or tool invoke with no key / bad key / revoked → 401, audit log `outcome=unauthorized`, zero tool side effects. |

**Note:** Official `mcp` Python SDK is not installed in Phase 0; installing it is part of T0.6. No contradiction with assignment: server-side auth is our code, not MCP prompts.

---

## (c) Chroma team filter `{"$in": [...]}`

**Goal:** Vector query returns only `team ∈ {principal_team, "all"}` (HR rows hidden from finance).

| Item | Result |
| --- | --- |
| Script | `python scripts/spike_chroma_filter.py` |
| Client | `chromadb.EphemeralClient()` (spike); production uses `PersistentClient` under `data/chroma` |
| Filter | `where={"team": {"$in": ["finance", "all"]}}` |
| Result | Returned ids `fin-1`, `all-1` only; **no** `hr-*`; query ~6 ms |
| **Decision** | Store `team` on every chunk metadata. **All** Chroma queries go through core service with filter `{"team": {"$in": [principal.team, "all"]}}`. No query without filter. |

---

## Summary table

| Spike | Status | Decision |
| --- | --- | --- |
| Reranker | **PASS** (warm batch) | `sentence-transformers` + MiniLM cross-encoder, singleton + Docker bake |
| MCP 401 | **Planned** (Phase 4 test) | FastAPI auth middleware before MCP transport |
| Chroma `$in` | **PASS** | Metadata `team` + mandatory `$in` filter in core |

Link this doc from the README **Design** section in Phase 10 (T10.1).