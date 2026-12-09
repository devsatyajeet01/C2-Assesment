"""Extract API keys from HTTP headers (no team or role from the request body)."""

from __future__ import annotations


def extract_api_key(
    authorization: str | None = None,
    x_api_key: str | None = None,
) -> str | None:
    if x_api_key is not None and x_api_key.strip():
        return x_api_key.strip()
    if authorization is not None:
        value = authorization.strip()
        if value.lower().startswith("bearer ") and len(value) > 7:
            return value[7:].strip()
    return None