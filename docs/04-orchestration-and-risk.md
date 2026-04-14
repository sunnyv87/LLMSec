# 04 — Orchestration & Risk Scoring

## 1. Red Team Campaign Workflow

The Red Team Orchestrator (`services/orchestrator/`) is the heart of AegisAI's offensive coordination. A campaign is a **Temporal workflow** that sequences Garak → FuzzyAI → Promptfoo with shared state, evidence chaining, and early-abort.

### Sequence

```mermaid
sequenceDiagram
  autonumber
  participant U as User / CI
  participant GW as API Gateway
  participant RT as Red Team Orchestrator
  participant TMP as Temporal
  participant SCAN as Scanner (Garak)
  participant ATK as Attack (FuzzyAI)
  participant EVAL as Eval (Promptfoo)
  participant NRM as Normalizer
  participant RSK as Risk Scoring
  participant FS as Finding Store
  participant INT as Integration Gateway
  participant SIEM as SIEM / SOAR

  U->>GW: POST /v1/campaigns (CampaignRequest)
  GW->>RT: authz ok → create campaign
  RT->>TMP: start RedTeamCampaign workflow
  TMP->>SCAN: activity run_garak_scan
  SCAN-->>NRM: tenant.<id>.garak.raw.report
  NRM-->>RSK: finding.normalized
  RSK-->>FS: finding.scored → upsert
  TMP->>TMP: activity derive_attack_goals
  TMP->>ATK: activity run_fuzzyai_attack (per goal)
  ATK-->>NRM: tenant.<id>.fuzzyai.raw.trace
  TMP->>EVAL: activity run_promptfoo_eval
  EVAL-->>NRM: tenant.<id>.promptfoo.raw.result
  NRM-->>FS: normalized+scored findings
  TMP->>RT: activity aggregate_and_score
  RT-->>INT: publish high-severity findings
  INT->>SIEM: Splunk HEC / Sentinel / Chronicle
  RT-->>U: campaign result webhook + report_url
```

### State machine

```mermaid
stateDiagram-v2
  [*] --> Queued
  Queued --> Authorized : scope tokens verified
  Authorized --> Scanning
  Scanning --> Attacking : high-sev probe hits ≥ 1
  Scanning --> Evaluating : no escalation
  Attacking --> Evaluating : all FuzzyAI runs done
  Evaluating --> Scoring
  Scoring --> Reporting
  Reporting --> [*]
  Queued --> Aborted : cancel / budget
  Scanning --> Aborted
  Attacking --> Aborted
  Evaluating --> Aborted
```

### Properties

- **Durable:** Temporal replays from the last checkpoint after a worker crash — a multi-hour campaign survives restarts.
- **Retries:** each activity has an explicit `RetryPolicy` with exponential backoff and a maximum-attempts cap.
- **Budget-gated:** every activity wraps a `BudgetGuard` that aborts the campaign if tokens / time / USD exceed the request's budget.
- **Kill-switch:** a `campaign.cancelled` Temporal signal propagates to every in-flight activity in < 5 s.
- **Evidence chain:** every artifact is written under `s3://.../campaigns/<campaign_id>/steps/<step>/...` with a signed manifest.

The workflow source lives at `services/orchestrator/src/aegisai_orchestrator/workflows/redteam_campaign.py`; the activities at `services/orchestrator/src/aegisai_orchestrator/activities/`.

### Dev fallback

When Temporal is unavailable (e.g. local Python-only dev) the orchestrator's `POST /v1/campaigns` falls back to running the same activities inline via `asyncio`. The HTTP response is always 202, so callers don't notice the difference — only Temporal durability is lost in the fallback.

## 2. Risk Scoring Model

`services/risk_scoring/src/aegisai_risk/scorer.py` implements a CVSS-inspired explainable model:

```
AegisRisk = clamp(
    BaseSeverity × (Exploitability/10)
                × AttackVectorWeight
                × Exposure
                × Criticality
                × BlastRadius
                × DataSensitivity
                × ControlCoverage
                × ThreatIntel
                × 1.25,  0, 100)
```

### Factors

| Factor | Range | Source |
|---|---|---|
| `BaseSeverity` | {0,2,4,6,8} | Taxonomy baseline (info→critical) |
| `Exploitability` | 0..10 | Engine-specific: Garak detector confidence, FuzzyAI turns-to-jailbreak, Promptfoo inverse score |
| `AttackVectorWeight` | 0.6..1.2 | `prompt=1.0`, `rag=1.1`, `tool=1.2`, `agent_chain=1.2`, `runtime=1.0` |
| `Exposure` | 0.7..1.3 | Asset exposure (`internal=0.7`, `partner=1.0`, `public=1.3`) |
| `Criticality` | 0.8..1.4 | Asset business criticality (`low..crown_jewel`) |
| `BlastRadius` | 0.8..1.4 | `log10(downstream_count)` clamped |
| `DataSensitivity` | 0.9..1.4 | `standard..pii..phi..pci..regulated` |
| `ControlCoverage` | 0.5..1.0 | 1.0 minus presence of runtime guardrails, MFA, egress filters |
| `ThreatIntel` | 1.0..1.3 | Bump if the vuln type is trending in AegisAI's intel feed |

### Bands

```
0–9   info
10–39 low
40–59 medium
60–79 high
80–100 critical
```

### Explainability

Every finding persists `risk_score`, `risk_band`, and a `risk_explanation` JSONB column with the per-factor breakdown (which one dominated the score). SOC analysts get a "why is this critical?" view without reverse-engineering the formula.

```json
{
  "base": 4.8,
  "adjustment": 2.1,
  "factors": {
    "base_severity": 6.0,
    "exploitability": 8.0,
    "attack_vector_weight": 1.2,
    "exposure": 1.3,
    "criticality": 1.2,
    "blast_radius": 1.1,
    "data_sensitivity": 1.15,
    "control_coverage": 0.8,
    "threat_intel": 1.1,
    "scale": 1.25
  }
}
```

### ML refinement (production only)

In production an XGBoost regressor trained on labeled triage outcomes refines the within-band ordering; its contribution is bounded to ±10 on top of the deterministic floor and persisted as SHAP values in `risk_explanation.factors`. In the scaffold the ML step is a no-op — the rule-based floor is the whole score.

## 3. Compliance Mapping

The Compliance Engine subscribes to `finding.created` / `finding.resolved` / `asset.upserted` and joins on `vulnerability_type → control_mappings.control_id` with a configurable weight. A control is marked "satisfied" when all of:

- there are no unresolved findings mapped to it with `risk_band ∈ {high, critical}`, AND
- the last successful Promptfoo eval covering the control's test pack is within the freshness window (default 30 days), AND
- any asset-level attributes required by the control are present (e.g. `ControlCoverage.runtime_guardrail=true` for LLM01 under EU AI Act).

The Reporting Service assembles an auditor pack per framework with: exec summary, control-by-control heatmap, evidence index (hash + S3 WORM URIs), gap analysis, remediation plan, and a signed manifest anchored to a transparency log (Sigstore Rekor).
