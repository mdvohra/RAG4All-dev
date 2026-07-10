# RAG4All

Embeddable RAG microservice — upload docs, embed one line of code, answer visitors from **your** content.

## Choose your path

| I want to… | Files | Command |
|------------|-------|---------|
| **Test SaaS locally** (landing + platform) | `deploy/saas-local/docker-compose.yml` + `.env` | `docker compose -f deploy/saas-local/docker-compose.yml --env-file deploy/saas-local/.env up -d --build` |
| **Test self-hosted locally** | `docker-compose.yml` + `.env` (root) | `docker compose up -d --build` |
| **Self-host** one chatbot on my server | `deploy/self-hosted/docker-compose.yml` + `.env` | see [Self-hosted](docs/deployment/self-hosted.md) |
| **Run SaaS** — customers sign up on my domain | `deploy/saas/docker-compose.yml` + `.env` | see [SaaS](docs/deployment/saas.md) |

Each path uses **only** its compose file and `.env` — no Caddyfile, init SQL, or other sidecar files.

---

## Quick start — SaaS local (landing page)

Pre-configured at `deploy/saas-local/` — landing page, signup, full platform:

```bash
docker compose -f deploy/saas-local/docker-compose.yml --env-file deploy/saas-local/.env up -d --build
```

| URL | What |
|-----|------|
| http://localhost:3001 | Landing page + platform UI |
| http://localhost:3001/signup | Create account |
| http://localhost:8001 | API + widget |

---

## Quick start — local testing (self-hosted)

```bash
cp .env.example .env
docker compose --profile local-llm up -d --build
```

| Service | URL |
|---------|-----|
| API + widget | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Setup wizard | http://localhost:8080 |
| Admin UI | http://localhost:8090 |

Default keys: `API_KEY=rag_dev_api_key_change_me`, `WIDGET_KEY=wk_dev_widget_key_change_me`

Full local guide: [docs/deployment/local.md](docs/deployment/local.md)

---

## Quick start — self-hosted production

Create `deploy/self-hosted/.env`:

```env
DOMAIN=example.com
SECRET_KEY=change-me
API_KEY=rag_your_key
WIDGET_KEY=wk_your_key
SITE_URL=https://yoursite.com
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSION=768
POSTGRES_PASSWORD=strong-password
```

```bash
docker compose -f deploy/self-hosted/docker-compose.yml --env-file deploy/self-hosted/.env up -d --build
```

Full guide: [docs/deployment/self-hosted.md](docs/deployment/self-hosted.md)

---

## Quick start — SaaS production

Create `deploy/saas/.env`:

```env
DOMAIN=yourdomain.com
PLATFORM_URL=https://app.yourdomain.com
API_PUBLIC_URL=https://api.yourdomain.com
SECRET_KEY=change-me
ENCRYPTION_KEY=change-me-32-chars
SUPER_ADMIN_API_KEY=super_admin_change_me
POSTGRES_PASSWORD=strong-password
```

```bash
docker compose -f deploy/saas/docker-compose.yml --env-file deploy/saas/.env up -d --build
```

Full guide: [docs/deployment/saas.md](docs/deployment/saas.md)

---

## How it works

1. **Ingest** — documents are chunked and embedded into pgvector
2. **Retrieve** — questions fetch relevant chunks (hybrid vector + keyword search)
3. **Generate** — your LLM answers from retrieved context only
4. **Embed** — one `<script>` tag adds the chat widget to any site

```
  Upload docs          Embed one script           Visitor asks
       │                      │                        │
       ▼                      ▼                        ▼
  ┌─────────┐    ┌────────────────────────┐    ┌──────────────┐
  │ Admin   │    │  Your website          │    │  RAG4All API │
  │ UI      │───▶│  + widget (embed.js)   │───▶│  + worker    │
  └─────────┘    └────────────────────────┘    └──────┬───────┘
       │                                            │
       └────────────── pgvector + MinIO ◀────────────┘
```

## Understand the code

- [docs/codebase.md](docs/codebase.md) — folder map, trace chat/upload/signup flows
- [docs/architecture.md](docs/architecture.md) — services, RAG pipeline, multi-tenancy

## Repo map

| Path | Role |
|------|------|
| `backend/` | FastAPI API + ARQ worker |
| `widget/` | Embeddable chat widget (`embed.js`) |
| `platform-ui/` | SaaS customer portal |
| `setup-wizard/` | Self-hosted onboarding |
| `admin-ui/` | Self-hosted document manager |
| `deploy/self-hosted/` | Production self-hosted compose + `.env` |
| `deploy/saas/` | Production SaaS compose + `.env` |
| `rag4all-deploy/` | Pull-only self-hosted (no source build) |

## Embed on your site

```html
<script
  src="http://localhost:8000/widget/v1/embed.js"
  data-widget-key="wk_dev_widget_key_change_me"
  data-api-url="http://localhost:8000"
  data-site-url="http://localhost:3000"
  async></script>
```

## LLM providers

Set `LLM_PROVIDER` in `.env`:

| Provider | Value | Key env |
|----------|-------|---------|
| Ollama (local) | `ollama` | none |
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Claude | `anthropic` | `ANTHROPIC_API_KEY` |
| Gemini | `gemini` | `GOOGLE_API_KEY` |
| Azure OpenAI | `azure_openai` | `AZURE_OPENAI_*` |
| OpenAI-compatible | `openai_compatible` | `LLM_BASE_URL`, `LLM_API_KEY` |

## API examples

```bash
# Upload document
curl -X POST http://localhost:8000/v1/collections/{id}/documents \
  -H "Authorization: Bearer rag_dev_api_key_change_me" \
  -F "file=@faq.pdf"

# Chat
curl -X POST http://localhost:8000/v1/chat \
  -H "Authorization: Bearer rag_dev_api_key_change_me" \
  -H "Content-Type: application/json" \
  -d '{"message": "What is your refund policy?", "stream": false}'
```

## License

MIT — see [LICENSE](LICENSE).
