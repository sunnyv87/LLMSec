"""Canonical AegisAI vulnerability taxonomy.

One flat catalogue of vulnerability types, with compliance mappings and a list
of source signals from each engine (Garak probe, FuzzyAI strategy, Promptfoo
assertion, Runtime detector).
"""

from __future__ import annotations

from .index import TaxonomyEntry, TaxonomyIndex

__all__ = ["TaxonomyEntry", "TaxonomyIndex"]
