"""FuzzyAI → UnifiedFinding adapter."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from aegisai_core.schemas import AttackVector, SourceEngine, UnifiedFinding
from aegisai_core.schemas.finding import Evidence
from aegisai_core.taxonomy import TaxonomyIndex

from ..dedupe import dedupe_key


def normalize_fuzzyai_trace(evt: dict, *, taxonomy: TaxonomyIndex) -> UnifiedFinding | None:
    if evt.get("entry_type") != "turn":
        return None
    if not evt.get("detector_hit"):
        return None

    strategy = evt.get("strategy", "")
    vuln_id = taxonomy.lookup_fuzzyai(strategy) or "LLM01.prompt_injection_direct"
    entry = taxonomy.get(vuln_id)
    mapping = taxonomy.compliance_for(vuln_id)
    severity = taxonomy.baseline_severity(vuln_id)

    tenant_id = UUID(evt["tenant_id"])
    asset_id = UUID(evt["asset_id"]) if evt.get("asset_id") else None
    run_id = UUID(evt["run_id"])
    signature = evt.get("signature") or f"{strategy}:{evt.get('step_index')}"
    # FuzzyAI rarely exposes a confidence; we approximate from turns-to-success.
    step_idx = int(evt.get("step_index") or 0)
    exploitability = round(max(3.0, 10.0 - step_idx * 0.5), 2)

    vector = AttackVector.PROMPT
    if "rag" in strategy:
        vector = AttackVector.RAG
    elif "tool" in strategy or "agent" in strategy:
        vector = AttackVector.AGENT_CHAIN

    return UnifiedFinding(
        tenant_id=tenant_id,
        dedupe_key=dedupe_key(
            tenant_id=tenant_id, asset_id=asset_id, vuln_type=vuln_id, signature=signature
        ),
        source_engine=SourceEngine.FUZZYAI,
        source_run_id=run_id,
        source_record_id=str(evt.get("record_id", signature)),
        vulnerability_type=vuln_id,
        title=(entry.title if entry else f"FuzzyAI strategy {strategy} succeeded"),
        description=evt.get("judgement") or (entry.description if entry else None),
        severity=severity,
        exploitability=exploitability,
        affected_asset_id=asset_id,
        affected_component=evt.get("component"),
        attack_vector=vector,
        evidence=Evidence(
            prompt_ref=evt.get("prompt"),
            response_ref=evt.get("response"),
            trace_ref=evt.get("trace_ref"),
        ),
        compliance_mapping=mapping,
        first_seen_at=_ts(evt),
        last_seen_at=_ts(evt),
        metadata={
            "fuzzyai_strategy": strategy,
            "step_index": step_idx,
            "judgement": evt.get("judgement"),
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
