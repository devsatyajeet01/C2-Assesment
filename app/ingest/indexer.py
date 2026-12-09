"""Persist chunks into Chroma with a content-hash manifest."""

from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb

from app.clients.protocols import Embedder
from app.config import Settings, get_settings
from app.core.cache import EmbeddingDiskCache
from app.ingest.pipeline import run_ingest
from app.models import ChunkLevel, DocumentChunk

logger = logging.getLogger(__name__)


def collection_name(chunk_level: ChunkLevel) -> str:
    return f"kb_{chunk_level}"


@dataclass(slots=True)
class IndexStats:
    chunks_indexed: int
    embeddings_computed: int
    embeddings_from_cache: int
    chunks_removed: int


def _metadata(chunk: DocumentChunk) -> dict[str, Any]:
    return {
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.doc_id,
        "title": chunk.title,
        "team": chunk.team,
        "date": chunk.date.isoformat(),
        "version": chunk.version,
        "section_title": chunk.section_title,
        "section_number": chunk.section_number or "",
        "chapter": chunk.chapter or "",
        "chunk_level": chunk.chunk_level,
        "content_hash": chunk.content_hash,
    }


def _manifest_path(settings: Settings, chunk_level: ChunkLevel) -> Path:
    return settings.data_dir / f"index_manifest_{chunk_level}.json"


def _load_manifest(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_manifest(path: Path, manifest: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, sort_keys=True, indent=2), encoding="utf-8")


def clear_persisted_index(settings: Settings | None = None) -> None:
    """Remove Chroma data and index manifests (e.g. cross-OS mount recovery)."""
    settings = settings or get_settings()
    chroma = settings.chroma_path
    if chroma.exists():
        shutil.rmtree(chroma)
    for level in ("subsection", "chapter"):
        manifest = _manifest_path(settings, level)
        if manifest.is_file():
            manifest.unlink()


def build_index(
    embedder: Embedder,
    *,
    settings: Settings | None = None,
    chunk_level: ChunkLevel | None = None,
    disk_cache: EmbeddingDiskCache | None = None,
) -> tuple[IndexStats, list[DocumentChunk]]:
    settings = settings or get_settings()
    level: ChunkLevel = chunk_level or (
        "subsection" if settings.chunk_level == "subsection" else "chapter"
    )
    chunks, report = run_ingest(settings)
    if not chunks:
        raise RuntimeError("No chunks produced from ingest")

    manifest_path = _manifest_path(settings, level)
    old_manifest = _load_manifest(manifest_path)
    new_manifest = {c.chunk_id: c.content_hash for c in chunks}

    cache = disk_cache or EmbeddingDiskCache()
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    collection = client.get_or_create_collection(
        name=collection_name(level),
        metadata={"hnsw:space": "cosine"},
    )

    removed_ids = sorted(set(old_manifest) - set(new_manifest))
    if removed_ids:
        collection.delete(ids=removed_ids)

    to_embed: list[DocumentChunk] = []
    for chunk in chunks:
        prev_hash = old_manifest.get(chunk.chunk_id)
        if prev_hash != chunk.content_hash:
            to_embed.append(chunk)

    embeddings: list[list[float]] = []
    embed_count = 0
    cache_hits = 0
    for chunk in to_embed:
        cached = cache.get(chunk.content_hash)
        if cached is not None:
            embeddings.append(cached)
            cache_hits += 1
        else:
            vec = embedder.embed_texts([chunk.content])[0]
            embeddings.append(vec)
            cache.set(chunk.content_hash, vec)
            embed_count += 1

    if to_embed:
        collection.upsert(
            ids=[c.chunk_id for c in to_embed],
            documents=[c.content for c in to_embed],
            metadatas=[_metadata(c) for c in to_embed],
            embeddings=embeddings,
        )

    _save_manifest(manifest_path, new_manifest)
    cache.save()

    stats = IndexStats(
        chunks_indexed=len(chunks),
        embeddings_computed=embed_count,
        embeddings_from_cache=cache_hits,
        chunks_removed=len(removed_ids),
    )
    logger.info(
        "Indexed %s chunks (%s new embeddings, %s cache hits)",
        stats.chunks_indexed,
        stats.embeddings_computed,
        stats.embeddings_from_cache,
    )
    if report.skipped_documents:
        logger.info("Skipped documents: %s", report.skipped_documents)
    return stats, chunks