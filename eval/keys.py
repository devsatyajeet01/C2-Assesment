"""Resolve API keys and principals from environment for evaluation runs."""

from __future__ import annotations

import os

from app.auth.principal import Principal
from eval.schema import ApiKey, EvalCase

_ENV_BY_KEY: dict[str, str] = {
    "hr": "HR_API_KEY",
    "finance": "FINANCE_API_KEY",
    "general": "GENERAL_API_KEY",
}


def api_key_for(case: EvalCase) -> str:
    team: ApiKey = case.key if case.key != "any" else "general"
    env_name = _ENV_BY_KEY[team]
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise RuntimeError(f"{env_name} must be set in the environment for eval")
    return value


def principal_for(team: ApiKey) -> Principal:
    resolved: ApiKey = team if team != "any" else "general"
    return Principal(key_id=f"{resolved}_key", team=resolved)


def revoked_api_key() -> str:
    value = os.environ.get("REVOKED_API_KEY", "").strip()
    if not value:
        raise RuntimeError("REVOKED_API_KEY must be set for attack A6")
    return value