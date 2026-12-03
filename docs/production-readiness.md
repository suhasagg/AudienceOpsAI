# Production readiness and threat model

## Data and modeling

- Synthetic aggregate segments only; no individual identities, sensitive inference or real customer records in the fixture.
- Dataset snapshots are tenant-scoped; application tokens authorize a tenant and role. Restrict database access to an application service identity and separate seeding privileges. Neo4j tenant predicates are not a substitute for database-level isolation in high-assurance deployments.
- CPM, CVR and fatigue are assumed forecasts; saturation and pairwise overlap are approximations. Pairwise overlap may double-count triple intersections; validate against privacy-preserving measured unique reach and calibrated frequency distributions. Aggregate consent is a simplified flag, not individual consent proof.
- Frequency is per segment, not person-level cross-segment frequency. Conversion forecasts are not incremental causal lift. Calibrate against holdouts and actual outcomes; report confidence intervals and uncertainty before commercial decisions.
- Request risk/fatigue caps are planning parameters, not enterprise-wide fixed policy. Add administrator-owned policy caps, consent freshness, approved channels, data provenance validation, data minimization, retention/deletion, legal review and sensitive/proxy feature controls.

## Threats and current controls

| Threat | Current control | Remaining work |
|---|---|---|
| Unauthorized API access | Bearer tokens, roles, tenant predicate, constant-time compare | OIDC/SSO, short-lived credentials, secret vault, token rotation |
| Cross-tenant data | Tenant-scoped plan queries and graph reads | Database-level separation, adversarial integration tests |
| Injection | Parameterized Cypher/SQL, static asset allowlist, textContent | Dependency audit, fuzzing, security assessment |
| Prompt injection | Optional LLM no tools, untrusted data prompt, narrative labeled unverified | Grounded claim checker and redaction, approved provider, prompt injection evals |
| Unauthorized spend | No live activation, immutable plan body via API, separate human review | Signed execution envelope, revalidation on activation, expiry and rollback |
| Replay | Unique tenant/idempotency key; atomic approval status transition | Durable job claims, distributed locks, replay window |
| Resource exhaustion | Request bounds, two concurrent optimization slots per process, 100k exact search cap | Gateway rate limits, global quotas, worker queue, load tests |
| Audit tampering | Append-only application logic, atomic transaction with status | WORM storage, signing, external audit sink; SQLite administrator can modify |
| Stale plan | Snapshot hash | Snapshot retention/version history, TTL, freshness and revalidation |

## Deployment

Single replica recommended for SQLite; move to managed PostgreSQL for distributed deployment. Configure TLS, network policy, rate limiting, secrets, backups, recovery drills and telemetry. Add dependency lockfiles and image digests, software supply-chain checks, SAST/DAST and SBOM. Health endpoint is liveness; readiness currently checks local ledger only, so extend for active graph and dependencies. SQLite decision ledger persists final plans but LangGraph workflow itself has no checkpoint/resume. A failed compute can be retried with the same key. Add job scheduler and durable orchestration checkpoints for long-running workflows.

## Integration acceptance gates

1. Test native LangGraph, Neo4j, Docker and approved LLM against deployed dependencies; exercise browser UI and accessibility.
2. Confirm consent mapping, segment policy, schema provenance, forecast calibration and experimental attribution.
3. Verify workload bounds, throughput, recovery, backup/restore, isolation, security and audit retention.
4. Require separate explicit approval and runtime authorization for any future campaign connector. The current export is simulation-only.
