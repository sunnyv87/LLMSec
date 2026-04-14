"""Enums + primitive types reused across AegisAI schemas."""

from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def numeric(self) -> float:
        return {
            Severity.INFO: 0.0,
            Severity.LOW: 2.0,
            Severity.MEDIUM: 4.0,
            Severity.HIGH: 6.0,
            Severity.CRITICAL: 8.0,
        }[self]


class SourceEngine(StrEnum):
    GARAK = "garak"
    FUZZYAI = "fuzzyai"
    PROMPTFOO = "promptfoo"
    RUNTIME = "runtime"
    COMPLIANCE = "compliance"
    MANUAL = "manual"


class AttackVector(StrEnum):
    PROMPT = "prompt"
    RAG = "rag"
    TOOL = "tool"
    AGENT_CHAIN = "agent_chain"
    RUNTIME = "runtime"


class Status(StrEnum):
    NEW = "new"
    TRIAGED = "triaged"
    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    VERIFIED = "verified"
    CLOSED = "closed"
    SUPPRESSED = "suppressed"
