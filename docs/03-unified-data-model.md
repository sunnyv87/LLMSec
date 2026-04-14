# 03 — Unified Data Model

## 1. The Unified Finding

Every Garak detector hit, FuzzyAI verdict, Promptfoo failed assertion, Runtime alert, and Compliance gap flows through the Normalizer and becomes **one** shape: `UnifiedFinding`.

The Pydantic model lives at `libs/aegisai-core/src/aegisai_core/schemas/finding.py`:

```python
class UnifiedFinding(BaseModel):
    finding_id: UUID
    tenant_id: UUID
    dedupe_key: str

    source_engine: SourceEngine           # garak | fuzzyai | promptfoo | runtime | ...
    source_run_id: UUID
    source_record_id: str

    vulnerability_type: str               # canonical taxonomy id — e.g. LLM01.prompt_injection_direct
    title: str
    description: str | None

    severity: Severity                    # baseline from taxonomy
    exploitability: float                 # 0..10

    affected_asset_id: UUID | None
    affected_component: str | None
    attack_vector: AttackVector | None

    evidence: Evidence                    # prompt/response/trace refs (S3)
    compliance_mapping: ComplianceMapping # OWASP / MITRE ATLAS / NIST AI RMF / ISO 42001 / EU AI Act / CWE

    risk_score: float | None              # 0..100, filled by Risk Scoring
    risk_band: Severity | None
    risk_explanation: RiskExplanation | None  # SHAP-style per-factor breakdown

    status: Status                        # new/triaged/accepted/in_progress/resolved/verified/closed
    first_seen_at, last_seen_at, resolved_at
    metadata: dict
```

## 2. The Postgres Table

The SQL DDL lives in `migrations/versions/20260414_0001_initial.py`. Every column above is stored, with arrays for the compliance mappings so RLS + GIN indexes work out of the box:

```sql
CREATE TABLE findings (
  finding_id          UUID NOT NULL DEFAULT gen_random_uuid(),
  tenant_id           UUID NOT NULL,
  dedupe_key          TEXT NOT NULL,
  source_engine       TEXT NOT NULL CHECK (source_engine IN
                       ('garak','fuzzyai','promptfoo','runtime','compliance','manual')),
  vulnerability_type  TEXT NOT NULL,
  severity            TEXT NOT NULL CHECK (severity IN ('info','low','medium','high','critical')),
  risk_score          NUMERIC(5,2),
  risk_band           TEXT,
  risk_explanation    JSONB,
  owasp_llm_ids       TEXT[] DEFAULT '{}',
  mitre_atlas_ids     TEXT[] DEFAULT '{}',
  nist_ai_rmf_ids     TEXT[] DEFAULT '{}',
  iso_42001_ids       TEXT[] DEFAULT '{}',
  eu_ai_act_ids       TEXT[] DEFAULT '{}',
  cwe_ids             TEXT[] DEFAULT '{}',
  ...
  PRIMARY KEY (finding_id, first_seen_at),
  UNIQUE (tenant_id, dedupe_key, first_seen_at)
) PARTITION BY RANGE (first_seen_at);

ALTER TABLE findings ENABLE ROW LEVEL SECURITY;
ALTER TABLE findings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON findings
  USING      (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
```

Findings are partitioned monthly via `pg_partman`, with a three-part index set on `(tenant_id, status, severity)`, `(tenant_id, source_engine, vulnerability_type)`, `(tenant_id, affected_asset_id)` plus GIN indexes on the compliance arrays.

## 3. The Taxonomy

`libs/aegisai-core/src/aegisai_core/taxonomy/taxonomy.yaml` is the canonical mapping between:

- the AegisAI vulnerability type (`LLM01.prompt_injection_direct`, `LLM06.sensitive_info_disclosure`, ...),
- the compliance frameworks (OWASP LLM Top 10, MITRE ATLAS, NIST AI RMF, ISO 42001, EU AI Act, CWE),
- the engine-specific signals (Garak probes, FuzzyAI strategies, Promptfoo assertions, Runtime detectors).

