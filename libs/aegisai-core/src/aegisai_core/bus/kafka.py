"""Thin async Kafka wrapper around aiokafka.

Designed so tests can monkeypatch a single ``Kafka`` facade rather than the
low-level producer/consumer.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

import orjson
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from ..config import settings
from ..logging import get_logger

log = get_logger(__name__)


def _serialize(value: Any) -> bytes:
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, str):
        return value.encode()
    return orjson.dumps(value)


def _deserialize(raw: bytes) -> Any:
    try:
        return orjson.loads(raw)
    except Exception:
        try:
            return json.loads(raw.decode())
        except Exception:
            return raw


class KafkaProducer:
    def __init__(self, bootstrap: str | None = None) -> None:
        self._bootstrap = bootstrap or settings.kafka_bootstrap
        self._p: AIOKafkaProducer | None = None

    async def start(self) -> None:
        self._p = AIOKafkaProducer(
            bootstrap_servers=self._bootstrap,
            client_id=f"{settings.kafka_client_id}-prod",
            acks="all",
            enable_idempotence=True,
            max_batch_size=64 * 1024,
            linger_ms=20,
            compression_type="lz4",
        )
        await self._p.start()

    async def stop(self) -> None:
        if self._p is not None:
            await self._p.stop()
            self._p = None

    async def send(self, topic: str, value: Any, *, key: str | None = None) -> None:
        assert self._p is not None, "KafkaProducer not started"
        await self._p.send_and_wait(
            topic,
            value=_serialize(value),
            key=key.encode() if key else None,
        )
        log.debug("kafka.produced", topic=topic, key=key)


class KafkaConsumer:
    def __init__(
        self,
        topics: list[str],
        group_id: str,
        bootstrap: str | None = None,
    ) -> None:
        self._topics = topics
        self._group = group_id
        self._bootstrap = bootstrap or settings.kafka_bootstrap
        self._c: AIOKafkaConsumer | None = None

    async def start(self) -> None:
        self._c = AIOKafkaConsumer(
            *self._topics,
            bootstrap_servers=self._bootstrap,
            group_id=self._group,
            client_id=f"{settings.kafka_client_id}-{self._group}",
            enable_auto_commit=False,
            auto_offset_reset="latest",
        )
        await self._c.start()

    async def stop(self) -> None:
        if self._c is not None:
            await self._c.stop()
            self._c = None

    async def __aiter__(self) -> AsyncIterator[dict[str, Any]]:
        assert self._c is not None, "KafkaConsumer not started"
        async for msg in self._c:
            yield {
                "topic": msg.topic,
                "key": msg.key.decode() if msg.key else None,
                "value": _deserialize(msg.value),
                "offset": msg.offset,
                "partition": msg.partition,
            }
            await self._c.commit()


class Kafka:
    """Facade used by services so tests can swap it out."""

    @staticmethod
    def producer() -> KafkaProducer:
        return KafkaProducer()

    @staticmethod
    def consumer(topics: list[str], group_id: str) -> KafkaConsumer:
        return KafkaConsumer(topics, group_id)
