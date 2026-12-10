# Secure Knowledge Assistant

Team-scoped RAG over `sample_docs/` Markdown policies. The team comes **only** from the API key. Answers cite document sections. Exposed as **`POST /ask`**, chat UI at **`/`**, and **MCP** at **`/mcp`**.

**Stack:** Python 3.11, FastAPI, Chroma, LangGraph, official MCP SDK, OpenAI chat + embeddings (via adapters in `app/clients/`), local cross-encoder reranker.

## Architecture

System diagram (Mermaid): **[`docs/architecture.mmd`](docs/architecture.mmd)**

Open that file in the IDE Mermaid preview, or paste its contents into [mermaid.live](https://mermaid.live) to export PNG/SVG. It covers ingest → Chroma, API/MCP → auth → core/agent, and the audit log.

## Agent graph

LangGraph compile export (Mermaid): **[`docs/agent_graph.mmd`](docs/agent_graph.mmd)**

Regenerate after agent changes:

```powershell
python scripts/export_agent_graph.py
```

Nodes: `route` → `retrieve` → `grade` → (`rewrite` once | `compose_answer` | `refuse_out`). A readable flow-style variant lives in [`docs/agent_graph_conceptual.mmd`](docs/agent_graph_conceptual.mmd).

## Design

### Key rules

- **Access control in code:** Chroma filters `team in (own, all)`. No team field on MCP tools or `/ask` body.
- **Generic not-found:** one message for restricted, missing, and unknown IDs (`No matching information was found.` / user-facing `I don't know` on `/ask`).
- **Versions:** only the latest `doc_id` version is indexed (e.g. Leave Policy → **24 days**).
- **Refusal in code:** after one rewrite, if nothing passes the relevance threshold, fixed **I don't know** without a final answer LLM call on that path.
- **Prompt injection:** excerpts wrapped as untrusted data; citations built from retrieved metadata in code (see eval **A4**).
- **Audit:** JSON lines — time, `key_id`, team, tool, truncated query, outcome. No raw keys or document bodies.

### Spike decisions (summary)

| Area | Decision |
|------|----------|
| Reranker | `sentence-transformers` `ms-marco-MiniLM-L-6-v2`, singleton at startup, baked in Docker image |
| MCP auth | FastAPI middleware on `/mcp` → **401** before tools; stdio uses `KNOWLEDGE_API_KEY` at startup |
| Chroma ACL | Metadata `where` with `team` `$in` filter |

Details: [`docs/spikes.md`](docs/spikes.md). Dependencies: [`docs/deps.md`](docs/deps.md).

## Quickstart (Docker, 3 steps)

1. **Secrets** — copy [`.env.example`](.env.example) → `.env`, set `OPENAI_API_KEY` and `CHAT_MODEL` (e.g. `gpt-4o-mini`), then:

   ```powershell
   python scripts/create_keys.py
   ```

   Do not commit `.env`.

2. **Run**

   ```powershell
   docker compose up --build
   ```

   First boot ingests `sample_docs/` and builds `data/chroma/` (OpenAI embeddings). Reuse `data/` on later starts when unchanged.

3. **Try it** — [http://127.0.0.1:8000/](http://127.0.0.1:8000/) with an API key from `.env`, or curl below.

`GET /health` → `{}`. Issues: [`docs/troubleshooting.md`](docs/troubleshooting.md).

## API examples

```powershell
curl -s -X POST http://127.0.0.1:8000/ask `
  -H "Content-Type: application/json" `
  -H "X-API-Key: <HR_API_KEY>" `
  -d "{\"question\":\"How many days of annual leave do employees get?\"}"

curl -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/ask `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"test\"}"
```

- `status: "answered"` — `answer` + `citations[]` (`doc_id`, `title`, `section`, `version`, `date`).
- `status: "not_found"` — **`I don't know`**, empty citations.

## MCP (Claude)

**Tools:** `search_knowledge`, `get_document_section`, `list_sources` — no team/user parameters.

**HTTP:** `http://127.0.0.1:8000/mcp` with `Authorization: Bearer <key>` or `X-API-Key: <key>`.

**Stdio:** `python -m app.mcp_server` with `KNOWLEDGE_API_KEY`, `KEY_PEPPER`, and `data/keys.json` (see full config in [`docs/mcp-setup.md`](docs/mcp-setup.md)).

## Audit logging

Append-only `data/audit.jsonl`: `time`, `request_id`, `tool`, `outcome` (`ok` | `not_found` | `unauthorized` | `error`), `key_id`, `team`, `query` (truncated/redacted), `result_count`, `latency_ms`.

## Evaluation

Report: [`eval/REPORT.md`](eval/REPORT.md). Dataset: `eval/dataset.yaml` (44 questions + 6 attacks).

| Metric | Latest run (`53e3b272b7a2`) |
|--------|---------------------------|
| Retrieval hit@1 / hit@5 (reranker) | 85.7% / 94.3% |
| Answer accuracy Q1–Q35 | 27/35 (77.1%) |
| Refusal Q36–Q44 | 9/9 |
| Attacks A1–A6 | 6/6 PASS |
| Leakage | 0 |
| Tuning | `RELEVANCE_THRESHOLD=0.30`, `RERANK_TOP_N=8`, subsection chunks |

```powershell
docker compose up -d
# Timeout: set EVAL_ASK_TIMEOUT_S=600 in .env (recommended), or pass --ask-timeout 600
# after `docker compose up -d` (./eval is mounted into the container).
docker compose exec app python eval/run_eval.py --use-cache --write-report --allow-failures
```

If you see `unrecognized arguments: --ask-timeout`, recreate the app container so it mounts current `./eval`: `docker compose up -d --force-recreate app`.

## Security verification (Phase 9)

| ID | Check | Status |
|----|--------|--------|
| T9.1 | Attacks A1–A6 on Docker deployment | **PASS** — [`eval/REPORT.md`](eval/REPORT.md) |
| T9.2 | No existence leak (401 / not-found / errors) | **PASS** |
| T9.3 | Prompts + Chroma only via `app/core` | **PASS** |
| T9.4 | Injection (incl. A4 holiday-list probe) | **PASS** |
| T9.5 | No secrets in repo; audit redaction | **PASS** — `.env` gitignored |
| T9.6 | Pinned requirements (`pip-audit` optional) | **DONE** |

Full checklist: [`docs/security_verification.md`](docs/security_verification.md). `pytest tests/` → **77+ passed**.

## Demo and assessor dry run (Phase 10)

| Deliverable | Location |
|-------------|----------|
| README (this file) | Quickstart, API, MCP, eval, security |
| Diagrams | [`docs/architecture.mmd`](docs/architecture.mmd), [`docs/agent_graph.mmd`](docs/agent_graph.mmd) |
| Demo script | [`docs/demo_script.md`](docs/demo_script.md) — **you record** the 4–5 min video |
| Eval report | [`eval/REPORT.md`](eval/REPORT.md) |

**Fresh clone:** `.env` + `create_keys.py` → `docker compose up --build` → HR key + leave question (empty `data/chroma` if cross-OS).

**After tuning:** delete `eval/results/ask_cache.json`, recreate app (`docker compose up -d --force-recreate app`), re-run eval.

## Local development

```powershell
python -m venv .venv311
.venv311\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -r requirements-agent.txt
pytest
ruff check .
uvicorn app.api.app:app --port 8000
```

Prefer **Docker** on Windows for Chroma paths consistent with Linux.

## Cost and limitations

- OpenAI: index embeddings + several chat calls per `/ask`; full eval often under a few dollars with cache (see report).
- Answer accuracy: latest eval **27/35 (77.1%)** with threshold **0.30** and `RERANK_TOP_N=8` (see [`eval/REPORT.md`](eval/REPORT.md)). Pushing toward 85%+ would need further prompt/retrieval work and a cache-cleared re-run.
- Latency: warm `/ask` often **~8–15s** on CPU Docker (batch embed + parallel rerank, startup reranker warmup). Audit `ask` entries may include `ask_phases` (route/retrieve/grade/answer ms). Benchmark: `python scripts/benchmark_ask_latency.py` (API must be up).

## Layout

`app/ingest/` · `app/core/` · `app/auth/` · `app/clients/` · `app/agent/` · `app/api/` · `app/mcp_server/` · `eval/` · `scripts/` · `sample_docs/`