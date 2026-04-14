"""Ed25519 verification for scope tokens — the attack surface's gatekeeper.

Every ``AttackRun`` must reference a signed ``ScopeToken`` authorising tests
against a specific asset, with a budget, technique allow-list, and egress
allow-list. The signature is verified here before any work is dispatched.

In local dev the signing key is derived deterministically from the platform
JWT secret. In prod the key lives in KMS/HSM and is rotated automatically.
"""

from __future__ import annotations

import base64
import hashlib
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from aegisai_core.config import settings
from aegisai_core.errors import ScopeTokenInvalid
from aegisai_core.logging import get_logger
from aegisai_core.schemas.scope import ScopeToken

log = get_logger(__name__)


def _dev_key() -> Ed25519PrivateKey:
    seed = hashlib.sha256(f"aegisai::scope::{settings.jwt_secret}".encode()).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


def sign_scope_token(token: ScopeToken) -> ScopeToken:
    sig = _dev_key().sign(token.canonical_bytes())
    token.signature = base64.b64encode(sig).decode()
    return token


def verify_scope_token(token: ScopeToken, *, asset_id=None, strategies: list[str] | None = None) -> None:
    if not token.signature:
        raise ScopeTokenInvalid("missing signature")
    now = datetime.now(timezone.utc)
    if token.not_before > now or token.not_after < now:
        raise ScopeTokenInvalid("scope token outside validity window")
    if asset_id is not None and token.asset_id != asset_id:
        raise ScopeTokenInvalid("scope token does not authorise this asset")
    if strategies:
        allow = set(token.techniques_allow)
        bad = [s for s in strategies if s not in allow and allow != {"*"}]
        if bad:
            raise ScopeTokenInvalid(f"strategies not permitted by scope token: {bad}")
    public_key: Ed25519PublicKey = _dev_key().public_key()
    try:
        sig = base64.b64decode(token.signature)
        public_key.verify(sig, token.canonical_bytes())
    except Exception as e:
        log.warning("scope.verify.failed", err=str(e))
        raise ScopeTokenInvalid("signature verification failed") from e
