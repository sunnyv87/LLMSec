"""AegisAI Finding Store Service.

Canonical RLS-protected store for unified findings. The only writer for the
``findings`` table. Consumes ``tenant.*.finding.scored`` from Kafka, upserts
with deduplication, and exposes a REST API for triage + search.
"""
from __future__ import annotations

__version__ = "2026.4.0"
