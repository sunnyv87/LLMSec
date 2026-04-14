"""RiskContext — asset + environment metadata that the scorer reads.

In production the context is hydrated from the Asset Registry (exposure,
criticality, data sensitivity, blast radius), the Policy Service (control
coverage) and the Threat Intel feed (trending vuln types).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RiskContext:
    exposure: str = "internal"              # internal | partner | public
    criticality: str = "medium"             # low | medium | high | crown_jewel
    blast_radius_downstream: int = 1        # e.g. # of downstream services/tenants
    data_sensitivity: str = "standard"      # standard | pii | phi | pci | regulated
    control_coverage: float = 1.0           # [0.5,1.0]; lower means fewer guardrails
    threat_intel_multiplier: float = 1.0    # [1.0,1.3]; ≥1 if vuln type is trending
    extra: dict = field(default_factory=dict)

    @classmethod
    def default(cls) -> "RiskContext":
        return cls()
