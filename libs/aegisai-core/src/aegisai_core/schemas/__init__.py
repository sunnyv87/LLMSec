"""AegisAI typed schemas (pydantic v2).

These are shared across services and serialized onto Kafka. They are the
contract the Normalizer and Risk Scoring services rely on.
"""

from __future__ import annotations

from .common import AttackVector, Severity, SourceEngine, Status
from .asset import AIAsset, AssetType, Exposure, Criticality
from .finding import ComplianceMapping, Evidence, UnifiedFinding
from .scan import ScanRequest, ScanRun, ScanTarget
from .attack import AttackRequest, AttackRun, AttackGoal, AttackStrategy
from .eval import EvalRequest, EvalRun, EvalSuite
from .campaign import CampaignRequest, CampaignResult, CampaignStep
from .scope import ScopeToken

__all__ = [
    "AIAsset",
    "AssetType",
    "AttackGoal",
    "AttackRequest",
    "AttackRun",
    "AttackStrategy",
    "AttackVector",
    "CampaignRequest",
    "CampaignResult",
    "CampaignStep",
    "ComplianceMapping",
    "Criticality",
    "EvalRequest",
    "EvalRun",
    "EvalSuite",
    "Evidence",
    "Exposure",
    "ScanRequest",
    "ScanRun",
    "ScanTarget",
    "ScopeToken",
    "Severity",
    "SourceEngine",
    "Status",
    "UnifiedFinding",
]
