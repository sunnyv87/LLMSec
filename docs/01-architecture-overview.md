# 01 — System Architecture Overview

## 1. Thesis

AegisAI does **not** re-implement LLM scanning, fuzzing, or evaluation. It is the enterprise orchestration, normalization, multi-tenancy, compliance, and SOC product that wraps three best-of-breed OSS engines:

| Engine | Role | Wrapped in |
|---|---|---|
| **Garak** (NVIDIA) | LLM vulnerability scanner | `services/scanner/` |
| **FuzzyAI** (CyberArk) | Jailbreak / adversarial fuzzer | `services/attack/` |
| **Promptfoo** | Evaluation / CI regression gate | `services/eval/` |

On top of these engines AegisAI adds: a unified finding schema, a Temporal-driven Red Team Orchestrator, a Normalizer and an explainable Risk Scoring service, a multi-tenant Finding Store with Postgres RLS, a Compliance Mapping engine, a Runtime Monitor, and an AI Security Copilot.

## 2. Design Principles

1. **Reuse, don't reinvent.** Wrapper services, never forks.
2. **API-first, contract-first.** OpenAPI 3.1 external, gRPC + protobuf internal, GraphQL BFF for the web.
3. **Event-driven core, synchronous edges.** Kafka is the spine; Temporal is the conductor; REST is only for human-scale CRUD.
4. **Multi-tenant by construction.** `tenant_id` is a first-class dimension on every row, event, metric, log line, KMS key, Kafka topic, cache key.
5. **Zero-trust mesh.** mTLS + SPIFFE between services. Every call is authenticated and authorized via a central PDP.
6. **Defense in depth.** Per-tenant DEK under platform KEK in KMS/HSM. Prompts/responses are tokenized at the edge.
7. **Cellular scale.** Partitioned into 500-tenant cells. Cells are the blast-radius and regional deployment unit.
8. **Safety rails around a dangerous product.** Every attack needs a signed scope token, egress allow-list, budget cap, gVisor sandbox, and a platform-wide kill-switch.
9. **Polyglot persistence, single-writer per dataset.** PG for OLTP, CH for analytics, Neo4j for graph, Milvus for vectors, S3 for artifacts.
10. **Open where possible, proprietary where it matters.** Engines are OSS. The orchestrator, normalizer, risk engine, copilot, compliance mapper, and SOC glue are AegisAI IP.

## 3. System Diagram

```mermaid
flowchart TB
  subgraph Clients["Clients & Integrations"]
    WEB[Web Console]
    CLI[CLI]
    SDK[SDKs]
    CICD[CI/CD Plugins]
    SIEM[SIEM / SOAR]
  end

  subgraph Edge["Edge"]
    CDN[CDN + WAF]
    GW[API Gateway]
  end

  subgraph Control["AegisAI Control Plane (per Cell)"]
    subgraph Access
      IDP[Identity]
      TEN[Tenant]
      AZ[AuthZ OPA+Cedar]
      SEC[Secrets Broker Vault]
    end
    subgraph Custom
      DISC[Discovery]
      REPO[Asset Registry]
      RTORC[Red Team Orchestrator Temporal]
      RUNT[Runtime Monitor]
      RPRX[Runtime Proxy Rust]
      COMP[Compliance Engine]
      COPI[Copilot]
    end
    subgraph OSS["OSS Engine Wrappers"]
      GARAK[Scanner  Garak]
      FUZZ[Attack FuzzyAI]
      PFOO[Eval Promptfoo]
    end
    subgraph Platform["Shared Platform"]
      NORM[Normalizer]
      RISK[Risk Scoring]
      FIND[Finding Store]
      POL[Policy]
      NOTIF[Notification]
      REPORT[Reporting]
      AUDIT[Audit]
      INTEG[Integration Gateway]
      LLMGW[LLM Gateway]
    end
  end

  subgraph Data["Data Plane per Cell"]
    PG[(PostgreSQL RLS)]
    CH[(ClickHouse)]
    S3[(S3)]
    REDIS[(Redis)]
    NEO[(Neo4j)]
    MIL[(Milvus)]
    KAFKA[[Kafka]]
  end

  subgraph Ext["Customer Plane"]
    CLLM[Customer LLM APIs]
    CRAG[Customer RAG / Vector DBs]
    CAG[Customer Agent Frameworks]
  end

  Clients --> CDN --> GW
  SIEM <--> INTEG
  GW --> Access & Custom & OSS & Platform

  RTORC --> GARAK & FUZZ & PFOO
  GARAK --> CLLM
  FUZZ --> CLLM & CAG
  PFOO --> CLLM
  DISC --> CRAG

  GARAK & FUZZ & PFOO --> KAFKA
  RUNT --> RPRX --> CLLM
  RUNT --> KAFKA
  KAFKA --> NORM --> RISK --> FIND
  FIND --> PG & CH
  FIND --> INTEG --> SIEM
  COMP --> FIND
  COPI --> FIND & REPO & LLMGW
  REPO --> NEO
  GARAK & FUZZ & PFOO --> S3
```

