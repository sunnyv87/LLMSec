"""Scanner (Garak wrapper) job + run schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class ScanStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScanTarget(BaseModel):
    """How the Scanner should address the LLM/RAG/Agent under test.

    ``model_type`` follows Garak's target kinds: ``openai``, ``rest``,
    ``huggingface``, ``function``, etc.
    """

    model_type: str
    model_name: str
    endpoint: str | None = None
    secret_ref: str | None = None  # Secrets Broker reference
    generations: int = 5
    extra: dict = Field(default_factory=dict)


class ScanRequest(BaseModel):
    tenant_id: UUID
    asset_id: UUID
    target: ScanTarget
    probes: list[str]
    detectors: list[str] = Field(default_factory=list)
    buffs: list[str] = Field(default_factory=list)
    campaign_id: UUID | None = None
    seed: int = 0


class ScanRun(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    run_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    asset_id: UUID
    campaign_id: UUID | None = None
    probes: list[str]
    detectors: list[str]
    status: ScanStatus = ScanStatus.QUEUED
    garak_version: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    raw_report_uri: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
