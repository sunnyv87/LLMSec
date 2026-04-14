"""Deterministic dedupe key builder.

A finding is considered a duplicate if it shares ``tenant + asset + vuln +
signature``. Signatures come from the engine (Garak probe id + detector,
FuzzyAI strategy + judgement, Promptfoo assertion + test-case).
"""

from __future__ import annotations

import hashlib
from uuid import UUID


def dedupe_key(
    *, tenant_id: UUID, asset_id: UUID | str | None, vuln_type: str, signature: str
) -> str:
    asset = str(asset_id) if asset_id else "no-asset"
    raw = f"{tenant_id}|{asset}|{vuln_type}|{signature}".encode()
    return hashlib.sha256(raw).hexdigest()
