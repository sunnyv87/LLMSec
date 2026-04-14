"""AegisAI Evaluation Service.

Wraps Promptfoo (Node-native) as a microservice by spawning a Node worker as a
child process and shipping normalized results to Kafka.
"""
from __future__ import annotations

__version__ = "2026.4.0"
