"""Kafka consumer — ``tenant.*.finding.scored`` → Postgres upsert."""

from __future__ import annotations

import asyncio
from uuid import UUID

from aegisai_core.bus import Kafka, Topics
from aegisai_core.logging import get_logger
from aegisai_core.schemas import UnifiedFinding

from .repository import upsert_finding

log = get_logger(__name__)


async def run_consumer(stop_event: asyncio.Event) -> None:
    _DEV_TENANT_ID = UUID("11111111-1111-1111-1111-111111111111")
    consumer = Kafka.consumer(
        [Topics.finding_scored(_DEV_TENANT_ID)], group_id="aegisai-findings-writer"
    )
    await consumer.start()
    try:
        async for msg in consumer:
            if stop_event.is_set():
                return
            try:
                f = UnifiedFinding.model_validate(msg["value"])
            except Exception as e:
                log.warning("findings.consumer.bad_payload", err=str(e))
                continue
            try:
                await upsert_finding(f)
            except Exception as e:
                log.exception("findings.consumer.upsert_failed", err=str(e))
    finally:
        await consumer.stop()
