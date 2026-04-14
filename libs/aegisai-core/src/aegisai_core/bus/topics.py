"""Per-tenant Kafka topic names.

Every production topic is prefixed ``tenant.<tid>.*`` so broker ACLs can enforce
isolation — a compromised service can only produce/consume its tenant's shard.
"""

from __future__ import annotations

from uuid import UUID


class Topics:
    @staticmethod
    def asset_discovered(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.asset.discovered"

    @staticmethod
    def asset_upserted(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.asset.upserted"

    # Scan / Attack / Eval
    @staticmethod
    def scan_requested(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.scan.requested"

    @staticmethod
    def scan_finished(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.scan.finished"

    @staticmethod
    def garak_raw(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.garak.raw.report"

    @staticmethod
    def attack_requested(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.attack.requested"

    @staticmethod
    def fuzzyai_raw(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.fuzzyai.raw.trace"

    @staticmethod
    def eval_requested(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.eval.requested"

    @staticmethod
    def promptfoo_raw(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.promptfoo.raw.result"

    # Runtime
    @staticmethod
    def runtime_event(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.runtime.event"

    # Normalizer / Risk / Findings
    @staticmethod
    def finding_normalized(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.finding.normalized"

    @staticmethod
    def finding_scored(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.finding.scored"

    @staticmethod
    def finding_created(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.finding.created"

    # Campaigns
    @staticmethod
    def campaign_started(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.campaign.started"

    @staticmethod
    def campaign_finished(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.campaign.finished"

    # Audit / compliance
    @staticmethod
    def audit(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.audit.event"

    @staticmethod
    def compliance_status(tenant_id: UUID) -> str:
        return f"tenant.{tenant_id}.compliance.status.changed"

    # Convenience for subscribers that want all tenants in dev.
    @staticmethod
    def wildcard(suffix: str) -> str:
        return f"tenant\\..*\\.{suffix}"
