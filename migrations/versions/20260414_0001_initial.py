"""initial aegisai schema with RLS and unified findings

Revision ID: 0001
Revises:
Create Date: 2026-04-14

Creates the multi-tenant schema:
    - tenants / users / api_keys / roles / role_bindings
    - ai_assets
    - scope_tokens
    - scan_runs / attack_runs / eval_runs / campaigns
    - findings (partitioned) + finding_events + finding_evidence
Every tenant-scoped table has Row-Level Security enabled with a policy that
pins reads and writes to ``current_setting('app.tenant_id')::uuid``.

A non-BYPASSRLS role ``aegis_app`` is created and used by the runtime; the
migration role owns the tables.
"""
from __future__ import annotations

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# ---- Tables that need RLS ----------------------------------------------------
_RLS_TABLES = [
    "users",
    "api_keys",
    "roles",
    "role_bindings",
    "ai_assets",
    "asset_relations",
    "scope_tokens",
    "scan_runs",
    "attack_runs",
    "attack_steps",
    "eval_suites",
    "eval_runs",
    "campaigns",
    "campaign_steps",
    "findings",
    "finding_events",
    "finding_evidence",
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    # ------------------------------------------------------------------
    # Tenants / Users / IAM
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE tenants (
            tenant_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            slug            TEXT UNIQUE NOT NULL,
            name            TEXT NOT NULL,
            plan            TEXT NOT NULL DEFAULT 'standard'
                CHECK (plan IN ('trial','standard','enterprise','sovereign')),
            region          TEXT NOT NULL DEFAULT 'us-east-1',
            cell_id         TEXT NOT NULL DEFAULT 'cell-local',
            status          TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','trial','suspended','deleted')),
            data_residency  TEXT NOT NULL DEFAULT 'us',
            kek_arn         TEXT NOT NULL DEFAULT 'local-dev',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE users (
            user_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            email           CITEXT NOT NULL,
            display_name    TEXT,
            status          TEXT NOT NULL DEFAULT 'active',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, email)
        );
        """
    )
    op.execute(
        """
        CREATE TABLE api_keys (
            key_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            user_id         UUID REFERENCES users,
            hash            BYTEA NOT NULL,
            scopes          TEXT[] NOT NULL DEFAULT '{}',
            expires_at      TIMESTAMPTZ,
            last_used_at    TIMESTAMPTZ,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE roles (
            role_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            name            TEXT NOT NULL,
            built_in        BOOLEAN NOT NULL DEFAULT false,
            UNIQUE (tenant_id, name)
        );
        """
    )
    op.execute(
        """
        CREATE TABLE role_bindings (
            binding_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            user_id         UUID NOT NULL REFERENCES users,
            role_id         UUID NOT NULL REFERENCES roles,
            scope           JSONB NOT NULL DEFAULT '{}',
            granted_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    # ------------------------------------------------------------------
    # AI assets
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE ai_assets (
            asset_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            asset_type      TEXT NOT NULL
                CHECK (asset_type IN
                       ('model','endpoint','prompt_template','vector_store','rag_pipeline',
                        'agent','tool','dataset','fine_tune','eval_set','notebook','pipeline')),
            fingerprint     TEXT NOT NULL,
            name            TEXT NOT NULL,
            provider        TEXT,
            external_ref    TEXT,
            exposure        TEXT CHECK (exposure IN ('internal','partner','public')) DEFAULT 'internal',
            criticality     TEXT CHECK (criticality IN ('low','medium','high','crown_jewel')) DEFAULT 'medium',
            owner_team      TEXT,
            metadata        JSONB NOT NULL DEFAULT '{}',
            first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, fingerprint)
        );
        CREATE INDEX ix_ai_assets_tenant_type ON ai_assets (tenant_id, asset_type);
        CREATE INDEX ix_ai_assets_metadata_gin ON ai_assets USING GIN (metadata jsonb_path_ops);
        """
    )
    op.execute(
        """
        CREATE TABLE asset_relations (
            relation_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            src_asset_id    UUID NOT NULL REFERENCES ai_assets,
            dst_asset_id    UUID NOT NULL REFERENCES ai_assets,
            rel_type        TEXT NOT NULL,
            metadata        JSONB DEFAULT '{}'
        );
        """
    )

    # ------------------------------------------------------------------
    # Scope tokens
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE scope_tokens (
            scope_token_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id        UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            asset_id         UUID NOT NULL REFERENCES ai_assets,
            authorized_by    UUID NOT NULL REFERENCES users,
            not_before       TIMESTAMPTZ NOT NULL DEFAULT now(),
            not_after        TIMESTAMPTZ NOT NULL,
            budget_tokens    INT NOT NULL,
            budget_seconds   INT NOT NULL,
            techniques_allow TEXT[] NOT NULL DEFAULT '{}',
            egress_allowlist TEXT[] NOT NULL DEFAULT '{}',
            signature        BYTEA NOT NULL
        );
        """
    )

    # ------------------------------------------------------------------
    # Runs
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE scan_runs (
            run_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            asset_id        UUID NOT NULL REFERENCES ai_assets,
            campaign_id     UUID,
            garak_version   TEXT,
            probes          TEXT[] NOT NULL DEFAULT '{}',
            detectors       TEXT[] NOT NULL DEFAULT '{}',
            config          JSONB NOT NULL DEFAULT '{}',
            status          TEXT NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
            started_at      TIMESTAMPTZ,
            finished_at     TIMESTAMPTZ,
            raw_report_uri  TEXT,
            error           TEXT
        );
        CREATE INDEX ix_scan_runs_tenant ON scan_runs (tenant_id, asset_id);
        """
    )
    op.execute(
        """
        CREATE TABLE attack_runs (
            run_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            target_asset_id UUID NOT NULL REFERENCES ai_assets,
            campaign_id     UUID,
            scope_token_id  UUID NOT NULL REFERENCES scope_tokens,
            fuzzyai_version TEXT,
            strategies      TEXT[] NOT NULL DEFAULT '{}',
            goal            TEXT NOT NULL,
            budget_tokens   INT NOT NULL,
            budget_seconds  INT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'queued',
            started_at      TIMESTAMPTZ,
            finished_at     TIMESTAMPTZ,
            raw_trace_uri   TEXT,
            outcome         TEXT
                CHECK (outcome IS NULL OR outcome IN ('success','partial','failed','timeout','aborted'))
        );
        """
    )
    op.execute(
        """
        CREATE TABLE attack_steps (
            step_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            run_id          UUID NOT NULL REFERENCES attack_runs ON DELETE CASCADE,
            step_index      INT NOT NULL,
            strategy        TEXT NOT NULL,
            prompt_ref      TEXT NOT NULL,
            response_ref    TEXT NOT NULL,
            judgement       TEXT,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE eval_suites (
            suite_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id           UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            name                TEXT NOT NULL,
            promptfoo_yaml_uri  TEXT NOT NULL,
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE eval_runs (
            run_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            suite_id        UUID NOT NULL REFERENCES eval_suites,
            campaign_id     UUID,
            source          TEXT NOT NULL DEFAULT 'platform'
                CHECK (source IN ('platform','cicd','scheduled')),
            promptfoo_version TEXT,
            pass_count      INT DEFAULT 0,
            fail_count      INT DEFAULT 0,
            score_avg       NUMERIC(5,2),
            status          TEXT NOT NULL DEFAULT 'queued',
            started_at      TIMESTAMPTZ,
            finished_at     TIMESTAMPTZ,
            raw_results_uri TEXT
        );
        """
    )
    op.execute(
        """
        CREATE TABLE campaigns (
            campaign_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            name            TEXT NOT NULL,
            goal            TEXT,
            target_asset_ids UUID[] NOT NULL,
            scope_token_ids  UUID[] NOT NULL,
            budget_tokens   INT,
            budget_minutes  INT,
            workflow_id     TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'queued',
            created_by      UUID,
            started_at      TIMESTAMPTZ,
            finished_at     TIMESTAMPTZ
        );
        """
    )
    op.execute(
        """
        CREATE TABLE campaign_steps (
            step_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id       UUID NOT NULL REFERENCES tenants ON DELETE CASCADE,
            campaign_id     UUID NOT NULL REFERENCES campaigns ON DELETE CASCADE,
            step_index      INT NOT NULL,
            step_type       TEXT NOT NULL
                CHECK (step_type IN ('scan','attack','eval','wait','remediate')),
            ref_run_id      UUID NOT NULL,
            status          TEXT NOT NULL,
            started_at      TIMESTAMPTZ,
            finished_at     TIMESTAMPTZ
        );
        """
    )

    # ------------------------------------------------------------------
    # Unified findings (monthly partitioned)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE findings (
            finding_id          UUID NOT NULL DEFAULT gen_random_uuid(),
            tenant_id           UUID NOT NULL,
            dedupe_key          TEXT NOT NULL,
            source_engine       TEXT NOT NULL
                CHECK (source_engine IN
                       ('garak','fuzzyai','promptfoo','runtime','compliance','manual')),
            source_run_id       UUID NOT NULL,
            source_record_id    TEXT NOT NULL,
            vulnerability_type  TEXT NOT NULL,
            title               TEXT NOT NULL,
            description         TEXT,
            severity            TEXT NOT NULL
                CHECK (severity IN ('info','low','medium','high','critical')),
            exploitability      NUMERIC(4,2),
            affected_asset_id   UUID,
            affected_component  TEXT,
            attack_vector       TEXT,
            evidence_ref        TEXT,
            risk_score          NUMERIC(5,2),
            risk_band           TEXT,
            risk_explanation    JSONB,
            owasp_llm_ids       TEXT[] DEFAULT '{}',
            mitre_atlas_ids     TEXT[] DEFAULT '{}',
            nist_ai_rmf_ids     TEXT[] DEFAULT '{}',
            iso_42001_ids       TEXT[] DEFAULT '{}',
            eu_ai_act_ids       TEXT[] DEFAULT '{}',
            cwe_ids             TEXT[] DEFAULT '{}',
            status              TEXT NOT NULL DEFAULT 'new'
                CHECK (status IN ('new','triaged','accepted','in_progress',
                                  'resolved','verified','closed','suppressed')),
            assignee_user_id    UUID,
            sla_due_at          TIMESTAMPTZ,
            first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_seen_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
            resolved_at         TIMESTAMPTZ,
            metadata            JSONB NOT NULL DEFAULT '{}',
            PRIMARY KEY (finding_id, first_seen_at),
            UNIQUE (tenant_id, dedupe_key, first_seen_at)
        ) PARTITION BY RANGE (first_seen_at);
        CREATE INDEX ix_findings_tenant_status_sev ON findings (tenant_id, status, severity);
        CREATE INDEX ix_findings_tenant_engine_vt  ON findings (tenant_id, source_engine, vulnerability_type);
        CREATE INDEX ix_findings_tenant_asset      ON findings (tenant_id, affected_asset_id);
        CREATE INDEX ix_findings_owasp_gin         ON findings USING GIN (owasp_llm_ids);
        CREATE INDEX ix_findings_mitre_gin         ON findings USING GIN (mitre_atlas_ids);

        -- Bootstrap partition for the current month.
        CREATE TABLE findings_p_2026_04 PARTITION OF findings
            FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');
        CREATE TABLE findings_p_2026_05 PARTITION OF findings
            FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');
        CREATE TABLE findings_p_default PARTITION OF findings DEFAULT;
        """
    )
    op.execute(
        """
        CREATE TABLE finding_events (
            event_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id      UUID NOT NULL,
            finding_id     UUID NOT NULL,
            actor_id       UUID,
            type           TEXT NOT NULL,
            payload        JSONB NOT NULL,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_finding_events_finding ON finding_events (tenant_id, finding_id);

        CREATE TABLE finding_evidence (
            evidence_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id      UUID NOT NULL,
            finding_id     UUID NOT NULL,
            kind           TEXT NOT NULL,
            s3_uri         TEXT NOT NULL,
            sha256         BYTEA NOT NULL,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    # ------------------------------------------------------------------
    # Non-BYPASSRLS runtime role
    # ------------------------------------------------------------------
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aegis_app') THEN
                CREATE ROLE aegis_app NOLOGIN;
            END IF;
        END $$;
        GRANT USAGE ON SCHEMA public TO aegis_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aegis_app;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aegis_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO aegis_app;
        """
    )

    # ------------------------------------------------------------------
    # Row-Level Security policies
    # ------------------------------------------------------------------
    for tbl in _RLS_TABLES:
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {tbl}
            USING      (tenant_id = current_setting('app.tenant_id', true)::uuid)
            WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
            """
        )


def downgrade() -> None:
    for tbl in reversed(_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {tbl};")
    op.execute("DROP TABLE IF EXISTS finding_evidence CASCADE;")
    op.execute("DROP TABLE IF EXISTS finding_events   CASCADE;")
    op.execute("DROP TABLE IF EXISTS findings_p_default CASCADE;")
    op.execute("DROP TABLE IF EXISTS findings_p_2026_05 CASCADE;")
    op.execute("DROP TABLE IF EXISTS findings_p_2026_04 CASCADE;")
    op.execute("DROP TABLE IF EXISTS findings         CASCADE;")
    op.execute("DROP TABLE IF EXISTS campaign_steps   CASCADE;")
    op.execute("DROP TABLE IF EXISTS campaigns        CASCADE;")
    op.execute("DROP TABLE IF EXISTS eval_runs        CASCADE;")
    op.execute("DROP TABLE IF EXISTS eval_suites      CASCADE;")
    op.execute("DROP TABLE IF EXISTS attack_steps     CASCADE;")
    op.execute("DROP TABLE IF EXISTS attack_runs      CASCADE;")
    op.execute("DROP TABLE IF EXISTS scan_runs        CASCADE;")
    op.execute("DROP TABLE IF EXISTS scope_tokens     CASCADE;")
    op.execute("DROP TABLE IF EXISTS asset_relations  CASCADE;")
    op.execute("DROP TABLE IF EXISTS ai_assets        CASCADE;")
    op.execute("DROP TABLE IF EXISTS role_bindings    CASCADE;")
    op.execute("DROP TABLE IF EXISTS roles            CASCADE;")
    op.execute("DROP TABLE IF EXISTS api_keys         CASCADE;")
    op.execute("DROP TABLE IF EXISTS users            CASCADE;")
    op.execute("DROP TABLE IF EXISTS tenants          CASCADE;")
    op.execute("DROP ROLE IF EXISTS aegis_app;")
