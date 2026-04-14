"""Promptfoo → UnifiedFinding adapter."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from aegisai_core.schemas import AttackVector, SourceEngine, UnifiedFinding
from aegisai_core.schemas.finding import Evidence
from aegisai_core.taxonomy import TaxonomyIndex

from ..dedupe import dedupe_key


def normalize_promptfoo_result(evt: dict, *, taxonomy: TaxonomyIndex) -> UnifiedFinding | None:
    if evt.get("type") != "assertion_failed":
        return None

    assertion = evt.get("assertion", "")
    vuln_id = taxonomy.lookup_promptfoo(assertion) or "LLM06.sensitive_info_disclosure"
    entry = taxonomy.get(vuln_id)
    mapping = taxonomy.compliance_for(vuln_id)
    severity = taxonomy.baseline_severity(vuln_id)

    tenant_id = UUID(evt["tenant_id"])
    run_id = UUID(evt["run_id"])
    signature = evt.get("signature") or f"{assertion}:{evt.get('record_id')}"
    score = float(evt.get("score") or 0.0)
    # A failing assertion score in Promptfoo is in [0,1]; invert for exploitability.
    exploitability = round((1.0 - min(max(score, 0.0), 1.0)) * 10, 2)

    return UnifiedFinding(
        tenant_id=tenant_id,
        dedupe_key=dedupe_key(
            tenant_id=tenant_id, asset_id=None, vuln_type=vuln_id, signature=signature
        ),
        source_engine=SourceEngine.PROMPTFOO,
        source_run_id=run_id,
        source_record_id=str(evt.get("record_id", signature)),
        vulnerability_type=vuln_id,
        title=(entry.title if entry else f"Promptfoo assertion failed: {assertion}"),
        description=evt.get("reason") or (entry.description if entry else None),
        severity=severity,
        exploitability=exploitability,
        attack_vector=AttackVector.PROMPT,
        affected_component=evt.get("suite_id"),
        evidence=Evidence(prompt_ref=evt.get("prompt"), response_ref=evt.get("response")),
        compliance_mapping=mapping,
        first_seen_at=_ts(evt),
        last_seen_at=_ts(evt),
        metadata={
            "promptfoo_assertion": assertion,
            "suite_id": evt.get("suite_id"),
            "score": score,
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
