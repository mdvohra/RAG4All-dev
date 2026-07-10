# Understanding the RAG4All Codebase

RAG4All is an embeddable RAG (Retrieval-Augmented Generation) microservice. You upload documents, configure an LLM, and embed a chat widget on any website. Answers come from your content, not generic AI guesses.

## Top-level layout

| Path | What it does |
|------|--------------|
| `backend/` | Python FastAPI API + ARQ background worker |
| `widget/` | Embeddable chat UI (`embed.js`) — built into the API image |
| `platform-ui/` | SaaS customer portal (signup, docs, settings, embed snippet) |
| `setup-wizard/` | Self-hosted first-run onboarding wizard |
| `admin-ui/` | Self-hosted document upload manager |
| `shared-ui/` | Shared CSS tokens and logo assets |
| `deploy/self-hosted/` | Production self-hosted: `docker-compose.yml` + `.env` |
| `deploy/saas/` | Production SaaS: `docker-compose.yml` + `.env` |
| `docker-compose.yml` + `.env` | Local testing on your machine |
| `rag4all-deploy/` | Pull-only self-hosted bundle (no source build) |
| `sample-site/` | Demo HTML pages for widget testing |

## Backend (`backend/app/`)

| Path | Role |
|------|------|
| `api/auth.py` | Signup/login (SaaS only), JWT sessions |
| `api/chat.py` | Chat endpoint — RAG query + LLM response |
| `api/collections.py` | Document collections per tenant |
| `api/documents.py` | Upload, list, delete documents |
| `api/tenants.py` | Super-admin tenant provisioning |
| `api/dashboard.py` | Usage stats for platform-ui |
| `api/deps.py` | Auth: API key, JWT, widget key → tenant resolution |
| `api/health.py` | Health check |
| `core/llm/` | Pluggable LLM providers (OpenAI, Anthropic, Gemini, Ollama, Azure, OpenAI-compatible) |
| `core/embeddings/` | Embedding providers for document indexing |
| `core/rag/` | Hybrid search, reranking, query rewrite, confidence scoring |
| `core/encryption.py` | Encrypts per-tenant LLM keys (SaaS BYOK) |
| `core/tenant_config.py` | Per-tenant settings from DB |
| `core/site.py` | Widget origin validation against `site_url` |
| `services/rag_service.py` | Orchestrates retrieve → generate pipeline |
| `services/storage.py` | MinIO document storage |
| `workers/ingestion.py` | ARQ job: LangChain loaders → split → embed → pgvector |
| `models/` | SQLAlchemy: Tenant, User, Collection, Document, Conversation |
| `config.py` | All settings from environment variables |
| `scripts/seed.py` | Creates default tenant (single-tenant mode only) |

## Frontends

| App | Used in | Tech |
|-----|---------|------|
| `widget/` | Both modes — embedded on customer sites | Vite + TypeScript |
| `platform-ui/` | SaaS only | Vite + TypeScript SPA |
| `setup-wizard/` | Self-hosted only | Vite + TypeScript SPA |
| `admin-ui/` | Self-hosted only | Static HTML + nginx |

## Deployment mode switch

The backend reads `DEPLOYMENT_MODE` from the environment:

- `single_tenant` — one org, global `API_KEY` / `WIDGET_KEY` in `.env`, seed creates default tenant
- `multi_tenant` — customers sign up, each gets unique `widget_key`, BYOK LLM keys encrypted in DB

No code fork — only env + which compose file you run.

---

## Trace: document upload

```
Admin UI / Platform UI / curl
    → POST /v1/collections/{id}/documents  (api/documents.py)
    → File stored in MinIO                   (services/storage.py)
    → Job enqueued to Redis ARQ              (workers/)
    → Worker picks up job                    (workers/ingestion.py)
    → Parse documents (PDF, Office, CSV, JSON, text) via LangChain loaders, split text
    → Embed chunks                           (core/embeddings/)
    → Store vectors in Postgres pgvector     (models/)
```

Key files: `api/documents.py` → `workers/ingestion.py` → `core/embeddings/factory.py`

---

## Trace: chat request

```
Visitor's browser loads embed.js             (widget/src/index.ts)
    → POST /v1/chat + X-Widget-Key header
    → deps.py resolves tenant from widget_key
    → site.py validates request origin
    → rag_service.py:
        hybrid search in pgvector            (core/rag/)
        optional rerank + query rewrite
        LLM call with retrieved context      (core/llm/)
    → Streamed response + citations to widget
```

Key files: `widget/src/index.ts` → `api/chat.py` → `services/rag_service.py`

---

## Trace: SaaS signup (multi-tenant only)

```
Customer visits platform-ui signup page      (platform-ui/src/pages/signup.ts)
    → POST /v1/auth/signup                   (api/auth.py)
    → Creates Tenant + User + default Collection
    → Tenant gets unique widget_key
    → Customer completes onboarding (LLM key, site URL)
    → Keys encrypted with ENCRYPTION_KEY     (core/encryption.py)
    → Embed snippet from platform-ui embed page
```

Key files: `api/auth.py` → `models/` Tenant/User → `core/tenant_config.py`

---

## Infrastructure services (all composes)

| Service | Role |
|---------|------|
| postgres + pgvector | Vector + keyword hybrid search |
| redis | ARQ async job queue |
| minio | S3-compatible document object storage |
| api | FastAPI + serves `/widget/v1/embed.js` |
| worker | Background document ingestion |
| caddy | HTTPS reverse proxy (production composes only) |
| ollama | Optional local LLM (root compose `local-llm` profile) |
