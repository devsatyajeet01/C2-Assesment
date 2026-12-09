from datetime import date
from pathlib import Path

import pytest
from app.config import get_settings
from app.ingest.frontmatter import FrontMatterError, parse_document, parse_document_text
from app.models import DocumentMeta

SAMPLE_DIR = get_settings().sample_docs_dir


@pytest.fixture(params=sorted(SAMPLE_DIR.glob("*.md")), ids=lambda p: p.name)
def sample_file(request: pytest.FixtureRequest) -> Path:
    return request.param


def test_all_sample_docs_parse(sample_file: Path) -> None:
    meta, body = parse_document(sample_file)
    assert isinstance(meta, DocumentMeta)
    assert meta.title
    assert meta.doc_id
    assert meta.team in {"hr", "finance", "all"}
    assert isinstance(meta.date, date)
    assert meta.version
    assert meta.status
    assert body.strip()
    assert meta.source_path == sample_file.resolve()


def test_leave_policy_v2_fields() -> None:
    path = SAMPLE_DIR / "hr_leave_policy_v2.md"
    meta, _ = parse_document(path)
    assert meta.doc_id == "hr-leave-policy"
    assert meta.team == "hr"
    assert meta.version == "2.0"
    assert meta.date == date(2026, 1, 15)
    assert not meta.is_superseded


def test_leave_policy_v1_superseded_flag() -> None:
    path = SAMPLE_DIR / "hr_leave_policy_v1.md"
    meta, _ = parse_document(path)
    assert meta.is_superseded


def test_missing_front_matter_raises() -> None:
    with pytest.raises(FrontMatterError, match="front matter"):
        parse_document_text("# No yaml here\n")


def test_invalid_team_raises() -> None:
    text = """---
title: Bad
doc_id: bad-doc
team: executives
date: 2026-01-01
version: "1.0"
status: current
---

# Body
"""
    with pytest.raises(FrontMatterError, match="team must be"):
        parse_document_text(text)


def test_missing_required_field_raises() -> None:
    text = """---
title: Bad
doc_id: bad-doc
team: all
date: 2026-01-01
version: "1.0"
---

# Body
"""
    with pytest.raises(FrontMatterError, match="status"):
        parse_document_text(text)