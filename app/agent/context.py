"""Runtime context for agent nodes (principal + services, not in graph state)."""

from __future__ import annotations

from dataclasses import dataclass

from app.auth.principal import Principal
from app.clients.protocols import ChatLLM
from app.config import Settings
from app.core.knowledge_service import KnowledgeService


@dataclass(slots=True)
class AgentRuntime:
    principal: Principal
    knowledge: KnowledgeService
    llm: ChatLLM
    settings: Settings