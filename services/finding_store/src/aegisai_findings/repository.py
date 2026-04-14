"""Findings repository — single writer for the ``findings`` table.

Every call enters a ``tenant_session`` so Postgres RLS policies pin SELECT /
INSERT / UPDATE to the caller's tenant.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from aegisai_core.db import tenant_session
from aegisai_core.db.models import FindingRow
from aegisai_core.logging import get_logger
from aegisai_core.schemas import UnifiedFinding
from aegisai_core.schemas.common import Severity, Status

log = get_logger(__name__)


def _to_row(f: UnifiedFinding) -> dict:
    return {
        "finding_id": f.finding_id,
        "tenant_id": f.tenant_id,
        "dedupe_key": f.dedupe_key,
        "source_engine": f.source_engine,
        "source_run_id": f.source_run_id,
        "source_record_id": f.source_record_id,
        "vulnerability_type": f.vulnerability_type,
        "title": f.title,
        "description": f.description,
        "severity": f.severity,
        "exploitability": f.exploitability,
        "affected_asset_id": f.affected_asset_id,
        "affected_component": f.affected_component,
        "attack_vector": f.attack_vector,
        "evidence_ref": f.evidence.trace_ref or f.evidence.response_ref,
        "risk_score": f.risk_score,
        "risk_band": f.risk_band,
        "risk_explanation": (f.risk_explanation.model_dump() if f.risk_explanation else None),
        "owasp_llm_ids": f.compliance_mapping.owasp_llm,
        "mitre_atlas_ids": f.compliance_mapping.mitre_atlas,
        "nist_ai_rmf_ids": f.compliance_mapping.nist_ai_rmf,
        "iso_42001_ids": f.compliance_mapping.iso_42001,
        "eu_ai_act_ids": f.compliance_mapping.eu_ai_act,
        "cwe_ids": f.compliance_mapping.cwe,
        "status": f.status,
        "first_seen_at": f.first_seen_at,
        "last_seen_at": f.last_seen_at,
        "metadata_": f.metadata,
    }


async def upsert_finding(f: UnifiedFinding) -> None:
    row = _to_row(f)
    async with tenant_session(f.tenant_id) as session:
        stmt = pg_insert(FindingRow).values(**row)
        stmt = stmt.on_conflict_do_update(
            index_elements=["tenant_id", "dedupe_key", "first_seen_at"],
            set_={
                "last_seen_at": datetime.now(timezone.utc),
                "severity": row["severity"],
                "risk_score": row["risk_score"],
                "risk_band": row["risk_band"],
                "risk_explanation": row["risk_explanation"],
            },
        )
        await session.execute(stmt)
        log.info(
            "findings.upsert",
            dedupe=row["dedupe_key"][:12],
            vuln=row["vulnerability_type"],
            sev=row["severity"],
            risk=row["risk_score"],
        )


async def list_findings(
    *,
    tenant_id: UUID,
    status: Status | None = None,
    severity: Severity | None = None,
    engine: str | None = None,
    asset_id: UUID | None = None,
    limit: int = 100,
) -> list[dict]:
    async with tenant_session(tenant_id) as session:
        q = select(FindingRow)
        if status:
            q = q.where(FindingRow.status == status)
        if severity:
            q = q.where(FindingRow.severity == severity)
        if engine:
            q = q.where(FindingRow.source_engine == engine)
        if asset_id:
            q = q.where(FindingRow.affected_asset_id == asset_id)
        q = q.order_by(FindingRow.risk_score.desc().nulls_last()).limit(limit)
        rows = (await session.execute(q)).scalars().all()
        return [_row_to_dict(r) for r in rows]


async def get_finding(tenant_id: UUID, finding_id: UUID) -> dict | None:
    async with tenant_session(tenant_id) as session:
        r = (
            await session.execute(
                select(FindingRow).where(FindingRow.finding_id == finding_id)
            )
        ).scalar_one_or_none()
        return _row_to_dict(r) if r else None


async def patch_finding(
    tenant_id: UUID,
    finding_id: UUID,
    *,
    status: Status | None = None,
    assignee: UUID | None = None,
) -> dict | None:
    async with tenant_session(tenant_id) as session:
        values: dict = {}
        if status:
            values["status"] = status
        if assignee:
            values["assignee_user_id"] = assignee
        if not values:
            return await get_finding(tenant_id, finding_id)
        await session.execute(
            update(FindingRow).where(FindingRow.finding_id == finding_id).values(**values)
        )
    return await get_finding(tenant_id, finding_id)


def _row_to_dict(r: FindingRow) -> dict:
    return {
        "finding_id": str(r.finding_id),
        "tenant_id": str(r.tenant_id),
        "dedupe_key": r.dedupe_key,
        "source_engine": r.source_engine,
        "source_run_id": str(r.source_run_id),
        "source_record_id": r.source_record_id,
        "vulnerability_type": r.vulnerability_type,
        "title": r.title,
        "description": r.description,
        "severity": r.severity,
        "exploitability": float(r.exploitability) if r.exploitability is not None else None,
        "affected_asset_id": str(r.affected_asset_id) if r.affected_asset_id else None,
        "affected_component": r.affected_component,
        "attack_vector": r.attack_vector,
        "evidence_ref": r.evidence_ref,
        "risk_score": float(r.risk_score) if r.risk_score is not None else None,
        "risk_band": r.risk_band,
        "risk_explanation": r.risk_explanation,
        "owasp_llm_ids": r.owasp_llm_ids,
        "mitre_atlas_ids": r.mitre_atlas_ids,
        "nist_ai_rmf_ids": r.nist_ai_rmf_ids,
        "cwe_ids": r.cwe_ids,
        "status": r.status,
        "assignee_user_id": str(r.assignee_user_id) if r.assignee_user_id else None,
        "first_seen_at": r.first_seen_at.isoformat(),
        "last_seen_at": r.last_seen_at.isoformat(),
        "metadata": r.metadata_,
    }
