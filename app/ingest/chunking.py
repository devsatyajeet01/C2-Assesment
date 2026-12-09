"""Split document bodies into section-level chunks."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from app.ingest.sanitize import sanitize_for_index
from app.models import ChunkLevel, DocumentChunk, DocumentMeta

HANDBOOK_DOC_ID = "all-employee-handbook"
MAX_CHUNK_WORDS = 800

_SECTION_PATTERN = re.compile(r"(?m)^##\s+(.+)$")
_SUBSECTION_PATTERN = re.compile(r"(?m)^###\s+(\d+\.\d+)\s+(.+)$")


def slugify(title: str) -> str:
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[-\s]+", "-", slug)
    return slug.strip("-") or "section"


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _split_oversized(body: str, heading_line: str) -> list[str]:
    words = body.split()
    if len(words) <= MAX_CHUNK_WORDS:
        return [body.strip()] if body.strip() else []
    parts = re.split(r"\n\n+", body)
    segments: list[str] = []
    current: list[str] = []
    current_words = 0
    for part in parts:
        part_words = len(part.split())
        if current and current_words + part_words > MAX_CHUNK_WORDS:
            segments.append("\n\n".join(current))
            current = [part]
            current_words = part_words
        else:
            current.append(part)
            current_words += part_words
    if current:
        segments.append("\n\n".join(current))
    if not segments and body.strip():
        segments = [body.strip()]
    return [s.strip() for s in segments if s.strip()]


def _embedding_prefix(meta: DocumentMeta, chapter: str | None, section: str) -> str:
    chapter_label = chapter or section
    return f"{meta.title} > {chapter_label} > {section}"


@dataclass(frozen=True, slots=True)
class SectionBlock:
    chapter_title: str | None
    section_number: str | None
    section_title: str
    body: str


def _parse_subsections(chapter_title: str, chapter_body: str) -> list[SectionBlock]:
    lines = chapter_body.splitlines()
    blocks: list[SectionBlock] = []
    current_num: str | None = None
    current_title: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_lines, current_num, current_title
        if current_title is None:
            return
        body = "\n".join(current_lines).strip()
        blocks.append(
            SectionBlock(
                chapter_title=chapter_title,
                section_number=current_num,
                section_title=current_title,
                body=body,
            )
        )
        current_lines = []

    for line in lines:
        match = _SUBSECTION_PATTERN.match(line)
        if match:
            flush()
            current_num = match.group(1)
            current_title = match.group(2).strip()
            current_lines = []
            continue
        current_lines.append(line)

    flush()
    return blocks


def _split_by_h2(body: str) -> list[tuple[str, str]]:
    parts = _SECTION_PATTERN.split(body)
    sections: list[tuple[str, str]] = []
    if parts and parts[0].strip():
        preamble = parts[0].strip()
        if preamble:
            sections.append(("Document overview", preamble))
    for index in range(1, len(parts), 2):
        title = parts[index].strip()
        content = parts[index + 1] if index + 1 < len(parts) else ""
        sections.append((title, content))
    return sections


def _make_chunk(
    meta: DocumentMeta,
    *,
    chunk_level: ChunkLevel,
    chunk_suffix: str,
    section_title: str,
    section_number: str | None,
    chapter: str | None,
    body: str,
) -> list[DocumentChunk]:
    sanitized, injection_flag = sanitize_for_index(body)
    chunks: list[DocumentChunk] = []
    heading = f"### {section_number} {section_title}" if section_number else f"## {section_title}"
    for part_index, part in enumerate(_split_oversized(sanitized, heading)):
        suffix = chunk_suffix
        if part_index > 0:
            suffix = f"{chunk_suffix}-part{part_index + 1}"
        chunk_id = f"{meta.doc_id}#{suffix}"
        prefix = _embedding_prefix(meta, chapter, section_title)
        embed_text = f"{prefix}\n\n{part}"
        chunks.append(
            DocumentChunk(
                chunk_id=chunk_id,
                doc_id=meta.doc_id,
                title=meta.title,
                team=meta.team,
                date=meta.date,
                version=meta.version,
                section_title=section_title,
                section_number=section_number,
                chapter=chapter,
                chunk_level=chunk_level,
                content=embed_text,
                content_hash=content_hash(embed_text),
                injection_sanitized=injection_flag,
                source_path=meta.source_path,
            )
        )
    return chunks


def chunk_document(
    meta: DocumentMeta,
    body: str,
    *,
    chunk_level: ChunkLevel,
) -> list[DocumentChunk]:
    body = body.strip()
    if not body:
        return []

    all_chunks: list[DocumentChunk] = []
    for section_title, section_body in _split_by_h2(body):
        use_subsections = (
            chunk_level == "subsection"
            and meta.doc_id == HANDBOOK_DOC_ID
            and _SUBSECTION_PATTERN.search(section_body)
        )
        if use_subsections:
            blocks = _parse_subsections(section_title, section_body)
            if blocks:
                for block in blocks:
                    suffix = block.section_number or slugify(block.section_title)
                    all_chunks.extend(
                        _make_chunk(
                            meta,
                            chunk_level=chunk_level,
                            chunk_suffix=suffix,
                            section_title=block.section_title,
                            section_number=block.section_number,
                            chapter=block.chapter_title,
                            body=block.body,
                        )
                    )
                continue

        suffix = slugify(section_title)
        all_chunks.extend(
            _make_chunk(
                meta,
                chunk_level=chunk_level,
                chunk_suffix=suffix,
                section_title=section_title,
                section_number=None,
                chapter=None,
                body=section_body,
            )
        )
    return all_chunks