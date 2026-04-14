"""AegisAI API Gateway.

In prod the edge is Envoy + Kong; this FastAPI service is the dev-mode
aggregator used by the CLI + SDK during local work and for air-gapped
single-node deployments.
"""
from __future__ import annotations

__version__ = "2026.4.0"
