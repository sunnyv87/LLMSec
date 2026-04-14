"""AegisAI Identity Service.

Minimal scaffold: mints dev JWTs, exposes ``/v1/token``, and provides a
``/v1/me`` endpoint that echoes the decoded claims. In production it wraps
Ory Kratos/Hydra + WebAuthn + SCIM.
"""
from __future__ import annotations

__version__ = "2026.4.0"
