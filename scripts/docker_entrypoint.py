"""Docker CMD: validate env, ensure registry + index, then uvicorn."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.bootstrap import prepare_runtime  # noqa: E402


def main() -> int:
    prepare_runtime()
    host = os.environ.get("HOST", "0.0.0.0")
    port = os.environ.get("PORT", "8000")
    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.api.app:app",
            "--host",
            host,
            "--port",
            port,
        ],
    )
    return 0  # unreachable


if __name__ == "__main__":
    raise SystemExit(main())