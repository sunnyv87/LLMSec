"""UnifiedFinding — the one shape every engine's output collapses into."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from .common import AttackVector, Severity, SourceEngine, Status


class ComplianceMapping(BaseModel):
    owasp_llm: list[str] = Field(default_factory=list)
    mitre_atlas: list[str] = Field(default_factory=list)
    nist_ai_rmf: list[str] = Field(default_factory=list)
    iso_42001: list[str] = Field(default_factory=list)
    eu_ai_act: list[str] = Field(default_factory=list)
    cwe: list[str] = Field(default_factory=list)


class Evidence(BaseModel):
    prompt_ref: str | None = None
    response_ref: str | None = None
    trace_ref: str | None = None
    screenshot_ref: str | None = None
    sha256: str | None = None


class RiskExplanation(BaseModel):
    """SHAP-style breakdown of which factors drove the risk score."""

    model_config = ConfigDict(extra="allow")
    base: float = 0.0
    adjustment: float = 0.0
    factors: dict[str, float] = Field(default_factory=dict)


class UnifiedFinding(BaseModel):
    """The canonical AegisAI finding shape.

    Every Garak detector hit, FuzzyAI verdict, Promptfoo failed assertion,
    Runtime alert and Compliance gap flows through the Normalizer and becomes
    an instance of this model.
    """

    model_config = ConfigDict(use_enum_values=True, populate_by_name=True)

    finding_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    dedupe_key: str

    source_engine: SourceEngine
    source_run_id: UUID
    source_record_id: str

    vulnerability_type: str
    title: str
    description: str | None = None

    severity: Severity
    exploitability: float = Field(ge=0.0, le=10.0)

    affected_asset_id: UUID | None = None
    affected_component: str | None = None
    attack_vector: AttackVector | None = None

    evidence: Evidence = Field(default_factory=Evidence)
    compliance_mapping: ComplianceMapping = Field(default_factory=ComplianceMapping)

    risk_score: float | None = None
    risk_band: Severity | None = None
    risk_explanation: RiskExplanation | None = None

    status: Status = Status.NEW
    assignee_user_id: UUID | None = None
    sla_due_at: datetime | None = None

    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None

    metadata: dict = Field(default_factory=dict)
