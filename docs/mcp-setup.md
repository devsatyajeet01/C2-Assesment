# MCP setup (Phase 4)

The server exposes three tools: `search_knowledge`, `get_document_section`, and `list_sources`.
Team access is always taken from the API key, never from tool arguments.

## HTTP (Claude Code / remote clients)

1. Start the API (Phase 6 uses the same app; for MCP-only smoke test):

   ```powershell
   uvicorn app.api.app:app --host 127.0.0.1 --port 8000
   ```

2. MCP endpoint: `http://127.0.0.1:8000/mcp` (Streamable HTTP).

3. Send either header on every request:

   - `Authorization: Bearer <HR_API_KEY|FINANCE_API_KEY|GENERAL_API_KEY>`
   - `X-API-Key: <key>`

4. Generate keys: `python scripts/create_keys.py` (writes `.env` + `data/keys.json`).

## Stdio (Claude Desktop)

1. Set `KNOWLEDGE_API_KEY` to one of the keys from `.env` (for example `HR_API_KEY` value).
2. Set `KEY_PEPPER` and ensure `data/keys.json` exists (same as HTTP).
3. Example `claude_desktop_config.json` fragment:

   ```json
   {
     "mcpServers": {
       "secure-knowledge": {
         "command": "python",
         "args": ["-m", "app.mcp_server"],
         "cwd": "C:\\path\\to\\C2 Level _ Assessment",
         "env": {
           "KNOWLEDGE_API_KEY": "<paste HR_API_KEY from .env>",
           "KEY_PEPPER": "<paste KEY_PEPPER from .env>",
           "DATA_DIR": "C:\\path\\to\\C2 Level _ Assessment\\data",
           "CHROMA_PATH": "C:\\path\\to\\C2 Level _ Assessment\\data\\chroma"
         }
       }
     }
   }
   ```

Invalid or revoked keys cause the stdio process to exit with code `1` at startup.