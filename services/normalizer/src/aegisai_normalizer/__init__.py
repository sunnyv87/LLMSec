"""AegisAI Normalizer Service.

Subscribes to ``tenant.*.garak.raw.report``, ``tenant.*.fuzzyai.raw.trace``,
``tenant.*.promptfoo.raw.result`` and ``tenant.*.runtime.event``; converts each
raw record into a ``UnifiedFinding`` via the per-engine adapter; publishes
``tenant.<id>.finding.normalized`` for the Risk Scoring service.
"""
from __future__ import annotations

__version__ = "2026.4.0"
