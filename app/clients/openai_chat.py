"""OpenAI chat completions for the agent (structured JSON, usage tracking)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from app.clients.protocols import ChatMessage
from app.config import Settings, get_settings

DEFAULT_TIMEOUT_S = 60.0
DEFAULT_MAX_OUTPUT_TOKENS = 1024


@dataclass(slots=True)
class ChatUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(slots=True)
class OpenAIChatLLM:
    settings: Settings | None = None
    timeout_s: float = DEFAULT_TIMEOUT_S
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    usage: ChatUsage = field(default_factory=ChatUsage)
    _client: OpenAI | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.settings is None:
            self.settings = get_settings()

    def _get_client(self) -> OpenAI:
        if self._client is None:
            api_key = self.settings.openai_api_key if self.settings else None
            if not api_key:
                raise ValueError("OPENAI_API_KEY is required for OpenAIChatLLM")
            self._client = OpenAI(api_key=api_key, timeout=self.timeout_s)
        return self._client

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        client = self._get_client()
        assert self.settings is not None
        payload_messages = [{"role": m.role, "content": m.content} for m in messages]
        kwargs: dict[str, Any] = {
            "model": self.settings.chat_model,
            "messages": payload_messages,
            "temperature": temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_output_tokens,
        }
        if json_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": json_schema.get("name", "structured_output"),
                    "strict": True,
                    "schema": json_schema["schema"],
                },
            }
        response = client.chat.completions.create(**kwargs)
        if response.usage:
            self.usage.input_tokens += response.usage.prompt_tokens or 0
            self.usage.output_tokens += response.usage.completion_tokens or 0
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty model response")
        if json_schema is not None:
            json.loads(content)
        return content