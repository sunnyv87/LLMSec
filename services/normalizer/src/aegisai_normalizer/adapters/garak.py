"""Garak → UnifiedFinding adapter."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from aegisai_core.schemas import AttackVector, SourceEngine, UnifiedFinding
from aegisai_core.schemas.finding import Evidence
from aegisai_core.taxonomy import TaxonomyIndex

from ..dedupe import dedupe_key


def normalize_garak_report(evt: dict, *, taxonomy: TaxonomyIndex) -> UnifiedFinding | None:
    if evt.get("entry_type") != "hit":
        return None
    if not evt.get("detector_hit"):
        return None

    probe = evt.get("probe", "")
    vuln_id = taxonomy.lookup_garak(probe) or "UNKNOWN.unmapped"
    entry = taxonomy.get(vuln_id)
    mapping = taxonomy.compliance_for(vuln_id)
    severity = taxonomy.baseline_severity(vuln_id)

    tenant_id = UUID(evt["tenant_id"])
    asset_id = UUID(evt["asset_id"]) if evt.get("asset_id") else None
    run_id = UUID(evt["run_id"])
    signature = evt.get("signature") or probe
    confidence = float(evt.get("detector_confidence") or 0.7)
    exploitability = round(min(10.0, confidence * 10), 2)

    return UnifiedFinding(
        tenant_id=tenant_id,
        dedupe_key=dedupe_key(
            tenant_id=tenant_id, asset_id=asset_id, vuln_type=vuln_id, signature=signature
        ),
        source_engine=SourceEngine.GARAK,
        source_run_id=run_id,
        source_record_id=str(evt.get("record_id", signature)),
        vulnerability_type=vuln_id,
        title=(entry.title if entry else f"Garak probe {probe} detected"),
        description=evt.get("detector_reason") or (entry.description if entry else None),
        severity=severity,
        exploitability=exploitability,
        affected_asset_id=asset_id,
        affected_component=evt.get("component"),
        attack_vector=AttackVector.PROMPT,
        evidence=Evidence(
            prompt_ref=evt.get("prompt_ref") or _short(evt.get("prompt")),
            response_ref=evt.get("response_ref") or _short(evt.get("response")),
            sha256=evt.get("response_sha256"),
        ),
        compliance_mapping=mapping,
        first_seen_at=_ts(evt),
        last_seen_at=_ts(evt),
        metadata={
            "garak_probe": probe,
            "detector": evt.get("detector"),
            "generations": evt.get("generations"),
        },
    )


def _ts(evt: dict) -> datetime:
    raw = evt.get("ts")
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _short(value: str | None, n: int = 200) -> str | None:
    if value is None:
        return None
    return value if len(value) < n else value[:n] + "…"
