"""AegisAI Attack Service.

Wraps FuzzyAI (CyberArk) as a multi-tenant microservice. All runs are gated on
a signed scope token, executed inside a gVisor sandbox with egress allow-list,
and monitored by a hard budget guard.
"""
from __future__ import annotations

__version__ = "2026.4.0"
