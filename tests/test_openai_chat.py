from __future__ import annotations

import json

from app.clients.fakes import FakeChatLLM
from app.clients.protocols import ChatMessage


def test_fake_chat_llm_returns_json_matching_substring() -> None:
    llm = FakeChatLLM(
        responses_by_substring={
            "needle": json.dumps({"ok": True}),
        },
    )
    out = llm.complete([ChatMessage(role="user", content="needle here")])
    assert json.loads(out) == {"ok": True}