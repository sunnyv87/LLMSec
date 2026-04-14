"""Scope token — signed authorization for adversarial tooling.

Every Garak scan or FuzzyAI attack run requires a signed scope token that
authorises tests against a specific asset, with a budget, technique allow-list,
and egress allow-list. This is the primary safety rail for AegisAI's offensive
surface.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ScopeToken(BaseModel):
    scope_token_id: UUID = Field(default_factory=uuid4)
    tenant_id: UUID
    asset_id: UUID
    authorized_by: UUID  # user_id
    not_before: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    not_after: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc) + timedelta(hours=4)
    )
    budget_tokens: int = 100_000
    budget_seconds: int = 600
    techniques_allow: list[str] = Field(default_factory=list)
    egress_allowlist: list[str] = Field(default_factory=list)
    signature: str | None = None  # base64 Ed25519 detached signature

    def canonical_bytes(self) -> bytes:
        """Canonical representation used for signing/verification."""
        return "|".join(
            [
                str(self.scope_token_id),
                str(self.tenant_id),
                str(self.asset_id),
                str(self.authorized_by),
                self.not_before.isoformat(),
                self.not_after.isoformat(),
                str(self.budget_tokens),
                str(self.budget_seconds),
                ",".join(sorted(self.techniques_allow)),
                ",".join(sorted(self.egress_allowlist)),
            ]
        ).encode()
