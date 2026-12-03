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

### Adaptation strategy for the current repository

Current README describes an audience optimization implementation, not an operational incident-observability system. Reuse its deterministic graph/policy/optimizer and approval ledger. Add plan status, evidence freshness and validation diagnostics as Google Ads planning extensions without falsely claiming root-cause analysis.

Google integration references: [Google Ads reporting](https://developers.google.com/google-ads/api/docs/reporting/uireports) · [GA4 Data API](https://developers.google.com/analytics/devguides/reporting/data/v1) · [Merchant API](https://developers.google.com/merchant/api/guides/products/overview). These are proposed adapter contracts; live data access and field compatibility must be validated separately.

### 01. Operational planning flow

![AudienceOpsAI: Operational planning flow](docs/graphics/google-ads/01-system-architecture.svg)

**Concept and architecture.** Track plan versions and review outcomes instead of claiming automated incident remediation.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Audience brief; Tenant snapshot; Candidate plan; Stress test; Independent approval.

**Step-by-step workflow:** Receive audience brief and objective weights, pin tenant graph snapshot, optimize candidate allocations, replay metrics and send for independent review.

**How to adapt the current repository:** Reuse existing planning workflow, optimizer and audit ledger; add proposed Google account/campaign context to typed plan input.

**Outputs, failure handling and validation:** Return plan ID, revision, feasibility and review state; reject unauthorized or infeasible requests.

### 02. Plan dependency graph

![AudienceOpsAI: Plan dependency graph](docs/graphics/google-ads/02-knowledge-graph.svg)

**Concept and architecture.** Version segment definitions, shared reach assumptions and objective weights together.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or feedback. Components: Allocation plan; Segment; Overlap edge; Evidence; Objective; Consent policy.

**Step-by-step workflow:** Link plan to segments, overlap constraints, objective weights, evidence and consent policies. Version all dependencies together so a later review can reproduce the plan.

**How to adapt the current repository:** Reuse current segment/evidence graph schema; add proposed campaign references and explicit plan-to-source provenance links.

**Outputs, failure handling and validation:** Reject stale revision and missing constraints; verify no cross-tenant edges.

### 03. Plan execution boundary

![AudienceOpsAI: Plan execution boundary](docs/graphics/google-ads/03-agent-workflow.svg)

**Concept and architecture.** Only the optimizer determines the plan; the reviewer approves analysis, not Ads activation.

**How to read it.** Branches are independent inputs or analyses that converge for a checked result. Components: Planning request; Graph specialist; Policy specialist; Optimizer; Audit reviewer.

**Step-by-step workflow:** Run graph retrieval and policy specialist in parallel, join permitted segments, compute deterministic optimizer output and review stress-test results.

**How to adapt the current repository:** Reuse existing LangGraph specialist topology and fixed objective calculation; extend input contract with normalized Google aggregates.

**Outputs, failure handling and validation:** Test missing branch and denied policy; LLM explanation cannot modify plan numbers.

### 04. Operational status lifecycle

![AudienceOpsAI: Operational status lifecycle](docs/graphics/google-ads/04-data-pipeline.svg)

**Concept and architecture.** Track terminal decisions and idempotent audit updates; do not label approvals as campaign launches.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Requested; Validated; Optimized; Pending review; Approved or rejected.

**Step-by-step workflow:** Track requested, validated, optimized, pending and approved/rejected states. Record each transition and guard against duplicate or invalid review operations.

**How to adapt the current repository:** Reuse durable plan ledger and idempotency, add explicit operational status/reporting view as a proposed UI enhancement.

**Outputs, failure handling and validation:** Test repeated submission, invalid transition and conflicting reviewer; approval means simulation export only.

### 05. Stress-test review matrix

![AudienceOpsAI: Stress-test review matrix](docs/graphics/google-ads/05-governance.svg)

**Concept and architecture.** Operators use explicit checks to reject infeasible plans.

**How to read it.** Compare separate evaluation or decision dimensions; cells are not measurements. Components: Budget conservation; Overlap uncertainty; Fatigue ceiling; Consent eligibility; Objective replay; Approval status.

**Step-by-step workflow:** Replay plan under overlap uncertainty, response/fatigue bounds and budget constraints. Review feasibility and objective changes before approval.

**How to adapt the current repository:** Reuse existing scenario evaluator and deterministic stress tests; attach Google aggregate source dates and parameter assumptions to each run.

**Outputs, failure handling and validation:** Reject constraint violations and show fragility rather than claim realized ROAS improvement.

### 06. Evidence freshness inputs

![AudienceOpsAI: Evidence freshness inputs](docs/graphics/google-ads/06-evaluation.svg)

**Concept and architecture.** Proposed aggregate mapping supplies evidence; stale or mismatched snapshots should be rejected.

**How to read it.** Sources are separated from mapping and analysis outputs. Components: Ads aggregate metrics; GA4 aggregate outcomes; Approved segment features; Pinned revision; Eligibility filter; Plan validation.

**Step-by-step workflow:** Read permitted Ads spend/conversion aggregates, GA4 outcomes and approved segment features. Normalize dates, currency and source definitions; pin a validated revision.

**How to adapt the current repository:** Add read-only adapter and staging contract before graph import. Do not infer membership from platform audience counts.

**Outputs, failure handling and validation:** Test stale features, partial reports and missing mapping; do not approve plans with inconsistent data grain.

### 07. Failed plan diagnosis

![AudienceOpsAI: Failed plan diagnosis](docs/graphics/google-ads/07-use-case.svg)

**Concept and architecture.** Categorize validation failures; this is plan diagnosis, not measured advertising outage RCA.

**How to read it.** Nodes are domain components; arrows identify proposed dependencies or feedback. Components: Rejected plan; Budget violation; Consent denial; Missing evidence; Constraint conflict; Review record.

**Step-by-step workflow:** For failed plan classify budget, consent, evidence, constraint or revision error. Retain typed failure cause and affected input reference; recommend correction.

**How to adapt the current repository:** Extend current validation result and audit metadata with operational diagnostics, not an outage RCA graph.

**Outputs, failure handling and validation:** Test multiple simultaneous violations and unknown evidence; return no feasible plan if unresolved.

### 08. Human review workflow

![AudienceOpsAI: Human review workflow](docs/graphics/google-ads/08-cloud-deployment.svg)

**Concept and architecture.** Independent role and revision checks prevent approving a superseded plan.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Plan digest; Check reviewer role; Check revision; Record decision; Export simulation.

**Step-by-step workflow:** Review exact plan digest, current graph revision and role; bind approval to validated simulation payload and record decision atomically.

**How to adapt the current repository:** Reuse independent approval ledger and export boundary; proposed Ads plan metadata stays read-only.

**Outputs, failure handling and validation:** Test self-approval, stale snapshot and duplicated decision; no campaign mutation path.

### 09. Example allocation failure

![AudienceOpsAI: Example allocation failure](docs/graphics/google-ads/09-domain-controls.svg)

**Concept and architecture.** The synthetic scenario illustrates feasible-plan validation, not live campaign performance.

**How to read it.** Branches are independent inputs or analyses that converge for a checked result. Components: Candidate audience mix; Shared reach exceeds assumption; Fatigue limit exceeded; Reject or recompute.

**Step-by-step workflow:** For synthetic audience mix, find shared reach and fatigue risk; recompute under constraints or reject if no candidate is feasible.

**How to adapt the current repository:** Reuse existing optimizer and policy logic; add explicit error explanation using verified overlap evidence.

**Outputs, failure handling and validation:** Check no double-counted shared reach and no relaxed consent/budget; present why plan failed.

### 10. Operational test plan

![AudienceOpsAI: Operational test plan](docs/graphics/google-ads/10-domain-validation.svg)

**Concept and architecture.** These tests concern planning operations; no observability deployment or measured SLO is claimed.

**How to read it.** Compare separate evaluation or decision dimensions; cells are not measurements. Components: Duplicate request; Infeasible budget; Policy denial; Stale revision; Approval conflict; Audit replay.

**Step-by-step workflow:** Build fixtures for infeasible budgets, denied consent, stale revision, duplicate request and approval conflict; replay results against audit ledger.

**How to adapt the current repository:** Extend existing tests with mocked Google report input and failure classification; distinguish planning operations from service observability.

**Outputs, failure handling and validation:** Measure constraint satisfaction, deterministic replay and audit integrity; no live Ads operational SLA claimed.

## Meta / Facebook engineering — repository-specific visual gallery

**Audience planning operations and Meta ad-set diagnostics.** Current README documents audience optimizer rather than an incident-RCA engine. Reuse graph, policy, deterministic plan scoring, evaluation and review; extend with plan operations, status and explicit rejection reasons.

Independent proposed adaptations; no live Meta integration, official affiliation, internal architecture or measured outcomes claimed. Validate API version, app review, permissions and platform terms before implementing.

### 01. Operational planning intake

![AudienceOpsAI: Operational planning intake](docs/graphics/meta-facebook/01-operational-planning-intake.svg)

**Concept and step-by-step workflow:** Validate scope, budget and objective inputs, run deterministic allocation and evaluate plan against approved evidence before enqueueing review.

**Diagram reading guide:** Meta planning brief → Pin segment revision → Candidate allocations → Stress test → Review queue. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse existing planner/optimizer and approval ledger; add Meta account/ad-set reference and reporting revision to typed plan.

**Expected outputs, failure handling and validation:** Reject invalid budget and unknown cohort; no campaign is changed.

### 02. Plan dependency and evidence graph

![AudienceOpsAI: Plan dependency and evidence graph](docs/graphics/meta-facebook/02-plan-dependency-and-evidence-graph.svg)

**Concept and step-by-step workflow:** Track all sources and constraints on which a plan depends; pin graph revision and identify what must be recomputed after source changes.

**Diagram reading guide:** Allocation plan → Ad-set references; Allocation plan → Cohort overlap; Allocation plan → Metric snapshot; Allocation plan → Policy evidence; Allocation plan → Reviewer decision. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend current graph/ledger contracts with Meta source provenance and explicit freshness dates.

**Expected outputs, failure handling and validation:** Stale evidence invalidates review; no private membership data assumed.

### 03. Operational exception triage

![AudienceOpsAI: Operational exception triage](docs/graphics/meta-facebook/03-operational-exception-triage.svg)

**Concept and step-by-step workflow:** Classify each failed hard constraint independently, collect source references and return explainable remediation of inputs or abstain.

**Diagram reading guide:** Rejected plan → Spend violation; Rejected plan → Consent violation; Rejected plan → Missing overlap evidence; Spend violation → Typed diagnosis; Consent violation → Typed diagnosis; Missing overlap evidence → Typed diagnosis. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Extend existing policy and evaluator results with structured reason codes; not a service outage RCA workflow.

**Expected outputs, failure handling and validation:** No relaxation of consent or budget; test multiple simultaneous failures.

### 04. Plan status and replay

![AudienceOpsAI: Plan status and replay](docs/graphics/meta-facebook/04-plan-status-and-replay.svg)

**Concept and step-by-step workflow:** Record legal state transitions and replay exact numerical inputs after restart; preserve idempotent review decision and simulation export.

**Diagram reading guide:** Requested → Validated → Optimized → Pending review → Terminal decision. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse durable approval ledger; add proposed plan operations view and account-scoped status endpoint.

**Expected outputs, failure handling and validation:** Duplicate review and stale revision rejected; approved does not mean activated.

### 05. Meta report freshness gate

![AudienceOpsAI: Meta report freshness gate](docs/graphics/meta-facebook/05-meta-report-freshness-gate.svg)

**Concept and step-by-step workflow:** Read allowed aggregate reports and normalize currency, attribution settings, action types and breakdowns before scoring.

**Diagram reading guide:** Ad-set Insights → Validate account and dates → Check action definitions → Pin approved features → Plan eligibility. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Implement separate read-only Meta importer and staged feature contract ahead of existing graph import.

**Expected outputs, failure handling and validation:** Reject partial or incompatible reports; don't infer overlap from reach totals.

### 06. Operational constraint matrix

![AudienceOpsAI: Operational constraint matrix](docs/graphics/meta-facebook/06-operational-constraint-matrix.svg)

**Concept and step-by-step workflow:** Check plan feasibility, then perturb explicit fatigue/response assumptions and verify score replay. Escalate fragile plans.

**Diagram reading guide:** Independent dimensions: Budget conservation; Frequency limit; Overlap uncertainty; Consent purpose; Source freshness; Independent review. No measured values are implied.

**How to adapt the current repository:** Reuse existing deterministic stress-test evaluator; add Meta placement scenario labels and reasoned operations view.

**Expected outputs, failure handling and validation:** Return no feasible plan if needed; no realized ROAS claim.

### 07. Human review integrity

![AudienceOpsAI: Human review integrity](docs/graphics/meta-facebook/07-human-review-integrity.svg)

**Concept and step-by-step workflow:** Bind reviewer to exact plan and source revision, revalidate role and policy, record decision atomically before manual export.

**Diagram reading guide:** Plan digest → Current revision; Reviewer identity → Role policy; Current revision → Decision record; Role policy → Decision record; Decision record → Manual export. Arrows indicate proposed processing or dependency relationships, not proof of causality.

**How to adapt the current repository:** Reuse independent review and audit ledger; Meta references stay read-only.

**Expected outputs, failure handling and validation:** Self-approval, changed payload and replay fail; no Ads mutation.

### 08. Plan operations validation

![AudienceOpsAI: Plan operations validation](docs/graphics/meta-facebook/08-plan-operations-validation.svg)

**Concept and step-by-step workflow:** Use synthetic plans and mock Meta reports; test failure classification and operational transition integrity separately from objective accuracy.

**Diagram reading guide:** Independent dimensions: Duplicate request; Invalid transition; Expired report; Infeasible plan; Approval conflict; Audit replay. No measured values are implied.

**How to adapt the current repository:** Extend current optimizer tests; distinguish planning diagnostics from incident observability.

**Expected outputs, failure handling and validation:** No measured Meta operational SLA or live execution claim.

Official references: [Meta Marketing API](https://developers.facebook.com/docs/marketing-api/) · [Graph API](https://developers.facebook.com/docs/graph-api/overview/) · [WhatsApp Business Platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview).

## Microsoft / Azure engineering — repository-specific visual gallery

**Microsoft Advertising audience-plan operations.** Current README documents audience optimization, not a deployed outage/RCA system. Reuse deterministic optimizer, policy checks, stress tests and review ledger; add operational planning status and source diagnostics.

Independent proposed adaptations; no claim of live Microsoft integration, internal architecture, certification or measured results.

### 01. Audience plan operational intake

![AudienceOpsAI: Audience plan operational intake](docs/graphics/microsoft-azure/01-audience-plan-operational-intake.svg)

**Concept and step-by-step workflow:** Validate the planning request, resolve source account and campaign references, pin allowed segment features and run deterministic optimizer. Enqueue only evaluated proposals.

**Diagram reading guide:** Planning brief → Resolve account and ad group; Resolve account and ad group → Pin segment inputs; Pin segment inputs → Generate feasible plan; Generate feasible plan → Review queue. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse current plan workflow and approval ledger; extend typed plan inputs with Microsoft Advertising resource IDs and Customer Insights business-unit scope.

**Expected outputs, failure handling and validation:** Reject unknown scope, invalid budget or stale inputs; no campaign activation.

### 02. Report freshness and version gate

![AudienceOpsAI: Report freshness and version gate](docs/graphics/microsoft-azure/02-report-freshness-and-version-gate.svg)

**Concept and step-by-step workflow:** Retrieve permitted report, verify date range and compatible goal columns, check freshness and stage a versioned feature snapshot before scoring.

**Diagram reading guide:** Reporting request → Completed report; Completed report → Validate columns and period; Validate columns and period → Feature snapshot; Feature snapshot → Plan eligibility. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Add proposed read-only Microsoft Reporting adapter; retain existing graph revision import and explicit segment mapping.

**Expected outputs, failure handling and validation:** Partial report or changed conversion definition blocks evaluation; no guessed missing reach.

### 03. Plan diagnostic branch

![AudienceOpsAI: Plan diagnostic branch](docs/graphics/microsoft-azure/03-plan-diagnostic-branch.svg)

**Concept and step-by-step workflow:** Classify each failed hard constraint independently, attach relevant source and reason code, propose input correction or return no feasible plan.

**Diagram reading guide:** Rejected plan → Budget exception; Rejected plan → Consent exception; Rejected plan → Evidence exception; Budget exception → Typed diagnosis; Consent exception → Typed diagnosis; Evidence exception → Typed diagnosis. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Extend existing evaluator/policy result contract with typed diagnostics and source refs; do not rename this as incident root-cause analysis.

**Expected outputs, failure handling and validation:** Multiple violations preserved; never relax consent or cap to obtain plan.

### 04. Operational revision graph

![AudienceOpsAI: Operational revision graph](docs/graphics/microsoft-azure/04-operational-revision-graph.svg)

**Concept and step-by-step workflow:** Bind plan digest to the exact campaign context, overlap evidence and policy revision; inspect whether inputs changed before independent review.

**Diagram reading guide:** Plan digest → Ad group metadata; Plan digest → Overlap evidence; Plan digest → Policy revision; Ad group metadata → Independent decision; Overlap evidence → Independent decision; Policy revision → Independent decision. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse existing review and audit models; add Microsoft source revision and explicit stale-plan status.

**Expected outputs, failure handling and validation:** Any changed dependency requires recomputation and review; no automatic write.

### 05. Lifecycle of a reviewed allocation

![AudienceOpsAI: Lifecycle of a reviewed allocation](docs/graphics/microsoft-azure/05-lifecycle-of-a-reviewed-allocation.svg)

**Concept and step-by-step workflow:** Record legal transitions with immutable input revision and idempotent decisions. Approved disposition permits only simulation/manual export.

**Diagram reading guide:** Requested → Validated; Validated → Optimized; Optimized → Pending review; Pending review → Terminal disposition. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse approval ledger and status endpoints; add proposed operations dashboard and source freshness counters.

**Expected outputs, failure handling and validation:** Test duplicate submission and conflicting approval; status does not imply ad delivery.

### 06. Operations regression checks

![AudienceOpsAI: Operations regression checks](docs/graphics/microsoft-azure/06-operations-regression-checks.svg)

**Concept and step-by-step workflow:** Run fixtures for freshness, failure classification and legal transitions independently of objective score; replay plan from stored inputs.

**Diagram reading guide:** Synthetic plan → Stale source; Synthetic plan → Infeasible constraints; Synthetic plan → Approval conflict; Stale source → Audit replay; Infeasible constraints → Audit replay; Approval conflict → Audit replay. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Extend existing optimizer tests with Microsoft report mocks and business-unit permissions.

**Expected outputs, failure handling and validation:** No deployed Microsoft Ads operations or SLA claim; verify fail-closed behavior.

References: [Microsoft Advertising report types](https://learn.microsoft.com/en-us/advertising/guides/report-types) · [Customer Insights](https://learn.microsoft.com/en-us/dynamics365/customer-insights/) · [Microsoft Graph](https://learn.microsoft.com/en-us/graph/overview).

## Netflix engineering — repository-specific visual gallery

**Streaming ad plan operations and evidence freshness.** The repository currently documents AudienceOptimizer AI, not a deployed outage-RCA engine. Extend its deterministic solver, policy and review ledger with operational diagnostics for fictional streaming inventory.

Independent proposed adaptations inspired by public engineering writing; no private Netflix access, deployed integration, certification or measured results. Examples use fictional or appropriately licensed data.

### 01. Inventory plan intake

![AudienceOpsAI: Inventory plan intake](docs/graphics/netflix/01-inventory-plan-intake.svg)

**Concept and step-by-step architecture:** Validate requested planning window, market and slot units before loading a versioned inventory snapshot. Run existing solver and store only evaluated proposals.

**Diagram reading guide:** Request → Market and slot scope; Market and slot scope → Pin inventory features; Pin inventory features → Optimization; Optimization → Review queue. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend current plan schema with fictional ad-break IDs, inventory revision and deadline; preserve graph retrieval and approval ledger.

**Expected outputs, failure handling and validation:** Duplicate requests idempotent; reject missing scope and invalid inventory.

### 02. Delivery event freshness gate

![AudienceOpsAI: Delivery event freshness gate](docs/graphics/netflix/02-delivery-event-freshness-gate.svg)

**Concept and step-by-step architecture:** Assess late and missing events, align impression and ad-start definitions, then determine whether aggregate features are fresh enough for planning. Avoid treating missing telemetry as zero delivery.

**Diagram reading guide:** Synthetic event batch → Window completeness; Window completeness → Metric definition; Metric definition → Freshness threshold; Freshness threshold → Plan eligibility. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Add versioned aggregate adapter and typed source-quality checks before current graph import; pin event window and metric version.

**Expected outputs, failure handling and validation:** Incomplete windows block plan; test late batch and changed denominator.

### 03. Infeasible streaming allocation diagnosis

![AudienceOpsAI: Infeasible streaming allocation diagnosis](docs/graphics/netflix/03-infeasible-streaming-allocation-diagnosis.svg)

**Concept and step-by-step architecture:** Evaluate every failed constraint independently, join reason codes and source references, recommend corrected inputs rather than silently relax policy.

**Diagram reading guide:** Rejected plan → Ad-load cap failure; Rejected plan → Inventory shortfall; Rejected plan → Missing overlap; Ad-load cap failure → Typed reason report; Inventory shortfall → Typed reason report; Missing overlap → Typed reason report. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend existing policy/evaluator result contract with typed reasons and slot provenance; do not mislabel as service-outage RCA.

**Expected outputs, failure handling and validation:** Report multiple violations; no plan when hard constraint fails.

### 04. Plan dependency revision graph

![AudienceOpsAI: Plan dependency revision graph](docs/graphics/netflix/04-plan-dependency-revision-graph.svg)

**Concept and step-by-step architecture:** Pin plan to exact dependency versions. On changed capacity, overlap or experience limit, flag prior review stale and recompute before export.

**Diagram reading guide:** Plan digest → Capacity revision; Plan digest → Reach evidence; Plan digest → Experience cap; Capacity revision → Review validity; Reach evidence → Review validity; Experience cap → Review validity. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Reuse versioned graph and approval records; add explicit source freshness and invalidation state.

**Expected outputs, failure handling and validation:** No stale approval or live ad-serving mutation.

### 05. Concurrent analyst review

![AudienceOpsAI: Concurrent analyst review](docs/graphics/netflix/05-concurrent-analyst-review.svg)

**Concept and step-by-step architecture:** Validate independent reviewer role, compare-and-set plan version and persist one legal terminal state. Record rejected competing decisions without changing original review.

**Diagram reading guide:** Pending plan → Reviewer A; Pending plan → Reviewer B; Reviewer A → Atomic decision; Reviewer B → Atomic decision; Atomic decision → Audited terminal state. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Reuse approval ledger; add operational view and concurrency fixtures if not present.

**Expected outputs, failure handling and validation:** Test replay, self-approval and concurrent decisions; approval is analysis export only.

### 06. Planning diagnostics regression

![AudienceOpsAI: Planning diagnostics regression](docs/graphics/netflix/06-planning-diagnostics-regression.svg)

**Concept and step-by-step architecture:** Replay known synthetic reports, inspect legality of transitions and reason completeness separately from objective accuracy; verify exact numerical replay.

**Diagram reading guide:** Synthetic break inventory → Stale evidence test; Synthetic break inventory → Constraint failure test; Synthetic break inventory → Review race test; Stale evidence test → Invariant report; Constraint failure test → Invariant report; Review race test → Invariant report. Arrows represent proposed processing dependencies; conditions and joins follow the workflow above.

**How to adapt the current repository:** Extend optimizer tests with fictional streaming capacity and frequency metadata; preserve existing scenarios and docs.

**Expected outputs, failure handling and validation:** No measured Netflix planning SLA or production optimization result.

Public inspiration: [Netflix Technology Blog](https://netflixtechblog.com/behind-the-scenes-building-a-robust-ads-event-processing-pipeline-e4e86caf9249). The diagrams are independent application proposals, not a reproduction of Netflix's architecture.
