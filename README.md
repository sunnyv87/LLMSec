# AegisAI — Enterprise AI Security & Red Teaming Platform

> **TechD Cybersecurity** · Multi-tenant SaaS · API-first · Production-shape monorepo.

AegisAI wraps and orchestrates three open-source engines into a unified enterprise AI-security product:

| Engine | Role | Where it lives |
|---|---|---|
| **Garak** (NVIDIA) | LLM vulnerability scanner | `services/scanner/` |
| **FuzzyAI** (CyberArk) | Jailbreak / adversarial fuzzer | `services/attack/` |
| **Promptfoo** | Evaluation / CI regression gate | `services/eval/` |

On top of these engines AegisAI adds: a unified finding schema, a Temporal-driven Red Team Orchestrator, a Normalizer and an explainable Risk Scoring service, a multi-tenant Finding Store with Postgres Row-Level Security, a Compliance Mapping engine, a Runtime Monitor, and an AI Security Copilot.

---

## Repository Layout

```
LLMSec/
├── libs/aegisai-core/              # Shared Python library
│   └── src/aegisai_core/
│       ├── schemas/                #   UnifiedFinding, Asset, Campaign, ...
│       ├── taxonomy/                #   Canonical vulnerability taxonomy + mappings
│       ├── db/                      #   Async SQLAlchemy + RLS helpers
│       ├── bus/                     #   Kafka producer/consumer + topic names
│       ├── storage/                 #   Encrypted S3 client
│       ├── auth/                    #   Tenant context, JWT
│       └── config.py · telemetry.py · logging.py · errors.py
├── services/
│   ├── scanner/                    # Garak wrapper · FastAPI + worker + AegisAI probes
│   ├── attack/                     # FuzzyAI wrapper · FastAPI + worker + strategies
│   ├── eval/                       # Promptfoo wrapper · FastAPI control + Node worker
│   ├── orchestrator/               # Red Team Orchestrator · Temporal workflow
│   ├── normalizer/                 # Per-engine adapters → UnifiedFinding
│   ├── risk_scoring/               # Rule + XGBoost + SHAP
│   ├── finding_store/              # RLS-protected CRUD + Kafka consumer
│   ├── api_gateway/                # Dev-mode aggregator gateway
│   ├── identity/                   # Users, API keys, sessions
│   └── tenant/                     # Tenants, plans, cells
├── migrations/                     # Alembic migrations (multi-tenant + RLS)
├── deploy/
│   ├── docker-compose/             # Local dev stack
│   └── helm/aegisai/               # Kubernetes deployment
├── examples/
│   ├── promptfoo.yaml              # Sample test suite using AegisAI assertions
│   ├── garak_config.yaml           # Sample Garak run config
│   ├── campaign_request.json       # Sample red-team campaign request
│   └── github-action/              # Customer CI/CD integration example
├── docs/                           # Architecture deep-dives
└── .github/workflows/              # CI
```

---

## Quickstart — Local Dev

```bash
# Prereqs: docker, docker compose, uv, node 20+
make bootstrap      # installs uv workspace, builds node worker, pulls images
make up             # brings up postgres, kafka, redis, minio, temporal
make migrate        # runs Alembic migrations (tenants, findings, RLS policies)
make run-scanner    # starts Scanner (Garak wrapper) on :8001
make run-attack     # starts Attack  (FuzzyAI wrapper) on :8002
make run-eval       # starts Eval    (Promptfoo wrapper) on :8003
make run-orch       # starts Orchestrator on :8010 + Temporal worker
make seed           # seeds a sample tenant + asset + scope token

# Launch a red-team campaign end-to-end
curl -X POST http://localhost:8010/v1/campaigns \
  -H "Authorization: Bearer $AEGIS_DEV_TOKEN" \
  -d @examples/campaign_request.json
```

---

## Architecture

See `docs/01-architecture-overview.md` for the full system diagram, tenancy model, cell topology, scale targets, and failure-domain analysis.

Quick summary of the data flow of a red-team campaign:

```
User → API Gateway → Orchestrator → Temporal
                                     ├─ activity run_garak_scan      → Scanner (Garak)
                                     ├─ activity run_fuzzyai_attack  → Attack  (FuzzyAI)
                                     └─ activity run_promptfoo_eval  → Eval    (Promptfoo)

All three → Kafka → Normalizer → Risk Scoring → Finding Store
                                                      ├─ Postgres (RLS)
                                                      ├─ ClickHouse (analytics)
                                                      └─ Integration Gateway → SIEM/SOAR
```

---

## Non-Functional Targets

| Concern | Target |
|---|---|
| Control plane availability | 99.95% monthly |
| Runtime guardrail latency | p50 < 25 ms, p95 < 100 ms |
| Tenants per cell | 500 |
| Findings throughput | 10 M / day / cell |
| Data durability | 11 9s artifacts, PITR 35 days OLTP |
| Compliance | SOC 2 Type II, ISO 27001, ISO 42001, FedRAMP roadmap |
| Tenant isolation | Cryptographic (per-tenant DEKs), logical (RLS), network (NetworkPolicy + Istio) |

---

## License

Proprietary — TechD Cybersecurity. OSS engines (Garak, FuzzyAI, Promptfoo) are consumed under their respective licenses and are not redistributed modified.
