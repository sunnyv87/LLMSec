"""Scanner background worker.

Takes a queued ``ScanRun`` + original ``ScanRequest`` and drives the Garak
runner. Every detector hit is produced to Kafka (``tenant.<id>.garak.raw.report``)
where the Normalizer picks it up; when the run finishes, a terminal
``scan.finished`` event is emitted.
"""

from __future__ import annotations

from datetime import datetime, timezone

from aegisai_core.bus import KafkaProducer, Topics
from aegisai_core.logging import get_logger
from aegisai_core.schemas import ScanRequest, ScanRun
from aegisai_core.schemas.scan import ScanStatus

from .garak_runner import GarakRunner

log = get_logger(__name__)


async def dispatch_scan(
    *, run: ScanRun, req: ScanRequest, producer: KafkaProducer
) -> None:
    run.status = ScanStatus.RUNNING
    run.started_at = datetime.now(timezone.utc)
    runner = GarakRunner()

    try:
        async for evt in runner.run(req):
            # Enrich the event with provenance for the Normalizer.
            payload = {
                **evt,
                "tenant_id": str(run.tenant_id),
                "run_id": str(run.run_id),
                "campaign_id": str(run.campaign_id) if run.campaign_id else None,
                "asset_id": str(run.asset_id),
                "ts": datetime.now(timezone.utc).isoformat(),
            }
            await producer.send(Topics.garak_raw(run.tenant_id), payload, key=str(run.asset_id))
        run.status = ScanStatus.SUCCEEDED
    except Exception as e:
        log.exception("scanner.run.failed", run_id=str(run.run_id), err=str(e))
        run.status = ScanStatus.FAILED
        run.error = str(e)

    run.finished_at = datetime.now(timezone.utc)
    await producer.send(
        Topics.scan_finished(run.tenant_id),
        {
            "run_id": str(run.run_id),
            "tenant_id": str(run.tenant_id),
            "asset_id": str(run.asset_id),
            "status": run.status,
            "campaign_id": str(run.campaign_id) if run.campaign_id else None,
        },
    )
    log.info("scanner.run.finished", run_id=str(run.run_id), status=run.status)
