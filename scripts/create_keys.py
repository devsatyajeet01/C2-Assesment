"""Generate API keys and hashed registry (never store raw keys in keys.json)."""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auth.keys import build_registry_entries, generate_api_key, save_registry
from app.config import get_settings


def _merge_env(path: Path, updates: dict[str, str]) -> None:
    existing: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.strip().startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            existing[key.strip()] = value.strip()
    existing.update(updates)
    lines = [f"{k}={v}" for k, v in sorted(existing.items())]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--env-file",
        type=Path,
        default=ROOT / ".env",
        help="Write KEY_PEPPER and raw API keys here (default: .env)",
    )
    parser.add_argument(
        "--skip-env",
        action="store_true",
        help="Only write keys.json; print raw keys to stdout",
    )
    args = parser.parse_args()

    settings = get_settings()
    pepper = secrets.token_urlsafe(32)
    hr_key = generate_api_key()
    finance_key = generate_api_key()
    general_key = generate_api_key()
    revoked_key = generate_api_key()

    records = build_registry_entries(
        pepper,
        hr_key=hr_key,
        finance_key=finance_key,
        general_key=general_key,
        revoked_key=revoked_key,
    )
    save_registry(settings.keys_registry_path, records)

    if args.skip_env:
        print("KEY_PEPPER", pepper, sep="=")
        print("HR_API_KEY", hr_key, sep="=")
        print("FINANCE_API_KEY", finance_key, sep="=")
        print("GENERAL_API_KEY", general_key, sep="=")
        print("REVOKED_API_KEY", revoked_key, sep="=")
    else:
        _merge_env(
            args.env_file,
            {
                "KEY_PEPPER": pepper,
                "HR_API_KEY": hr_key,
                "FINANCE_API_KEY": finance_key,
                "GENERAL_API_KEY": general_key,
                "REVOKED_API_KEY": revoked_key,
            },
        )

    print(f"registry_written={settings.keys_registry_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())