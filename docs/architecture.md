# Architecture

## System overview

```mermaid
flowchart TB
    subgraph clients [Clients]
        Web[Customer website + widget]
        PUI[platform-ui SaaS]
        SW[setup-wizard self-hosted]
    end

    subgraph edge [Edge production only]
        Caddy[Caddy TLS]
    end

    subgraph app [Application]
        API[api FastAPI]
        Worker[worker ARQ]
    end

    subgraph data [Data layer]
        PG[(Postgres pgvector)]
        Redis[(Redis)]
        MinIO[(MinIO)]
    end

    Web --> Caddy --> API
    PUI --> Caddy --> API
    SW --> Caddy --> API
    API --> PG
    API --> Redis
    API --> MinIO
    Worker --> PG
    Worker --> Redis
    Worker --> MinIO
    Redis --> Worker
```

## RAG pipeline

1. **Ingest** — Documents uploaded via API are stored in MinIO. The ARQ worker parses, chunks, and embeds them into Postgres (pgvector + pg_trgm for hybrid search).

2. **Retrieve** — Chat queries run hybrid vector + keyword search. Optional reranking and query rewrite improve relevance.

3. **Generate** — The configured LLM answers using only retrieved context. Citations and confidence thresholds control response quality.

4. **Embed** — `embed.js` loads on any page via one `<script>` tag. It sends chat requests with the tenant's `widget_key`.

## Single-tenant vs multi-tenant

| Aspect | Self-hosted | SaaS |
|--------|-------------|------|
| `DEPLOYMENT_MODE` | `single_tenant` | `multi_tenant` |
| Tenant creation | Seed script from `.env` | Customer signup or super-admin API |
| LLM keys | Global in `.env` | Per tenant, encrypted in DB (BYOK) |
| Widget key | One `WIDGET_KEY` in `.env` | Unique per tenant |
| Customer UI | setup-wizard + admin-ui | platform-ui |

## Auth flow

- **API requests** — Bearer token: tenant API key hash, JWT (logged-in user), or global `API_KEY` (single-tenant only)
- **Widget requests** — `X-Widget-Key` header → lookup `Tenant.widget_key`
- **Origin check** — Request origin must match tenant `site_url` (with subdomain/localhost options)

## Pluggable AI

LLM and embedding providers are independent:

- LLM: Ollama, OpenAI, Anthropic, Gemini, Azure OpenAI, any OpenAI-compatible API
- Embeddings: Ollama, OpenAI, Gemini, sentence-transformers

Configured via environment variables (self-hosted) or per-tenant settings in DB (SaaS).

## Three deploy paths

| Path | Files | Purpose |
|------|-------|---------|
| Local testing | `docker-compose.yml` + `.env` (root) | Develop on localhost |
| Self-hosted prod | `deploy/self-hosted/docker-compose.yml` + `.env` | One chatbot on your server |
| SaaS prod | `deploy/saas/docker-compose.yml` + `.env` | Multi-tenant on your domain |

All config (Caddy routes, Postgres init) is inlined in each compose file — no sidecar files needed to deploy.
