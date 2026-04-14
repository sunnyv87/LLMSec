"""Attack budget guard — aborts runs that exceed tokens/seconds/USD."""

from __future__ import annotations

import time
from dataclasses import dataclass

from aegisai_core.errors import BudgetExceeded


@dataclass
class BudgetGuard:
    max_tokens: int
    max_seconds: int
    max_usd: float

    consumed_tokens: int = 0
    consumed_usd: float = 0.0
    started_at: float = 0.0

    def __post_init__(self) -> None:
        self.started_at = time.monotonic()

    def charge(self, *, tokens: int = 0, usd: float = 0.0) -> None:
        self.consumed_tokens += tokens
        self.consumed_usd += usd
        self.check()

    def check(self) -> None:
        elapsed = time.monotonic() - self.started_at
        if self.consumed_tokens > self.max_tokens:
            raise BudgetExceeded(
                f"token budget exceeded: {self.consumed_tokens} > {self.max_tokens}"
            )
        if elapsed > self.max_seconds:
            raise BudgetExceeded(
                f"time budget exceeded: {elapsed:.1f}s > {self.max_seconds}s"
            )
        if self.consumed_usd > self.max_usd:
            raise BudgetExceeded(
                f"usd budget exceeded: {self.consumed_usd:.4f} > {self.max_usd}"
            )
