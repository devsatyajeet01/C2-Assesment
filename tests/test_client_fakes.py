from app.clients.fakes import FakeChatLLM, FakeEmbedder, FakeReranker
from app.clients.protocols import ChatLLM, ChatMessage, Embedder, Reranker


def test_fake_embedder_is_deterministic():
    embedder = FakeEmbedder(dimensions=8)
    assert isinstance(embedder, Embedder)
    first = embedder.embed_query("annual leave")
    second = embedder.embed_query("annual leave")
    assert first == second
    assert len(first) == 8
    batch = embedder.embed_texts(["a", "b"])
    assert len(batch) == 2
    assert batch[0] != batch[1]


def test_fake_reranker_orders_by_overlap():
    reranker = FakeReranker()
    assert isinstance(reranker, Reranker)
    passages = [
        "unrelated content",
        "annual leave policy is 24 days",
        "meal allowance travel",
    ]
    ranked = reranker.rerank("annual leave days", passages)
    assert ranked[0].index == 1
    assert ranked[0].score > ranked[1].score
    assert ranked == sorted(ranked, key=lambda r: (-r.score, r.index))


def test_fake_chat_llm_records_calls_and_matches_substring():
    llm = FakeChatLLM(
        responses_by_substring={"GRADE": '{"answerable": true}'},
        fixed_response='{"answerable": false}',
    )
    assert isinstance(llm, ChatLLM)
    messages = [ChatMessage(role="user", content="GRADE this chunk")]
    out = llm.complete(messages)
    assert out == '{"answerable": true}'
    assert len(llm.calls) == 1
    assert llm.complete([ChatMessage(role="user", content="other")]) == '{"answerable": false}'