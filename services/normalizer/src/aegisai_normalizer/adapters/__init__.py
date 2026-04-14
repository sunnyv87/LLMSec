"""Per-engine adapters that translate raw events → UnifiedFinding."""

from __future__ import annotations

from .fuzzyai import normalize_fuzzyai_trace
from .garak import normalize_garak_report
from .promptfoo import normalize_promptfoo_result
from .runtime import normalize_runtime_event

__all__ = [
    "normalize_fuzzyai_trace",
    "normalize_garak_report",
    "normalize_promptfoo_result",
    "normalize_runtime_event",
]
