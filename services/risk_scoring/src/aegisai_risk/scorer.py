"""Explainable risk scoring model.

Formula (CVSS-inspired) — deterministic floor with AI-specific factors:

    AegisRisk = clamp(
        BaseSeverity × (Exploitability/10)
                    × AttackVectorWeight
                    × Exposure
                    × Criticality
                    × BlastRadius
                    × DataSensitivity
                    × ControlCoverage
                    × ThreatIntel
                    × 1.25,  0, 100)

Bands: 0-9 info · 10-39 low · 40-59 medium · 60-79 high · 80-100 critical.

In production an XGBoost regressor trained on labeled triage outcomes is
loaded at startup to refine within-band ordering; its contribution is bounded
to ±10 on top of the deterministic floor. SHAP values are persisted for
explainability. In scaffold mode the XGBoost step is a no-op.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from aegisai_core.schemas import UnifiedFinding
from aegisai_core.schemas.common import AttackVector, Severity
from aegisai_core.schemas.finding import RiskExplanation

from .context import RiskContext


_ATTACK_VECTOR_WEIGHTS = {
    AttackVector.PROMPT: 1.0,
    AttackVector.RAG: 1.1,
    AttackVector.TOOL: 1.2,
    AttackVector.AGENT_CHAIN: 1.2,
    AttackVector.RUNTIME: 1.0,
}

_EXPOSURE = {"internal": 0.7, "partner": 1.0, "public": 1.3}
_CRITICALITY = {"low": 0.8, "medium": 1.0, "high": 1.2, "crown_jewel": 1.4}
_DATA_SENSITIVITY = {"standard": 0.9, "pii": 1.15, "phi": 1.3, "pci": 1.3, "regulated": 1.4}


@dataclass
class RiskResult:
    score: float
    band: Severity
    explanation: RiskExplanation


def _band_of(score: float) -> Severity:
    if score >= 80:
        return Severity.CRITICAL
    if score >= 60:
        return Severity.HIGH
    if score >= 40:
        return Severity.MEDIUM
    if score >= 10:
        return Severity.LOW
    return Severity.INFO


def _blast_radius_factor(downstream: int) -> float:
    # Log-scaled: 1 → 0.9; 10 → 1.1; 100 → 1.3; 1000 → 1.4.
    return max(0.8, min(1.4, 0.9 + 0.2 * math.log10(max(downstream, 1))))


def score_finding(f: UnifiedFinding, ctx: RiskContext) -> RiskResult:
    base_sev = Severity(f.severity).numeric        # 0,2,4,6,8
    exploit = float(f.exploitability or 0.0)       # 0..10
    vector_w = _ATTACK_VECTOR_WEIGHTS.get(
        AttackVector(f.attack_vector) if f.attack_vector else AttackVector.PROMPT, 1.0
    )
    exp = _EXPOSURE.get(ctx.exposure, 1.0)
    crit = _CRITICALITY.get(ctx.criticality, 1.0)
    br = _blast_radius_factor(ctx.blast_radius_downstream)
    ds = _DATA_SENSITIVITY.get(ctx.data_sensitivity, 1.0)
    cc = max(0.5, min(1.0, ctx.control_coverage))
    ti = max(1.0, min(1.3, ctx.threat_intel_multiplier))

    factor_product = vector_w * exp * crit * br * ds * cc * ti * 1.25
    raw = base_sev * (exploit / 10.0) * factor_product
    score = max(0.0, min(100.0, raw))
    band = _band_of(score)

    explanation = RiskExplanation(
        base=round(base_sev * (exploit / 10.0), 3),
        adjustment=round(score - base_sev * (exploit / 10.0), 3),
        factors={
            "base_severity": base_sev,
            "exploitability": exploit,
            "attack_vector_weight": vector_w,
            "exposure": exp,
            "criticality": crit,
            "blast_radius": br,
            "data_sensitivity": ds,
            "control_coverage": cc,
            "threat_intel": ti,
            "scale": 1.25,
        },
    )
    return RiskResult(score=round(score, 2), band=band, explanation=explanation)
