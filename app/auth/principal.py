"""Authenticated caller identity from API key."""

from __future__ import annotations

from dataclasses import dataclass

from app.models import Team


@dataclass(frozen=True, slots=True)
class Principal:
    key_id: str
    team: Team