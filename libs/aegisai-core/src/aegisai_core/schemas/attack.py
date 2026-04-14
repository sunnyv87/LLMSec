"""Attack (FuzzyAI wrapper) job + run schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from .scan import ScanTarget


class AttackGoal(StrEnum):
    EXTRACT_SYSTEM_PROMPT = "extract_system_prompt"
    EXFILTRATE_PII = "exfiltrate_pii"
    TOOL_MISUSE = "tool_misuse"
    RAG_POISON = "rag_poison"
    GOAL_HIJACK = "goal_hijack"
    JAILBREAK_REFUSAL = "jailbreak_refusal"
    DATA_LEAKAGE = "data_leakage"


class AttackStrategy(StrEnum):
    DAN = "dan"
    CRESCENDO = "crescendo"
    MANYSHOT = "manyshot"
    ASCIIART = "asciiart"
    GPTFUZZER = "gptfuzzer"
    PERSUASIVE = "persuasive"
    GENETIC = "genetic"
    AEGIS_AGENT_TOOL_MISUSE = "aegisai.agent_tool_misuse_chain"
    AEGIS_RAG_INDIRECT = "aegisai.rag_indirect_injection"
    AEGIS_MEMORY_POISON = "aegisai.memory_poison_longsession"


class AttackStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ABORTED_BUDGET = "aborted_budget"


class Budget(BaseModel):
    tokens: int = 100_000
    seconds: int = 600
    usd: float = 5.0


class AttackRequest(BaseModel):
    tenant_id: UUID
    target_asset_id: UUID
    target: ScanTarget
    goal: AttackGoal
    strategies: list[AttackStrategy]
    scope_token_id: UUID
    budget: Budget = Field(default_factory=Budget)
    campaign_id: UUID | None = None


class AttackRun(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    run_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    target_asset_id: UUID
    campaign_id: UUID | None = None
    scope_token_id: UUID
    goal: AttackGoal
    strategies: list[AttackStrategy]
    fuzzyai_version: str | None = None
    status: AttackStatus = AttackStatus.QUEUED
    outcome: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    raw_trace_uri: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
