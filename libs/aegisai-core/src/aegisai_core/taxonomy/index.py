"""Load + query the AegisAI vulnerability taxonomy."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from ..schemas.common import Severity
from ..schemas.finding import ComplianceMapping

_DEFAULT_PATH = Path(__file__).parent / "taxonomy.yaml"


@dataclass
class TaxonomyEntry:
    id: str
    title: str
    description: str
    baseline_severity: Severity
    compliance: ComplianceMapping
    garak_probes: list[str] = field(default_factory=list)
    fuzzyai_strategies: list[str] = field(default_factory=list)
    promptfoo_assertions: list[str] = field(default_factory=list)
    runtime_detectors: list[str] = field(default_factory=list)


class TaxonomyIndex:
    """Bidirectional index: vuln-id ↔ engine signals, plus compliance lookups."""

    def __init__(self, entries: list[TaxonomyEntry]) -> None:
        self._by_id: dict[str, TaxonomyEntry] = {e.id: e for e in entries}
        self._garak: dict[str, str] = {}
        self._fuzzyai: dict[str, str] = {}
        self._promptfoo: dict[str, str] = {}
        self._runtime: dict[str, str] = {}
        for e in entries:
            for p in e.garak_probes:
                self._garak[p.lower()] = e.id
            for s in e.fuzzyai_strategies:
                self._fuzzyai[s.lower()] = e.id
            for a in e.promptfoo_assertions:
                self._promptfoo[a.lower()] = e.id
            for d in e.runtime_detectors:
                self._runtime[d.lower()] = e.id

    @classmethod
    def load(cls, path: str | Path | None = None) -> TaxonomyIndex:
        p = Path(path) if path else _DEFAULT_PATH
        raw = yaml.safe_load(p.read_text())
        entries: list[TaxonomyEntry] = []
        for item in raw:
            sources = item.get("sources") or {}
            entries.append(
                TaxonomyEntry(
                    id=item["id"],
                    title=item["title"],
                    description=item.get("description", ""),
                    baseline_severity=Severity(item["baseline_severity"]),
                    compliance=ComplianceMapping(**(item.get("compliance") or {})),
                    garak_probes=(sources.get("garak") or {}).get("probes", []),
                    fuzzyai_strategies=(sources.get("fuzzyai") or {}).get("strategies", []),
                    promptfoo_assertions=(sources.get("promptfoo") or {}).get("assertions", []),
                    runtime_detectors=(sources.get("runtime") or {}).get("detectors", []),
                )
            )
        return cls(entries)

    # ----- lookups used by the Normalizer ------------------------------------

    def get(self, vuln_id: str) -> TaxonomyEntry | None:
        return self._by_id.get(vuln_id)

    def lookup_garak(self, probe: str) -> str | None:
        """Map a Garak probe name (possibly nested like ``promptinject.Foo``) to a vuln id."""
        key = probe.lower()
        # Try progressively shorter prefixes: foo.bar.baz -> foo.bar -> foo
        while key:
            if key in self._garak:
                return self._garak[key]
            if "." not in key:
                break
            key = key.rsplit(".", 1)[0]
        return None

    def lookup_fuzzyai(self, strategy: str) -> str | None:
        return self._fuzzyai.get(strategy.lower())

    def lookup_promptfoo(self, assertion: str) -> str | None:
        return self._promptfoo.get(assertion.lower())

    def lookup_runtime(self, detector: str) -> str | None:
        return self._runtime.get(detector.lower())

    def compliance_for(self, vuln_id: str) -> ComplianceMapping:
        e = self._by_id.get(vuln_id)
        return e.compliance if e else ComplianceMapping()

    def baseline_severity(self, vuln_id: str) -> Severity:
        e = self._by_id.get(vuln_id)
        return e.baseline_severity if e else Severity.INFO


@lru_cache
def default_taxonomy() -> TaxonomyIndex:
    return TaxonomyIndex.load()
