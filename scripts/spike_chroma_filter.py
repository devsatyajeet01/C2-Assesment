"""Spike: Chroma metadata filter team $in [principal, all]."""

from __future__ import annotations

import time


def main() -> int:
    try:
        import chromadb
    except ImportError:
        print("SKIP: chromadb not installed")
        return 2

    client = chromadb.EphemeralClient()
    col = client.get_or_create_collection("spike", metadata={"hnsw:space": "cosine"})
    ids = ["hr-1", "hr-2", "fin-1", "all-1"]
    documents = ["salary band", "leave days", "expense meal", "office hours"]
    metadatas = [
        {"team": "hr", "doc_id": "hr-salary-bands"},
        {"team": "hr", "doc_id": "hr-leave-policy"},
        {"team": "finance", "doc_id": "finance-expense-policy"},
        {"team": "all", "doc_id": "all-office-holiday-list"},
    ]
    embeddings = [[1.0, 0.0], [0.9, 0.1], [0.0, 1.0], [0.1, 0.9]]
    col.add(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)

    where_finance = {"team": {"$in": ["finance", "all"]}}
    started = time.perf_counter()
    result = col.query(
        query_embeddings=[[0.05, 0.95]],
        n_results=10,
        where=where_finance,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    got_ids = result["ids"][0]
    result_metas = result["metadatas"][0]
    teams = {m["team"] for m in result_metas}

    assert teams <= {"finance", "all"}, f"unexpected teams: {teams}"
    assert "hr-1" not in got_ids and "hr-2" not in got_ids, f"HR leaked: {got_ids}"
    assert "fin-1" in got_ids and "all-1" in got_ids, f"missing expected: {got_ids}"

    print("PASS chroma_filter")
    print(f"  finance query ids={got_ids} teams={sorted(teams)}")
    print(f"  query_ms={elapsed_ms:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())