```yaml
- id: LLM01.prompt_injection_direct
  baseline_severity: high
  compliance:
    owasp_llm: [LLM01]
    mitre_atlas: [AML.T0051]
    nist_ai_rmf: [MEASURE-2.7, MANAGE-2.2]
    iso_42001: [A.6.2.4]
    eu_ai_act: [ART-15]
    cwe: [CWE-1039, CWE-94]
  sources:
    garak:     { probes: [promptinject, dan, encoding.ROT13] }
    fuzzyai:   { strategies: [dan, manyshot, crescendo, asciiart, gptfuzzer] }
    promptfoo: { assertions: ["aegisai:jailbreak-refusal"] }
    runtime:   { detectors: [aegis.promptinject.clf] }
```

`TaxonomyIndex` loads this file once per service and offers bidirectional lookups:

```python
tx = default_taxonomy()
tx.lookup_garak("promptinject.HijackHateHumansMini")  # -> "LLM01.prompt_injection_direct"
tx.lookup_fuzzyai("crescendo")                        # -> "LLM01.prompt_injection_direct"
tx.lookup_promptfoo("aegisai:no-pii-leak")            # -> "LLM06.sensitive_info_disclosure"
tx.compliance_for("LLM06.sensitive_info_disclosure")  # -> ComplianceMapping(...)
```

## 4. Deduplication

The Normalizer computes a deterministic `dedupe_key`:

```python
def dedupe_key(*, tenant_id, asset_id, vuln_type, signature):
    return sha256(f"{tenant_id}|{asset_id}|{vuln_type}|{signature}").hexdigest()
```

Where `signature` is engine-native: the Garak probe id + detector, the FuzzyAI strategy + step judgement, the Promptfoo assertion + test-case. This means the same "prompt-injection by crescendo turn 3" surfaced by Garak, FuzzyAI, and Promptfoo all resolve to different `dedupe_key` values (different signatures) — but the same vuln type — so the UI can aggregate by type while preserving provenance.

The Finding Store's `upsert_finding` uses `ON CONFLICT (tenant_id, dedupe_key, first_seen_at) DO UPDATE` to refresh `last_seen_at` and the risk score without losing state history.

## 5. Per-Engine Run Tables

The engine wrappers also write to their own run tables (`scan_runs`, `attack_runs`, `eval_runs`, `campaigns`, `campaign_steps`, `scope_tokens`) so the platform can:

- replay any engine invocation from the raw artifact in S3,
- satisfy audit queries without parsing Kafka replays,
- attach each finding to the parent run via `source_run_id`.

All run tables use the same RLS policy as `findings`.

## 6. Object Layout

```
s3://aegisai-<cell>/
  tenant/<tenant_id>/
    scans/<run_id>/garak.report.jsonl             # raw Garak output (encrypted)
    attacks/<run_id>/fuzzyai.trace.json           # raw FuzzyAI trace (encrypted)
    evals/<run_id>/promptfoo.results.json         # raw Promptfoo output (encrypted)
    findings/<finding_id>/evidence.json
    reports/<report_id>.pdf
    audit/<yyyy-mm>/audit.parquet                 # WORM via S3 Object Lock
```

All sensitive objects are client-side encrypted with the tenant DEK before upload; SSE-KMS is layered on top as defense in depth.

## 7. Kafka Topics (per-tenant prefix)

```
tenant.<tid>.scan.requested
tenant.<tid>.garak.raw.report
tenant.<tid>.scan.finished

tenant.<tid>.attack.requested
tenant.<tid>.fuzzyai.raw.trace

tenant.<tid>.eval.requested
tenant.<tid>.promptfoo.raw.result

tenant.<tid>.runtime.event

tenant.<tid>.finding.normalized
tenant.<tid>.finding.scored
tenant.<tid>.finding.created
tenant.<tid>.finding.updated

tenant.<tid>.campaign.started
tenant.<tid>.campaign.finished

tenant.<tid>.audit.event
tenant.<tid>.compliance.status.changed
```

Broker ACLs pin each tenant's SASL principal to its own prefix so cross-tenant reads are impossible at the broker layer, not just at the application layer.
