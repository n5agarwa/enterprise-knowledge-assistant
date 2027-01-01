# Atlas development roadmap

Each phase should be implemented as small, reviewable, testable pull requests. A checked box means included in the initial prototype, not externally deployed or independently audited.

## Phase 1 — Conversational knowledge MVP (implemented locally)

- [x] `ATL-001` FastAPI foundation and responsive browser chat UI.
- [x] `ATL-002` Persistent per-user conversations and recent message history.
- [x] `ATL-003` Upload PDF, Markdown and plain text; chunk into passages.
- [x] `ATL-004` SQLite FTS5 lexical retrieval, optional OpenAI embeddings and hybrid ranking.
- [x] `ATL-005` Source passages and numbered citations in answer UI.
- [x] `ATL-006` Real Responses API streaming, clearly labeled offline fallback.
- [x] `ATL-007` Tenant-scope document retrieval, basic API key authentication.
- [x] `ATL-008` Unit/integration tests and CI workflow.

## Phase 2 — Retrieval evaluation and relevance (next)

- [ ] `ATL-009` Golden QA dataset with answer correctness, citation support, abstention metrics.
- [ ] `ATL-010` Improve hybrid retriever with reranking and relevance threshold calibration.
- [ ] `ATL-011` Chunking by semantic boundaries and PDF page-level metadata.
- [ ] `ATL-012` Document lifecycle: upserts, versions, ingestion jobs.

## Phase 3 — Enterprise controls

- [ ] `ATL-013` OIDC authentication, RBAC and document-level ACL enforcement.
- [ ] `ATL-014` Encryption strategy, audit trail and retention/deletion policy.
- [ ] `ATL-015` Rate limits, API quotas, prompt-injection and exfiltration red-team tests.
- [ ] `ATL-016` Content scanning, ingestion security and failure recovery.

## Phase 4 — Tool-enabled agents

- [ ] `ATL-017` Read-only enterprise tool connector through MCP with scoped permissions.
- [ ] `ATL-018` Human approval flow for any mutation/tool actions.
- [ ] `ATL-019` Durable LangGraph agent state, tool traces and safe retries.

## Phase 5 — Observability and deployment

- [ ] `ATL-020` OpenTelemetry traces, token cost/latency dashboards.
- [ ] `ATL-021` Postgres + pgvector and indexed vector search for scale.
- [ ] `ATL-022` Load tests, container security, CI performance regression gates.
- [ ] `ATL-023` Cloud deployment with protected secrets and demo URL.

### Definition of done for every follow-up PR

Code + tests + docs + a truthful validation report + a short architecture explanation. Never merge automatically into `main` or publish customer data. Avoid meaningless activity-only commits.
