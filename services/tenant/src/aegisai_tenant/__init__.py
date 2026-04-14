"""AegisAI Tenant Service.

Owns tenant lifecycle, cell assignment, plans, quotas, per-tenant KMS keys.
This scaffold exposes a minimal CRUD surface and a ``/v1/bootstrap`` endpoint
used by local dev to create a demo tenant.
"""
from __future__ import annotations

__version__ = "2026.4.0"
