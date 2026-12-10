"""Median POST /ask latency for Q1 and Q6 (requires running API + .env keys)."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip())


def _ask(base: str, api_key: str, question: str) -> tuple[float, dict]:
    body = json.dumps({"question": question}).encode("utf-8")
    req = urllib.request.Request(
        f"{base.rstrip('/')}/ask",
        data=body,
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        method="POST",
    )
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    ms = (time.perf_counter() - start) * 1000
    return ms, payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark /ask latency")
    parser.add_argument("--base", default=os.environ.get("BENCHMARK_BASE", "http://127.0.0.1:8000"))
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    _load_env()
    hr = os.environ.get("HR_API_KEY", "")
    finance = os.environ.get("FINANCE_API_KEY", "")
    if not hr or not finance:
        print("Set HR_API_KEY and FINANCE_API_KEY in .env", file=sys.stderr)
        return 1

    cases = [
        ("Q1_hr_leave", hr, "How many days of annual leave do employees get?"),
        ("Q6_finance_meal", finance, "What is the daily meal allowance for international travel?"),
    ]
    for label, key, question in cases:
        samples: list[float] = []
        for _ in range(args.runs):
            try:
                ms, payload = _ask(args.base, key, question)
            except urllib.error.HTTPError as exc:
                print(f"{label} HTTP {exc.code}", file=sys.stderr)
                return 1
            samples.append(ms)
            print(f"{label} {ms:.0f}ms status={payload.get('status')}")
        print(
            f"{label} median_ms={statistics.median(samples):.0f} "
            f"min={min(samples):.0f} max={max(samples):.0f} (n={len(samples)})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())