## 4. Tenancy Model

Hybrid silo/pool with three tiers:

| Tier | Compute | Storage | Typical use |
|---|---|---|---|
| **Shared (Standard)** | Pooled k8s namespaces | Pooled Postgres with RLS, per-tenant CH database, per-tenant S3 prefix | SMB, default |
| **Dedicated (Enterprise)** | Dedicated node pool | Dedicated PG schema, dedicated CH DB | Regulated industries |
| **Private Cell (Sovereign / On-Prem)** | Dedicated k8s cluster | Dedicated DB clusters | Gov, FSI, EU AI Act strict, air-gapped |

Common to all tiers:
- `tenant_id` stamped on every row / event / metric / log.
- Per-tenant DEK wrapping sensitive data; KEK in KMS/HSM.
- Per-tenant Kafka topic prefix with SASL/SCRAM ACLs.
- Per-tenant rate limits and quotas at API gateway and every control plane.

## 5. Cell Topology

- Each **cell** is a full stack: k8s + PG + CH + Redis + Kafka + OpenSearch + Neo4j + Milvus + S3 bucket.
- At 500 tenants/cell, losing a cell impacts ≤ 0.025% of customers (10k tenants). Target 5 cells at GA.
- Data residency: tenant pinned to cell at creation, never migrates.
- On-prem: ships as a single-cell Helm chart (`deploy/helm/aegisai`) with all images mirrored to a signed OCI registry.

## 6. Tech Stack

| Layer | Choice |
|---|---|
| Languages | Python 3.12 (FastAPI) for services, TypeScript for the Promptfoo worker + web, Rust for the runtime guardrail hot path |
| Service mesh | Istio + SPIRE (SPIFFE identities) |
| Workflows | Temporal |
| Event bus | Kafka (MSK/Confluent), Schema Registry |
| OLTP | PostgreSQL 16 + RLS + pg_partman + pgvector |
| Analytics | ClickHouse |
| Object store | S3 + Apache Iceberg |
| Cache / queue | Redis Cluster |
| Search | OpenSearch |
| Graph | Neo4j |
| Vector | Milvus + pgvector |
| Observability | OTel + Prometheus + Grafana + Loki + Tempo |
| Security | Vault, OPA + Cedar, SPIRE, Falco, Kyverno, Sigstore cosign |
| CI/CD | GitHub Actions + Argo CD + Helm |

## 7. Scale Targets (GA)

| Dimension | Target |
|---|---|
| Tenants | 2,000 → 10,000 headroom |
| Concurrent runtime streams | 50,000 |
| Inspected prompts/sec | 200,000 aggregate |
| Findings stored | 1 B total, 10 M/day |
| Attack runs/day | 100,000 |
| Runtime guardrail latency | p50 < 25 ms, p95 < 100 ms |

## 8. Failure Domains

| Failure | Containment | Recovery |
|---|---|---|
| Single pod crash | k8s restart | Auto < 10 s |
| AZ loss | Multi-AZ, Kafka MinISR=2 | Auto < 1 min |
| Cell loss | Tenants pinned; other cells unaffected | DR cell failover; RTO 15 min |
| Region loss | Global router reroutes | RTO 1 h, RPO 5 min |
| Upstream LLM outage | LLM Gateway circuit-breaks + fallback | Seconds |
| Malicious worker sandbox escape | gVisor + egress allow-list + kill-switch | Platform-wide halt < 5 s |
| OSS engine upstream CVE | Pinned SHAs + signed images | < 4 h hotfix lane |
