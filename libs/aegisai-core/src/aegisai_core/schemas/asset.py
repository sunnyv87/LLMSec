"""AI asset model — canonical across Discovery and Asset Registry."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class AssetType(StrEnum):
    MODEL = "model"
    ENDPOINT = "endpoint"
    PROMPT_TEMPLATE = "prompt_template"
    VECTOR_STORE = "vector_store"
    RAG_PIPELINE = "rag_pipeline"
    AGENT = "agent"
    TOOL = "tool"
    DATASET = "dataset"
    FINE_TUNE = "fine_tune"
    EVAL_SET = "eval_set"


class Exposure(StrEnum):
    INTERNAL = "internal"
    PARTNER = "partner"
    PUBLIC = "public"


class Criticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CROWN_JEWEL = "crown_jewel"


class AIAsset(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    asset_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    asset_type: AssetType
    fingerprint: str
    name: str
    provider: str | None = None
    external_ref: str | None = None
    exposure: Exposure = Exposure.INTERNAL
    criticality: Criticality = Criticality.MEDIUM
    owner_team: str | None = None
    metadata: dict = Field(default_factory=dict)
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
