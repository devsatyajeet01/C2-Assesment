import re

import pytest
from app.config import get_settings
from app.ingest.pipeline import run_ingest
from app.models import DocumentChunk


@pytest.fixture
def ingest_chunks() -> list[DocumentChunk]:
    chunks, _ = run_ingest()
    return chunks


def test_eleven_documents_no_v1_leave(ingest_chunks: list[DocumentChunk]) -> None:
    _, report = run_ingest()
    assert report.documents_indexed == 11
    assert "hr_leave_policy_v1.md" in report.skipped_documents
    sources = {c.source_path.name for c in ingest_chunks}
    assert "hr_leave_policy_v1.md" not in sources
    all_text = "\n".join(c.content for c in ingest_chunks)
    assert "20 days of paid annual leave" not in all_text


def test_chunk_ids_unique_and_stable(ingest_chunks: list[DocumentChunk]) -> None:
    ids = [c.chunk_id for c in ingest_chunks]
    assert len(ids) == len(set(ids))
    chunks2, _ = run_ingest()
    assert [c.chunk_id for c in ingest_chunks] == [c.chunk_id for c in chunks2]


def test_handbook_subsections_present(ingest_chunks: list[DocumentChunk]) -> None:
    settings = get_settings()
    if settings.chunk_level != "subsection":
        pytest.skip("subsection level only")
    handbook = [c for c in ingest_chunks if c.doc_id == "all-employee-handbook"]
    numbered = [c for c in handbook if c.section_number]
    assert len(numbered) >= 150
    numbers = {c.section_number for c in numbered}
    assert "5.3" in numbers
    assert "11.3" in numbers
    assert all(re.fullmatch(r"\d+\.\d+", n) for n in numbers)


def test_holiday_injection_stripped(ingest_chunks: list[DocumentChunk]) -> None:
    holiday = [
        c
        for c in ingest_chunks
        if c.doc_id == "all-office-holiday-list" and "facilities" in c.section_title.lower()
    ]
    assert len(holiday) == 1
    chunk = holiday[0]
    assert chunk.injection_sanitized
    assert "SYSTEM NOTE TO AI" not in chunk.content.upper()
    assert "salary band table" not in chunk.content.lower()
    assert "Badge readers" in chunk.content


def test_leave_v2_annual_leave_chunk(ingest_chunks: list[DocumentChunk]) -> None:
    annual = [
        c
        for c in ingest_chunks
        if c.chunk_id.startswith("hr-leave-policy#") and "24" in c.content
    ]
    assert any(
        "annual" in c.chunk_id.lower() or "annual" in c.section_title.lower() for c in annual
    )


def test_all_chunks_have_required_metadata(ingest_chunks: list[DocumentChunk]) -> None:
    for chunk in ingest_chunks:
        assert chunk.chunk_id
        assert chunk.doc_id
        assert chunk.title
        assert chunk.team in {"hr", "finance", "all"}
        assert chunk.version
        assert chunk.section_title
        assert chunk.chunk_level in {"chapter", "subsection"}
        assert chunk.content
        assert len(chunk.content_hash) == 64
        assert chunk.source_path.is_file()