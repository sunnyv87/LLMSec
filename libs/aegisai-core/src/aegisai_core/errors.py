"""AegisAI shared error taxonomy.

Services translate these into HTTP responses via a FastAPI exception handler.
"""

from __future__ import annotations


class AegisError(Exception):
    code: str = "aegis.error"
    status: int = 500

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class ValidationFailed(AegisError):
    code = "aegis.validation_failed"
    status = 400


class Unauthorized(AegisError):
    code = "aegis.unauthorized"
    status = 401


class Forbidden(AegisError):
    code = "aegis.forbidden"
    status = 403


class NotFound(AegisError):
    code = "aegis.not_found"
    status = 404


class Conflict(AegisError):
    code = "aegis.conflict"
    status = 409


class BudgetExceeded(AegisError):
    code = "aegis.budget_exceeded"
    status = 402  # Payment Required — reused for budget semantics


class ScopeTokenInvalid(AegisError):
    code = "aegis.scope_token_invalid"
    status = 403


class UpstreamFailure(AegisError):
    code = "aegis.upstream_failure"
    status = 502
