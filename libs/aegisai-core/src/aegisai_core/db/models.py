"""SQLAlchemy 2.x models mirroring the Alembic schema.

Kept terse on purpose — only the columns services touch at runtime.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ---------- Tenant ------------------------------------------------------------


class Tenant(Base):
    __tablename__ = "tenants"
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    plan: Mapped[str] = mapped_column(String(32), default="standard")
    region: Mapped[str] = mapped_column(String(32), default="us-east-1")
    cell_id: Mapped[str] = mapped_column(String(32), default="cell-local")
    status: Mapped[str] = mapped_column(String(32), default="active")
    data_residency: Mapped[str] = mapped_column(String(32), default="us")
    kek_arn: Mapped[str] = mapped_column(String(256), default="local-dev")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("tenants.tenant_id"))
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_user_tenant_email"),)


# ---------- Asset -------------------------------------------------------------


class AIAsset(Base):
    __tablename__ = "ai_assets"
    asset_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("tenants.tenant_id"))
    asset_type: Mapped[str] = mapped_column(String(32))
    fingerprint: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(200))
    provider: Mapped[str | None] = mapped_column(String(64))
    external_ref: Mapped[str | None] = mapped_column(String(512))
    exposure: Mapped[str] = mapped_column(String(16), default="internal")
    criticality: Mapped[str] = mapped_column(String(16), default="medium")
    owner_team: Mapped[str | None] = mapped_column(String(128))
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        UniqueConstraint("tenant_id", "fingerprint", name="uq_asset_tenant_fingerprint"),
        Index("ix_ai_assets_tenant_type", "tenant_id", "asset_type"),
    )


# ---------- Scope token -------------------------------------------------------


class ScopeTokenRow(Base):
    __tablename__ = "scope_tokens"
    scope_token_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    asset_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    authorized_by: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    not_before: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    not_after: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    budget_tokens: Mapped[int] = mapped_column(Integer)
    budget_seconds: Mapped[int] = mapped_column(Integer)
    techniques_allow: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    egress_allowlist: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    signature: Mapped[bytes] = mapped_column("signature", JSON, default=b"")


# ---------- Runs --------------------------------------------------------------


class ScanRunRow(Base):
    __tablename__ = "scan_runs"
    run_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    asset_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    campaign_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    garak_version: Mapped[str | None] = mapped_column(String(32))
    probes: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    detectors: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_report_uri: Mapped[str | None] = mapped_column(String(1024))
    error: Mapped[str | None] = mapped_column(Text)


class AttackRunRow(Base):
    __tablename__ = "attack_runs"
    run_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    target_asset_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    campaign_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    scope_token_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    fuzzyai_version: Mapped[str | None] = mapped_column(String(32))
    strategies: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    goal: Mapped[str] = mapped_column(String(64))
    budget_tokens: Mapped[int] = mapped_column(Integer)
    budget_seconds: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_trace_uri: Mapped[str | None] = mapped_column(String(1024))
    outcome: Mapped[str | None] = mapped_column(String(32))


class EvalRunRow(Base):
    __tablename__ = "eval_runs"
    run_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    suite_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    campaign_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="platform")
    promptfoo_version: Mapped[str | None] = mapped_column(String(32))
    pass_count: Mapped[int] = mapped_column(Integer, default=0)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    score_avg: Mapped[float | None] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_results_uri: Mapped[str | None] = mapped_column(String(1024))


class CampaignRow(Base):
    __tablename__ = "campaigns"
    campaign_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    name: Mapped[str] = mapped_column(String(200))
    goal: Mapped[str | None] = mapped_column(Text)
    target_asset_ids: Mapped[list[UUID]] = mapped_column(ARRAY(PGUUID(as_uuid=True)))
    scope_token_ids: Mapped[list[UUID]] = mapped_column(ARRAY(PGUUID(as_uuid=True)))
    budget_tokens: Mapped[int | None] = mapped_column(Integer)
    budget_minutes: Mapped[int | None] = mapped_column(Integer)
    workflow_id: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    created_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------- Findings ----------------------------------------------------------


class FindingRow(Base):
    __tablename__ = "findings"
    finding_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    dedupe_key: Mapped[str] = mapped_column(String(128))
    source_engine: Mapped[str] = mapped_column(String(32))
    source_run_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(256))
    vulnerability_type: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))
    exploitability: Mapped[float | None] = mapped_column(Numeric(4, 2))
    affected_asset_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    affected_component: Mapped[str | None] = mapped_column(String(200))
    attack_vector: Mapped[str | None] = mapped_column(String(32))
    evidence_ref: Mapped[str | None] = mapped_column(String(1024))
    risk_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    risk_band: Mapped[str | None] = mapped_column(String(16))
    risk_explanation: Mapped[dict | None] = mapped_column(JSONB)
    owasp_llm_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    mitre_atlas_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    nist_ai_rmf_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    iso_42001_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    eu_ai_act_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    cwe_ids: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    status: Mapped[str] = mapped_column(String(32), default="new")
    assignee_user_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)

    __table_args__ = (
        UniqueConstraint("tenant_id", "dedupe_key", name="uq_finding_tenant_dedupe"),
        Index("ix_findings_tenant_status_sev", "tenant_id", "status", "severity"),
        Index("ix_findings_tenant_engine_vt", "tenant_id", "source_engine", "vulnerability_type"),
        Index("ix_findings_tenant_asset", "tenant_id", "affected_asset_id"),
        CheckConstraint("severity IN ('info','low','medium','high','critical')", name="ck_finding_sev"),
    )
