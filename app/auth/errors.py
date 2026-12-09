"""Authentication and authorization errors."""

from __future__ import annotations


class Unauthorized(Exception):
    """Missing, invalid, or revoked API key."""


class AuthenticationRequired(Unauthorized):
    """No API key provided."""