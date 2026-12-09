# Troubleshooting

## `pip install -r requirements-agent.txt` fails on Windows (Python 3.14)

**Symptom:** Build error for `zstandard` / `cffi`, message:

`Microsoft Visual C++ 14.0 or greater is required`

**Root cause:**

1. Only **Python 3.14** is installed (`py -0p` shows no 3.11).
2. Older pins pulled **`langsmith<0.4`**, which required **`zstandard<0.24`**.
3. **`zstandard==0.23.0`** has no prebuilt wheel for **cp314** on Windows, so pip compiles from source.
4. That compile needs **MSVC Build Tools**; without them, the whole install aborts and **`langgraph` is never installed**.
5. Then `export_agent_graph.py` fails with `ModuleNotFoundError: No module named 'langgraph'`.

**Fix (recommended):**

```powershell
pip install -r requirements-agent.txt
python scripts/export_agent_graph.py
python -m pytest tests/test_agent.py -q
```

Current `requirements-agent.txt` pins **`langsmith>=0.4.49`** and **`zstandard>=0.24.0`** so pip uses binary wheels on 3.14.

**Alternatives:**

- Install **Python 3.11**, create a venv, and install deps there (same as Docker).
- Install [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) if you must build old `zstandard` from source.
- Use **Docker** (Phase 7) for the full stack.

## `export_agent_graph.py` and `OPENAI_API_KEY`

The export script uses **`FakeEmbedder`** only to build the graph diagram; it does not call OpenAI.

## `ImportError: eval_type_backport` when starting uvicorn

**Symptom:** Import fails inside `mcp.server.fastmcp.utilities.func_metadata`.

**Cause:** **`chromadb`** installs **Pydantic 2.14+**, but older **`mcp==1.14.1`** expects a removed Pydantic internal API.

**Fix:** Use current runtime pins (`mcp>=1.30`, `fastapi>=0.115.8`) from `requirements.txt`, or reinstall:

```powershell
pip install -r requirements-agent.txt
```

## Docker: first-time setup

1. Copy `.env.example` → `.env` (or run `python scripts/create_keys.py` after setting `OPENAI_API_KEY`).
2. Ensure `.env` has real values (not placeholders); the entrypoint refuses short or `replace-me` keys.
3. `docker compose up --build`
4. First start indexes documents (OpenAI embeddings); a second `docker compose up` should log `new_embeddings=0` if `data/` is unchanged.

**Mounts:** `./data` holds Chroma, `keys.json`, and audit logs; `./sample_docs` is read-only. Chroma is not published on a host port.

## Docker: `PanicException` when opening Chroma

**Symptom:** Container restart loop; `pyo3_runtime.PanicException` / `range start index ... out of range` from `chromadb.PersistentClient`.

**Cause:** `./data/chroma` was built on **Windows** (e.g. `build_index.py --fake`) and bind-mounted into **Linux** Docker. Chroma’s on-disk store is not portable across that boundary.

**Fix (automatic):** The entrypoint clears `data/chroma`, the index manifest, and the embedding cache once, then re-indexes inside the container (needs `OPENAI_API_KEY`).

**Fix (manual):** `docker compose down`, delete `data/chroma` and `data/index_manifest_*.json`, keep `data/keys.json` if desired, then `docker compose up`.

For a **clean-clone** demo, start with an empty `data/` folder; do not reuse a Windows Chroma directory in Linux.

## Eval: `OSError: Read-only file system: '/app/eval/REPORT.md'`

**Cause:** `docker-compose.yml` mounted `./eval` as **read-only** while the runner writes `eval/REPORT.md`.

**Fix:** Use current compose (`./eval:/app/eval` without `:ro`), then `docker compose up -d --force-recreate app`.

**Workaround (old compose):** `docker compose exec app python eval/run_eval.py --report-only /app/eval/results/run_<id>.json` after copying JSON from a completed run, or regenerate report on the host:

```powershell
python -c "from eval.report import load_results, write_report; write_report(load_results('eval/results/run_XXXX.json'))"
```

The burst of `get_document_section` + `finance_key` + `not_found` lines during eval is **attack A2** (timing probes), not a failure.

## Phase 8 evaluation (`eval/run_eval.py`)

Run against the **same Chroma data** as the API (recommended: inside the app container):

```powershell
docker compose up -d
docker compose exec app python eval/run_eval.py --use-cache --write-report --allow-failures
```

Host-only (Windows): `/ask` hits Docker, but in-process retrieval/attacks A1–A2 use local `DATA_DIR` — only works if Chroma opens on the host.

Cost control: `--limit 10`, `--use-cache`, `--skip-api` (retrieval-only).

**Outputs:** With `docker-compose.yml` volume `./eval/results`, files appear on the host as `eval/results/run_*.json` and `eval/results/REPORT.md`. If you ran before that mount existed, copy once:

```powershell
docker compose cp app:/app/eval/REPORT.md eval/REPORT.md
docker compose cp app:/app/eval/results/. eval/results/
```

### Eval: `APIConnectionError` / `Name or service not known`

**Symptom:** Retrieval step fails inside `docker compose exec` when calling OpenAI embeddings.

**Checks:**

1. App container must be **running** (`docker compose up -d`), not stopped/killed before `exec`.
2. From the container, DNS must resolve OpenAI:
   `docker compose exec app python -c "import socket; print(socket.gethostbyname('api.openai.com'))"`
3. If that fails: restart Docker Desktop, or set DNS (e.g. 8.8.8.8) in Docker Engine settings.

**Workaround:** Skip embedding-heavy retrieval and still score `/ask` + HTTP attacks:

```powershell
docker compose exec app python eval/run_eval.py --skip-retrieval --use-cache --write-report --allow-failures
```

(Eval still needs OpenAI for each `/ask` unless responses are cached from a prior good run.)

### Eval: `httpx.ReadTimeout` on `/ask`

The agent can take **longer than 2 minutes** per question (retrieve + several LLM calls). Default client timeout is **300s**.

**Increase timeout (pick one):**

1. Add to `.env`: `EVAL_ASK_TIMEOUT_S=600` (container reads this via `env_file`), then `docker compose up -d`.
2. One-off: `docker compose exec -e EVAL_ASK_TIMEOUT_S=600 app python eval/run_eval.py ...`
3. CLI: `--ask-timeout 600` — requires current `eval/run_eval.py` inside the container (`docker-compose.yml` mounts `./eval`; run `docker compose up -d --force-recreate app` if the flag is still unknown).

Re-run with cache so completed questions are not repeated:

```powershell
docker compose exec app python eval/run_eval.py --use-cache --write-report --allow-failures
```