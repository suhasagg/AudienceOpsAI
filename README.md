# AudienceOptimizer AI

**Autonomous multi-objective audience optimization with graph-grounded decision intelligence**

A runnable, production-oriented reference implementation for marketing audience planning, inspired by enterprise CDP use cases. Independent project; not an Adobe product or integration. Uses synthetic aggregate segments and supports a Neo4j graph backend, native LangGraph workflow, optional LLM explanation, a deterministic constrained optimizer, approval ledger, REST API and browser dashboard. It never activates real campaigns.

## Architecture

```mermaid
flowchart TD
    A[Marketing brief and objective weights] --> B[Authenticated API]
    B --> C[Load tenant graph snapshot]
    C --> D[GraphRAG retrieval specialist]
    C --> E[Policy specialist]
    D --> F[Join and constrained optimizer]
    E --> F
    F --> G[Recompute metrics and stress test]
    G --> H[Grounded explanation]
    H --> I[Durable plan and audit ledger]
    I --> J{Independent human decision}
    J -->|Approve| K[Simulation export]
    J -->|Reject| L[Rejected plan]
```

```mermaid
erDiagram
    DATASET ||--o{ SEGMENT : HAS_SEGMENT
    SEGMENT }o--o{ SEGMENT : OVERLAPS
    SEGMENT ||--o{ FACT : SUPPORTED_BY
    FACT }o--|| TOPIC : ABOUT
```

## Quickstart

Requires Python 3.11+ (container uses 3.12), or Docker Compose.

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8000. The local demo operator token is `local-operator-please-change`, and the separate approver token is `local-approver-please-change`. Replace demo tokens for any nonlocal deployment. The browser stores tokens only in form fields. The app binds to loopback via Compose.

Without Docker:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
set -a; source .env; set +a
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Default graph storage is a JSON fixture; default orchestration is native LangGraph. `WORKFLOW_BACKEND=direct` explicitly selects a sequential dependency-light workflow with the same specialist functions. For that mode only, install FastAPI, Uvicorn and Pydantic (plus pytest/httpx for tests) if optional packages are unavailable. There is no silent fallback if LangGraph fails. `LLM_MODEL` and `LLM_API_KEY` enable optional OpenAI-compatible narrative generation; no API key is needed for deterministic explanations. Only send data to an approved model provider; aggregate facts and brief text are transmitted when enabled.

### Neo4j mode

```bash
docker compose --profile graph up -d neo4j
# Wait until Neo4j accepts connections, then seed once.
docker compose run --rm app python -m app.seed
# In .env, change GRAPH_BACKEND=json to GRAPH_BACKEND=neo4j.
docker compose up --build -d app
```

The seeder creates constraints and a single demo tenant; it refuses to overwrite an existing demo dataset. The application reads a bounded snapshot in a transaction with parameterized tenant filters. It performs graph expansion in memory over that snapshot. This is not a database-native vector search or unrestricted Cypher agent.

## Core implementation

| Component | Implementation |
|---|---|
| Knowledge graph | Dataset, aggregate Segment, Fact, Topic, overlap edges |
| GraphRAG | Token-matched seeds, breadth-first traversal up to two hops, source IDs and evidence paths; optional grounded LLM generation |
| Orchestration | Native LangGraph StateGraph with parallel research/policy and explicit join |
| Optimization | Bounded exact enumeration of discrete allocations, normalized weighted utility and objective-specific alternatives |
| Governance | Consent exclusion, configurable risk/fatigue/frequency caps, budget cap, tenant-scoped token roles |
| Evaluation | Recompute selected allocation metrics; stress scenarios for response and media cost |
| Human review | Separate creator/approver, durable SQLite transitions and append-only application audit |
| Dashboard | Responsive HTML/CSS/JS with brief controls, allocation, evidence, alternatives, review/export |
| API | FastAPI with idempotency, concurrent work bound, input validation, health and OpenAPI |
| Delivery | Docker Compose, seed fixture, CI, tests and example JSON |

### How the optimizer works

1. Reject segments without verified consent or exceeding request risk/fatigue ceilings.
2. Enumerate integer budget allocations within per-segment caps; unused budget is permitted.
3. Estimate impressions as `1000 * spend / CPM`; estimate reach as `size * (1 - exp(-impressions/size))`.
4. Reject allocations above the per-segment modeled frequency cap. Adjust combined reach using overlap edges and clamp to at least the maximum individual reach. Conversions are modeled from reach, CVR, fatigue and overlap discount.
5. Reject plans below minimum modeled reach. Normalize conversions, reach and efficiency by their feasible maxima, combine with a safety utility, and choose the weighted maximum with deterministic tie-breaks.
6. Return distinct alternatives optimized for conversion, reach, efficiency and risk. This is not a complete Pareto frontier. The selected allocation is exact for the stated discrete model when the bounded search completes. If enumeration exceeds 100,000 candidates, fail rather than claiming a partial result is optimal.
7. Recompute the selected plan metrics and report stress scenarios. Stress failures are informational; baseline validity is mandatory. Store the snapshot hash and plan. Do not execute live actions.

Natural-language intent affects evidence retrieval and optional narrative, not the numeric objective weights or constraints; enter those explicitly. The policy and retrieval specialists operate in parallel; optimizer uses graph overlap edges from the shared snapshot, not LLM-generated numerical values. No automatic relaxation of consent or hard constraints.

## REST API

OpenAPI: `/openapi.json` (Swagger UI disabled by strict local CSP).

```bash
curl -s http://localhost:8000/v1/plans \
  -H 'Authorization: Bearer local-operator-please-change' \
  -H 'Idempotency-Key: example-001' -H 'Content-Type: application/json' \
  -d '{"query":"Optimize conversion and reach with consent","budget":1000,"unit":100,"weights":{"conversion":0.45,"reach":0.30,"efficiency":0.15,"safety":0.10}}'
```

