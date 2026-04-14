"""Eval (Promptfoo wrapper) job + run schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class EvalStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EvalSource(StrEnum):
    PLATFORM = "platform"
    CICD = "cicd"
    SCHEDULED = "scheduled"


class EvalSuite(BaseModel):
    suite_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    name: str
    promptfoo_yaml_uri: str
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EvalRequest(BaseModel):
    tenant_id: UUID
    suite_id: UUID
    source: EvalSource = EvalSource.PLATFORM
    campaign_id: UUID | None = None
    tag: str | None = None
    concurrency: int = 8


class EvalRun(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    run_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    suite_id: UUID
    campaign_id: UUID | None = None
    source: EvalSource = EvalSource.PLATFORM
    promptfoo_version: str | None = None
    pass_count: int = 0
    fail_count: int = 0
    score_avg: float | None = None
    status: EvalStatus = EvalStatus.QUEUED
    started_at: datetime | None = None
    finished_at: datetime | None = None
    raw_results_uri: str | None = None
