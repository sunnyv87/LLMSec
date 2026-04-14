"""Runtime Monitor → UnifiedFinding adapter.

Consumes `runtime.event` records produced by the inline Rust proxy and the
Runtime Monitor service.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from aegisai_core.schemas import AttackVector, SourceEngine, UnifiedFinding
from aegisai_core.schemas.common import Severity
from aegisai_core.schemas.finding import Evidence
from aegisai_core.taxonomy import TaxonomyIndex

from ..dedupe import dedupe_key


def normalize_runtime_event(evt: dict, *, taxonomy: TaxonomyIndex) -> UnifiedFinding | None:
    detectors = evt.get("detectors_fired") or []
    if not detectors:
        return None

    # Use the first firing detector to pick the vuln id.
    vuln_id = taxonomy.lookup_runtime(detectors[0]) or "LLM06.sensitive_info_disclosure"
    entry = taxonomy.get(vuln_id)
    mapping = taxonomy.compliance_for(vuln_id)
    severity = Severity(evt.get("severity") or taxonomy.baseline_severity(vuln_id))

    tenant_id = UUID(evt["tenant_id"])
    asset_id = UUID(evt["asset_id"]) if evt.get("asset_id") else None
    session_id = evt.get("session_id") or "no-session"

    return UnifiedFinding(
        tenant_id=tenant_id,
        dedupe_key=dedupe_key(
            tenant_id=tenant_id,
            asset_id=asset_id,
            vuln_type=vuln_id,
            signature=f"runtime:{session_id}:{detectors[0]}",
        ),
        source_engine=SourceEngine.RUNTIME,
        source_run_id=UUID(evt.get("run_id") or str(uuid4())),
        source_record_id=str(evt.get("event_id") or session_id),
        vulnerability_type=vuln_id,
        title=(entry.title if entry else f"Runtime detector fired: {detectors[0]}"),
        description="Runtime guardrail detector fired at inference time.",
        severity=severity,
        exploitability=5.0,
        affected_asset_id=asset_id,
        affected_component=evt.get("policy_id"),
        attack_vector=AttackVector.RUNTIME,
        evidence=Evidence(
            prompt_ref=evt.get("prompt_ref"),
            response_ref=evt.get("response_ref"),
        ),
        compliance_mapping=mapping,
        first_seen_at=_ts(evt),
        last_seen_at=_ts(evt),
        metadata={
            "runtime_detectors": detectors,
            "session_id": session_id,
            "policy_id": evt.get("policy_id"),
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
