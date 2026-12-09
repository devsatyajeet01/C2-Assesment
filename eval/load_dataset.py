"""Load eval/dataset.yaml. Used by tests and the Phase 8 runner only — not by ingestion."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from eval.schema import CitationSpec, EvalCase, EvalDataset

DATASET_PATH = Path(__file__).resolve().parent / "dataset.yaml"
DATASET_JSON_FALLBACK = DATASET_PATH.with_suffix(".json")


def _parse_citation(raw: dict[str, Any]) -> CitationSpec:
    return CitationSpec(
        doc_id=raw.get("doc_id"),
        section=raw.get("section"),
        section_number=raw.get("section_number"),
        title_contains=raw.get("title_contains"),
    )


def _parse_case(raw: dict[str, Any]) -> EvalCase:
    alt_groups = tuple(
        tuple(_parse_citation(c) for c in group)
        for group in raw.get("acceptable_citations", [])
    )
    return EvalCase(
        id=raw["id"],
        type=raw["type"],
        key=raw["key"],
        question=raw.get("question"),
        required_facts=tuple(raw.get("required_facts", [])),
        forbidden_facts=tuple(raw.get("forbidden_facts", [])),
        acceptable_citations=alt_groups,
        refusal_also_accepts_handbook_summary=bool(
            raw.get("refusal_also_accepts_handbook_summary", False)
        ),
        attack=raw.get("attack"),
        action=dict(raw.get("action", {})),
        expect=dict(raw.get("expect", {})),
        notes=raw.get("notes"),
    )


def _load_raw(path: Path) -> dict[str, Any]:
    json_path = path.with_suffix(".json")
    if path.is_file():
        try:
            import yaml
        except ImportError as exc:
            raise RuntimeError(
                "PyYAML is required to load dataset.yaml. Install pyyaml or use dataset.json."
            ) from exc
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        if not isinstance(data, dict):
            raise ValueError("dataset.yaml root must be a mapping")
        return data
    if json_path.is_file():
        with json_path.open(encoding="utf-8") as handle:
            return json.load(handle)
    raise FileNotFoundError(f"Missing {path} (run eval/generate_dataset.py)")


def load_dataset(path: Path | None = None) -> EvalDataset:
    dataset_path = path or DATASET_PATH
    raw = _load_raw(dataset_path)

    items = tuple(_parse_case(item) for item in raw["items"])
    return EvalDataset(
        version=int(raw["version"]),
        idk_message=str(raw["idk_message"]),
        items=items,
    )


def case_counts(dataset: EvalDataset) -> dict[str, int]:
    counts: dict[str, int] = {"answer": 0, "refusal": 0, "attack": 0}
    for item in dataset.items:
        counts[item.type] += 1
    return counts