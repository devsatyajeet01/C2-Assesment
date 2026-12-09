"""Write docs/agent_graph.mmd from the compiled LangGraph."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from unittest.mock import MagicMock

from app.agent.context import AgentRuntime
from app.agent.graph import build_agent_graph, write_graph_diagram
from app.auth.principal import Principal
from app.clients.fakes import FakeChatLLM
from app.config import get_settings
from app.core.knowledge_service import KnowledgeService


def main() -> int:
    settings = get_settings()
    knowledge = MagicMock(spec=KnowledgeService)
    runtime = AgentRuntime(
        principal=Principal("export", "general"),
        knowledge=knowledge,
        llm=FakeChatLLM(),
        settings=settings,
    )
    compiled = build_agent_graph(runtime)
    out = ROOT / "docs" / "agent_graph.mmd"
    write_graph_diagram(compiled, out)
    print(f"wrote={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())