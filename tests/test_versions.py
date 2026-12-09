from pathlib import Path

from app.config import get_settings
from app.ingest.frontmatter import parse_document
from app.ingest.versions import resolve_latest, version_key

SAMPLE_DIR = get_settings().sample_docs_dir


def _load_all_metas() -> list:
    metas = []
    for path in sorted(SAMPLE_DIR.glob("*.md")):
        meta, _ = parse_document(path)
        metas.append(meta)
    return metas


def test_version_key_ordering() -> None:
    assert version_key("2.0") > version_key("1.0")
    assert version_key("3.1") > version_key("3.0")


def test_sample_dataset_keeps_latest_leave_policy() -> None:
    kept, skipped = resolve_latest(_load_all_metas())
    assert len(kept) == 11
    assert len(skipped) == 1
    assert skipped[0].meta.source_path.name == "hr_leave_policy_v1.md"
    assert "hr-leave-policy" in skipped[0].reason

    leave_docs = [d for d in kept if d.doc_id == "hr-leave-policy"]
    assert len(leave_docs) == 1
    assert leave_docs[0].version == "2.0"
    assert leave_docs[0].source_path.name == "hr_leave_policy_v2.md"


def test_resolve_latest_picks_higher_version_on_synthetic() -> None:
    from datetime import date

    from app.models import DocumentMeta

    older = DocumentMeta(
        title="A",
        doc_id="same-id",
        team="all",
        date=date(2024, 1, 1),
        version="1.0",
        status="superseded",
        source_path=Path("a_v1.md"),
    )
    newer = DocumentMeta(
        title="A",
        doc_id="same-id",
        team="all",
        date=date(2026, 1, 1),
        version="2.0",
        status="current",
        source_path=Path("a_v2.md"),
    )
    kept, skipped = resolve_latest([older, newer])
    assert kept == [newer]
    assert len(skipped) == 1
    assert skipped[0].meta is older