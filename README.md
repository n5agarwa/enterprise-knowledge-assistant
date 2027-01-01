# Atlas — Enterprise Knowledge Assistant

Upload a handbook, ask a policy question and inspect the passage behind the answer. This FastAPI prototype combines SQLite FTS5 retrieval, tenant-scoped documents and streaming chat. Optional OpenAI embeddings and generation extend the offline demo.

[Run locally](#run-atlas-locally) · [See the screenshots](#45-second-walkthrough) · [Review the architecture](#architecture)

> **Status: Phase 1 MVP / portfolio prototype.** It is **not yet production-certified**. API-key tenant scoping is not a replacement for enterprise SSO/OIDC, RBAC, audit controls, encryption policy, and security review.

## Run Atlas locally

Use Git, Python 3.11+ with pip, venv and SQLite FTS5, and a desktop browser. Installation needs internet access. After installation, the demo runs locally without an account or API key. Use a fresh clone and keep the unauthenticated demo on loopback.

### macOS or Linux

```bash
git clone https://github.com/n5agarwa/enterprise-knowledge-assistant.git
cd enterprise-knowledge-assistant
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
OPENAI_API_KEY="" APP_ENV=development DEMO_MODE=true DATABASE_PATH=data/demo.db python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8765
```

### Windows PowerShell

Use the Windows Python launcher with Python 3.11 or newer installed as the default Python 3.

```powershell
git clone https://github.com/n5agarwa/enterprise-knowledge-assistant.git
cd enterprise-knowledge-assistant
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
$env:APP_ENV = "development"
$env:DEMO_MODE = "true"
$env:DATABASE_PATH = "data/demo.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8765
```

## 45-second walkthrough

1. Open [Atlas](http://127.0.0.1:8765) in a desktop browser. Check for **Offline demonstration · no AI key** and leave **Access** blank.
2. Under **Knowledge base**, click **Upload PDF / MD / TXT** and select [sample_data/handbook.md](sample_data/handbook.md) from your clone. Wait for **Indexed handbook.md**. Upload it just once.
3. Type `How soon must I report suspected security incidents?` and press Enter.

![Atlas showing the indexed synthetic handbook and the incident reporting question ready to send](docs/media/upload.webp)

The reply starts with `OFFLINE DEMO (not an AI-generated answer): Top matching passage [1]:`. Expand **1 source passages** to check **[1] handbook.md · passage 1**. The handbook gives employees **30 minutes from discovery** to report an incident. The separate one-business-hour deadline applies to the team's acknowledgment.

![Atlas displaying the 30-minute reporting rule with citation 1 expanded to show the matching handbook passage](docs/media/answer.webp)

4. Ask `How long are internal support tickets retained?` The top citation now points to **passage 2**. Look for **18 months after closure** and the legal hold exception. Refresh and select the chat under **Recent chats** to reopen it.

Offline mode streams the first 360 characters of the best lexical match. An excerpt can end mid-word. Stop the server with Ctrl+C. Chats and documents persist in `data/demo.db`.

## Optional live OpenAI mode

In a fresh terminal, copy [.env.example](.env.example) to `.env` in the project root. Set `OPENAI_API_KEY` there and change `DATABASE_PATH` to `data/live.db`. Keep the file private. Start the server with `.venv/bin/python -m uvicorn app.main:create_app --factory --port 8765` (PowerShell uses `.\.venv\Scripts\python.exe` as the executable). Confirm the AI model appears in the header, then upload the synthetic handbook again to compute embeddings.

Live mode sends document text and conversation content to OpenAI and may incur API charges. `DEMO_MODE=true` enables local demo access even when a model key is present. Remove the provider key from your environment and `.env` before returning to offline use.

For tenant authentication, set `DEMO_MODE=false` and configure `API_KEYS_JSON` as shown in the example. The browser's **Access** field accepts a tenant key only. Never paste an OpenAI key there.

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

In live mode, for every question, Atlas retrieves the top relevant document passages **only from the authenticated tenant**, attaches them to the model instructions, and sends the latest conversation messages to the LLM. The model is instructed to cite numbered passages and abstain from unsupported organizational claims. Retrieved text is treated as untrusted input. The client displays retrieved passages, not unverified claims about their contents.

**MVP limitation:** semantic ranking performs an in-memory similarity scan of up to 2,000 tenant chunks. This is suitable for demonstrating retrieval mechanics, but should be replaced by pgvector or another indexed vector service for scale. Retrieval scoring is a baseline, not a calibrated relevance probability. Other security concerns include rate limits, malware scanning, document ACLs, audit logging, and prompt-injection evaluation.

## Verification

After stopping the server, use the activated environment. In PowerShell, prefix each command with `.\.venv\Scripts\python.exe -m ` (replace the leading `python -m ` for evaluation).

```bash
pytest -q
ruff check app tests scripts
```

### Retrieval evaluation

After uploading the sample handbook in demo mode:

```bash
python -m scripts.evaluate --db data/demo.db --tenant local-demo --cases sample_data/evaluation.json
```

This checks whether the expected filename appears in the first four results. All four cases target the same handbook. Neither this check nor tests with fake responses evaluate live model quality, answer accuracy or citation faithfulness. A future milestone will add answer-quality and citation correctness evaluation.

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

Interactive API docs: `http://127.0.0.1:8765/docs`.

## Portfolio roadmap

See [ROADMAP.md](ROADMAP.md) for phased implementation, acceptance criteria, and next milestones. See [AGENTS.md](AGENTS.md) for rules guiding autonomous development and [docs/security.md](docs/security.md) for threat model and limitations.

## Ethics and provenance

The demo handbook is synthetic. No employer-owned source code or documents should be uploaded to a public repository. Treat AI-produced code as reviewable work, report actual test results, and never manufacture commits for a contributions graph.
