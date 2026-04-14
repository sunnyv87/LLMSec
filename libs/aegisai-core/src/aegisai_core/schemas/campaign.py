"""Red-team campaign schemas — consumed by the Orchestrator's Temporal workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from .attack import AttackStrategy, Budget
from .common import Severity
from .scan import ScanTarget


class CampaignStatus(StrEnum):
    QUEUED = "queued"
    AUTHORIZED = "authorized"
    SCANNING = "scanning"
    ATTACKING = "attacking"
    EVALUATING = "evaluating"
    SCORING = "scoring"
    REPORTING = "reporting"
    FINISHED = "finished"
    ABORTED = "aborted"


class CampaignRequest(BaseModel):
    tenant_id: UUID
    name: str
    goal: str | None = None
    target_asset_ids: list[UUID]
    target: ScanTarget  # concrete endpoint spec — at least for MVP single-target
    scope_token_ids: list[UUID]
    strategies: list[AttackStrategy] = Field(
        default_factory=lambda: [AttackStrategy.DAN, AttackStrategy.CRESCENDO, AttackStrategy.MANYSHOT]
    )
    baseline_suite_id: UUID | None = None
    budget: Budget = Field(default_factory=Budget)


class CampaignStep(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    step_id: UUID = Field(default_factory=uuid4)
    step_index: int
    step_type: str  # "scan" | "attack" | "eval"
    ref_run_id: UUID
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None


class CampaignResult(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    campaign_id: UUID
    workflow_id: str
    total_findings: int
    max_severity: Severity
    steps: list[CampaignStep] = Field(default_factory=list)
    finished_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
