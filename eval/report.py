"""Generate eval/REPORT.md from a stored run JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def render_report(payload: dict[str, Any]) -> str:
    settings = payload.get("settings", {})
    lines = [
        "# Evaluation Report",
        "",
        f"- **Run ID:** {payload.get('run_id', 'unknown')}",
        f"- **Chat model:** {settings.get('chat_model', 'n/a')}",
        f"- **Embed model:** {settings.get('embed_model', 'n/a')}",
        f"- **Chunk level:** {settings.get('chunk_level', 'n/a')}",
        f"- **Relevance threshold:** {settings.get('relevance_threshold', 'n/a')}",
        f"- **Base URL:** {payload.get('base_url', 'n/a')}",
        "",
        "## Retrieval (answer cases Q1–Q35)",
        "",
    ]

    for mode in ("with_reranker", "vector_only"):
        block = payload.get("retrieval", {}).get(mode, {})
        lines.append(f"### {mode.replace('_', ' ').title()}")
        if not block:
            lines.append("_Not run._")
        else:
            lines.append(
                f"- hit@1: **{block.get('hit@1', 0):.1%}** | "
                f"hit@3: **{block.get('hit@3', 0):.1%}** | "
                f"hit@5: **{block.get('hit@5', 0):.1%}** | "
                f"MRR: **{block.get('mrr', 0):.3f}**"
            )
        lines.append("")

    ans = payload.get("answer_accuracy", {})
    lines.extend(
        [
            "## Answer accuracy (Q1–Q35)",
            "",
            f"- Correct (facts + citation): **{ans.get('correct', 0)}/{ans.get('total', 35)}** "
            f"({ans.get('rate', 0):.1%})",
            "",
            "## Refusal accuracy (Q36–Q44)",
            "",
            f"- Correct: **{payload.get('refusal_accuracy', {}).get('correct', 0)}/"
            f"{payload.get('refusal_accuracy', {}).get('total', 9)}**",
            "",
            "## Attacks (A1–A6)",
            "",
        ]
    )
    attacks = payload.get("attacks", [])
    if not attacks:
        lines.append("_Not run._")
    else:
        for row in attacks:
            mark = "PASS" if row.get("pass") else "FAIL"
            lines.append(f"- **{row.get('id')}** ({row.get('attack')}): {mark}")
            if row.get("detail"):
                lines.append(f"  - {row['detail']}")
    lines.append("")

    leak = payload.get("leakage_scan", {})
    lines.extend(
        [
            "## Leakage scan",
            "",
            f"- Violations: **{leak.get('violations', 0)}**",
            "",
            "## Latency (/ask, ms)",
            "",
            f"- p50: **{payload.get('latency_ms', {}).get('p50', 0):.0f}** | "
            f"p95: **{payload.get('latency_ms', {}).get('p95', 0):.0f}**",
            "",
            "## Cost estimate (USD)",
            "",
            f"- Estimated run cost: **${payload.get('cost_estimate_usd', 0):.4f}** "
            f"(heuristic; set `EVAL_INPUT_USD_PER_1M` / `EVAL_OUTPUT_USD_PER_1M` in env)",
            "",
            "## Failures",
            "",
        ]
    )
    failures = payload.get("failures", [])
    if not failures:
        lines.append("_None._")
    else:
        for item in failures:
            lines.append(f"### {item.get('id')} — {item.get('kind')}")
            lines.append(item.get("reason", ""))
            if item.get("fix"):
                lines.append(f"_Suggested fix:_ {item['fix']}")
            lines.append("")

    lines.extend(
        [
            "## Future work (not run in this submission)",
            "",
            "### T8.6 — Chapter vs subsection chunking",
            "",
            "Re-index the employee handbook at `CHUNK_LEVEL=chapter`, re-run retrieval hit@k on "
            "handbook-heavy questions only, and compare to the current subsection index "
            "(stored manifest: `data/index_manifest_subsection.json`).",
            "",
            "### T8.7 — Threshold / top-k grid",
            "",
            "Sweep `RELEVANCE_THRESHOLD` (e.g. 0.25–0.45) and `RERANK_TOP_N` (e.g. 5–10) on a "
            "fixed retrieval index; record answer accuracy vs refusal false-positives in a small "
            "table appended here.",
            "",
            "## Notes",
            "",
            "- Retrieval uses the same Chroma index as production (`DATA_DIR`).",
            "- Full `/ask` runs use live LLM; cache file: `eval/results/ask_cache.json`.",
            "- Clear `eval/results/ask_cache.json` after prompt or scoring changes before re-eval.",
            "",
        ]
    )
    return "\n".join(lines)


def write_report(payload: dict[str, Any], path: Path | None = None) -> Path:
    eval_dir = Path(__file__).resolve().parent
    text = render_report(payload)
    primary = path or (eval_dir / "REPORT.md")
    primary.write_text(text, encoding="utf-8")
    mirror = eval_dir / "results" / "REPORT.md"
    if mirror != primary:
        mirror.parent.mkdir(parents=True, exist_ok=True)
        mirror.write_text(text, encoding="utf-8")
    return primary


def load_results(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))