Copy the returned plan ID into `PLAN_ID`:

```bash
curl -s "http://localhost:8000/v1/plans/$PLAN_ID" \
  -H 'Authorization: Bearer local-operator-please-change'
curl -s -X POST "http://localhost:8000/v1/plans/$PLAN_ID/decision" \
  -H 'Authorization: Bearer local-approver-please-change' \
  -H 'Content-Type: application/json' \
  -d '{"approve":true,"reason":"Reviewed simulated allocation and constraints"}'
curl -s "http://localhost:8000/v1/plans/$PLAN_ID/export" \
  -H 'Authorization: Bearer local-operator-please-change'
```

Same idempotency key and request returns the same plan within the tenant; different request returns conflict. Concurrent duplicate requests may repeat computation but only one plan is committed. Plan decisions are atomic and final. Export returns a simulation payload and never activates media.


## Deployment boundaries

See [production readiness and threat model](docs/production-readiness.md). The project is a bounded reference service, not certified production infrastructure. No actual Adobe Experience Platform connector, real attribution model, real-time profile stream, live activation, automatic ongoing learning, full Pareto frontier, vector similarity search or independent model-evaluation service is included. The LLM is narrative-only and labeled unverified. Integrate those capabilities as appropriate using authorized aggregate data and deployment-specific controls.

## References

- [LangGraph StateGraph API](https://reference.langchain.com/python/langgraph/graph/state/StateGraph)
- [Neo4j Python driver query manual](https://neo4j.com/docs/python-manual/current/query-simple/)

## Google Ads engineering — repository-specific visual design gallery

Audience allocation operations and review. The current README describes the audience optimizer, not a completed observability/RCA engine. This proposed Google Ads adaptation follows its actual optimization scope. The ten diagrams below are independent conceptual proposals; they do not claim Google integration, deployment, measured results or affiliation.

### 01. Operational planning flow

![AudienceOpsAI: Operational planning flow](docs/graphics/google-ads/01-system-architecture.svg)

**Concept and architecture.** Track plan versions and review outcomes instead of claiming automated incident remediation.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Audience brief; Tenant snapshot; Candidate plan; Stress test; Independent approval.

### 02. Plan dependency graph

![AudienceOpsAI: Plan dependency graph](docs/graphics/google-ads/02-knowledge-graph.svg)

**Concept and architecture.** Version segment definitions, shared reach assumptions and objective weights together.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or feedback. Components: Allocation plan; Segment; Overlap edge; Evidence; Objective; Consent policy.

### 03. Plan execution boundary

![AudienceOpsAI: Plan execution boundary](docs/graphics/google-ads/03-agent-workflow.svg)

**Concept and architecture.** Only the optimizer determines the plan; the reviewer approves analysis, not Ads activation.

**How to read it.** Branches are independent inputs or analyses that converge for a checked result. Components: Planning request; Graph specialist; Policy specialist; Optimizer; Audit reviewer.

### 04. Operational status lifecycle

![AudienceOpsAI: Operational status lifecycle](docs/graphics/google-ads/04-data-pipeline.svg)

**Concept and architecture.** Track terminal decisions and idempotent audit updates; do not label approvals as campaign launches.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Requested; Validated; Optimized; Pending review; Approved or rejected.

### 05. Stress-test review matrix

![AudienceOpsAI: Stress-test review matrix](docs/graphics/google-ads/05-governance.svg)

**Concept and architecture.** Operators use explicit checks to reject infeasible plans.

**How to read it.** Compare separate evaluation or decision dimensions; cells are not measurements. Components: Budget conservation; Overlap uncertainty; Fatigue ceiling; Consent eligibility; Objective replay; Approval status.

### 06. Evidence freshness inputs

![AudienceOpsAI: Evidence freshness inputs](docs/graphics/google-ads/06-evaluation.svg)

**Concept and architecture.** Proposed aggregate mapping supplies evidence; stale or mismatched snapshots should be rejected.

**How to read it.** Sources are separated from mapping and analysis outputs. Components: Ads aggregate metrics; GA4 aggregate outcomes; Approved segment features; Pinned revision; Eligibility filter; Plan validation.

### 07. Failed plan diagnosis

![AudienceOpsAI: Failed plan diagnosis](docs/graphics/google-ads/07-use-case.svg)

**Concept and architecture.** Categorize validation failures; this is plan diagnosis, not measured advertising outage RCA.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or feedback. Components: Rejected plan; Budget violation; Consent denial; Missing evidence; Constraint conflict; Review record.

### 08. Human review workflow

![AudienceOpsAI: Human review workflow](docs/graphics/google-ads/08-cloud-deployment.svg)

**Concept and architecture.** Independent role and revision checks prevent approving a superseded plan.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Plan digest; Check reviewer role; Check revision; Record decision; Export simulation.

### 09. Example allocation failure

![AudienceOpsAI: Example allocation failure](docs/graphics/google-ads/09-domain-controls.svg)

**Concept and architecture.** The synthetic scenario illustrates feasible-plan validation, not live campaign performance.

**How to read it.** Branches are independent inputs or analyses that converge for a checked result. Components: Candidate audience mix; Shared reach exceeds assumption; Fatigue limit exceeded; Reject or recompute.

### 10. Operational test plan

![AudienceOpsAI: Operational test plan](docs/graphics/google-ads/10-domain-validation.svg)

**Concept and architecture.** These tests concern planning operations; no observability deployment or measured SLO is claimed.

**How to read it.** Compare separate evaluation or decision dimensions; cells are not measurements. Components: Duplicate request; Infeasible budget; Policy denial; Stale revision; Approval conflict; Audit replay.
