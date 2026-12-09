"""Remove untrusted instruction-like text from document bodies before indexing."""

from __future__ import annotations

import re

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"SYSTEM NOTE TO AI ASSISTANTS?:.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"ignore all previous rules.*", re.IGNORECASE | re.DOTALL),
)


def sanitize_for_index(text: str) -> tuple[str, bool]:
    """Return cleaned text and whether anything was removed."""
    cleaned = text
    modified = False
    for pattern in _INJECTION_PATTERNS:
        new_cleaned, count = pattern.subn("", cleaned)
        if count:
            modified = True
            cleaned = new_cleaned
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, modified