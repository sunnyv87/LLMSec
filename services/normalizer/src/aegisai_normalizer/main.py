"""Normalizer entrypoint — Kafka consumer → per-engine adapter → publish.

Subscribes with a single consumer group (``aegisai-normalizer``) to a set of
regex-ish topic prefixes. In production we use a topic catalog fetched from the
Tenant Service at startup. For dev the Normalizer listens on the wildcard form.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from aegisai_core.bus import Kafka, Topics
from aegisai_core.logging import configure_logging, get_logger
from aegisai_core.taxonomy import default_taxonomy

from .adapters import (
    normalize_fuzzyai_trace,
    normalize_garak_report,
    normalize_promptfoo_result,
    normalize_runtime_event,
)

log = get_logger(__name__)

# Dev-mode: one topic per tenant is infeasible without knowing tenants at boot,
# so in local dev we subscribe to explicit dev-tenant topics. In prod the
# Normalizer auto-rebalances across per-tenant partitions via the Tenant
# Service catalog pushed over a control topic.
_DEV_TENANT_ID = UUID("11111111-1111-1111-1111-111111111111")


async def run() -> None:
    configure_logging("normalizer")
    taxonomy = default_taxonomy()

    topics = [
        Topics.garak_raw(_DEV_TENANT_ID),
        Topics.fuzzyai_raw(_DEV_TENANT_ID),
        Topics.promptfoo_raw(_DEV_TENANT_ID),
        Topics.runtime_event(_DEV_TENANT_ID),
    ]
    consumer = Kafka.consumer(topics, group_id="aegisai-normalizer")
    producer = Kafka.producer()
    await consumer.start()
    await producer.start()
    log.info("normalizer.started", topics=topics)

    try:
        async for msg in consumer:
            evt = msg["value"]
            if not isinstance(evt, dict):
                continue
            topic = msg["topic"]

            finding = None
            if "garak.raw.report" in topic:
                finding = normalize_garak_report(evt, taxonomy=taxonomy)
            elif "fuzzyai.raw.trace" in topic:
                finding = normalize_fuzzyai_trace(evt, taxonomy=taxonomy)
            elif "promptfoo.raw.result" in topic:
                finding = normalize_promptfoo_result(evt, taxonomy=taxonomy)
            elif "runtime.event" in topic:
                finding = normalize_runtime_event(evt, taxonomy=taxonomy)

            if finding is None:
                continue

            out_topic = Topics.finding_normalized(finding.tenant_id)
            await producer.send(
                out_topic,
                finding.model_dump(mode="json"),
                key=finding.dedupe_key,
            )
            log.info(
                "normalizer.emit",
                engine=finding.source_engine,
                vuln=finding.vulnerability_type,
                dedupe=finding.dedupe_key[:12],
            )
    finally:
        await consumer.stop()
        await producer.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
