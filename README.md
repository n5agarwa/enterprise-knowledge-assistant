# Atlas — Enterprise Knowledge Assistant

**A conversational, source-grounded knowledge assistant built for an AI engineering portfolio.**

Atlas is a runnable FastAPI application with a clean browser chat UI, PDF/Markdown/text ingestion, multi-turn chat history, tenant-aware retrieval, source citations, and a streaming OpenAI Responses API integration. It includes an explicit offline demo mode so it can be evaluated without an API key.

> **Status: Phase 1 MVP / portfolio prototype.** It is **not yet production-certified**. API-key tenant scoping is not a replacement for enterprise SSO/OIDC, RBAC, audit controls, encryption policy, and security review.

## Features

- Browser chat interface with streaming server-sent events (SSE)
- OpenAI Responses API for real conversational answers when configured
- Per-user persistent conversation history (SQLite)
- Upload `.txt`, `.md`, `.pdf`; parse, chunk, and index
- Hybrid BM25/semantic retrieval (semantic embeddings when OpenAI API key is present; lexical fallback when offline)
- Numbered citations with document name and traceable passage
- Tenant-separated documents and tenant+user-separated conversations
- API key authentication and isolated local demo mode
- Automated tests, sample evaluation dataset, GitHub CI and Dockerfile
- Synthetic example company handbook included; no real employer data required

## Getting started

```bash
python3.11 -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
python -m pip install -e '.[dev]'
cp .env.example .env
uvicorn app.main:create_app --factory --reload
```

Open **http://127.0.0.1:8000**, upload `sample_data/handbook.md`, and ask:

> How quickly must employees report a suspected security incident?

The default `.env.example` uses **DEMO_MODE=true** and does **not** use an actual language model. It shows source retrieval and a clearly labeled, deterministic example response. To enable actual LLM generation and semantic embeddings, set `OPENAI_API_KEY` in `.env` (do not commit it) and restart. Actual API use may incur costs independently of a ChatGPT subscription.

To run with tenant API key security, set `DEMO_MODE=false` and `API_KEYS_JSON` per `.env.example`; paste a configured key in the UI access panel. For production, replace API keys with OIDC and central secret management.

### Docker

```bash
docker build -t atlas-assistant .
docker run --rm -p 8000:8000 --env-file .env -v atlas-data:/service/data atlas-assistant
```

## Architecture

```mermaid
flowchart LR
    UI[Browser Chat UI] --> API[FastAPI]
    API --> Auth[Tenant Auth]
    API --> DB[(SQLite: conversations / docs / FTS5)]
    API --> RET[Hybrid Retriever]
    RET --> DB
    RET -. semantic .-> Emb[OpenAI Embeddings]
    API --> Gen[OpenAI Responses API]
    Gen -- SSE deltas --> UI
```

For every question, Atlas retrieves the top relevant document passages **only from the authenticated tenant**, attaches them to the model instructions, and sends the latest conversation messages to the LLM. The model is instructed to cite numbered passages and abstain from unsupported organizational claims. Retrieved text is treated as untrusted input. The client displays retrieved passages, not unverified claims about their contents.

**MVP limitation:** semantic ranking performs an in-memory similarity scan of up to 2,000 tenant chunks. This is suitable for demonstrating retrieval mechanics, but should be replaced by pgvector or another indexed vector service for scale. Retrieval scoring is a baseline, not a calibrated relevance probability. Other security concerns include rate limits, malware scanning, document ACLs, audit logging, and prompt-injection evaluation.

## Verification

```bash
pytest -q
ruff check app tests scripts
```

### Retrieval evaluation

After uploading the sample handbook in demo mode:

```bash
python -m scripts.evaluate --db data/assistant.db --tenant local-demo --cases sample_data/evaluation.json
```

This computes **retrieval hit@4**, *not* answer accuracy or faithfulness. A future milestone will add answer-quality and citation correctness evaluation.

## API overview

| Endpoint | Purpose |
|---|---|
| `GET /health` | Readiness |
| `GET /api/config` | Safe client configuration |
| `GET /api/me` | Authenticated user identity |
| `POST/GET /api/documents` | Upload or list knowledge files |
| `DELETE /api/documents/{id}` | Delete own tenant document |
| `POST/GET /api/conversations` | Create/list chats |
| `GET /api/conversations/{id}/messages` | Read chat history |
| `POST /api/conversations/{id}/messages` | Synchronous grounded response |
| `POST /api/conversations/{id}/messages/stream` | Streaming grounded response |

Interactive API docs: `http://127.0.0.1:8000/docs`.

## Portfolio roadmap

See [ROADMAP.md](ROADMAP.md) for phased implementation, acceptance criteria, and next milestones. See [AGENTS.md](AGENTS.md) for rules guiding autonomous development and [docs/security.md](docs/security.md) for threat model and limitations.

## Ethics and provenance

The demo handbook is synthetic. No employer-owned source code or documents should be uploaded to a public repository. Treat AI-produced code as reviewable work, report actual test results, and never manufacture commits for a contributions graph.

## Publish as a new repository (only with your approval)

The app is deliberately separate from the existing API Incident Ops Lab. Once reviewed,
create a new repository with GitHub CLI:

```bash
git init
git add .
git commit -m "feat: initial Atlas knowledge assistant MVP"
gh repo create n5agarwa/enterprise-knowledge-assistant --public --source=. --push
```

Do not execute these commands until you have reviewed the files and approved the
new public repository. The code is currently provided as a downloadable local archive,
not a GitHub commit or remote PR. Once published, give the Codex Cloud environment
repository access to enable your personal ChatGPT GitHub portfolio agent to continue
Phase 2 in feature branches.
