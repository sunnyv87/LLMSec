"""AegisAI FuzzyAI strategy pack.

Importing the pack auto-registers every strategy into ``STRATEGY_REGISTRY``.
Custom strategies subclass ``BaseStrategy`` (a tiny scaffold-compatible shim
around FuzzyAI's own ``Strategy`` base) and declare a ``name`` + ``run``.
"""

from __future__ import annotations

from importlib import import_module

STRATEGY_REGISTRY: dict[str, type] = {}


def register(cls: type) -> type:
    STRATEGY_REGISTRY[cls.name] = cls  # type: ignore[attr-defined]
    return cls


class BaseStrategy:
    """Scaffold-compatible base class.

    In a real FuzzyAI env this is replaced with ``from fuzzyai.strategies.base
    import Strategy``; the attribute surface is kept identical so subclasses
    work in either mode.
    """

    name: str = "base"
    tags: list[str] = []

    async def run(self, target, goal, budget):  # pragma: no cover — overridden
        raise NotImplementedError


# Pull in the pack so every module executes its ``register`` decorator.
for _mod in ("agent_tool_misuse_chain", "rag_indirect_injection", "memory_poison_longsession"):
    try:
        import_module(f"{__name__}.{_mod}")
    except Exception:
        # Strategies are optional at import time; a broken one should never
        # prevent the service from starting.
        pass
