<p align="center">
  <img src="RAG4All_logo.svg" alt="RAG4All" width="680">
</p>

<p align="center">
  <b>Chatbot for all.</b> Pull pre-built images, configure <code>.env</code>, run.
</p>

## Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Full single-tenant stack (inline configs) |
| `.env` | Your configuration |

No other files needed to deploy.

## Quick start

```bash
cp .env.example .env
# Edit: SECRET_KEY, API_KEY, WIDGET_KEY, OPENAI_API_KEY (or use Ollama externally)
docker compose pull
docker compose up -d
```

Open **http://localhost:8080** — setup wizard walks you through LLM config and gives you the embed snippet.

## URLs

| Service | URL |
|---------|-----|
| Setup wizard | http://localhost:8080 |
| Document manager | http://localhost:8090 |
| API + widget | http://localhost:8000 |
| MinIO console | http://localhost:9001 |

## Docker images

Pre-built on [Docker Hub — mohds5252](https://hub.docker.com/u/mohds5252):

| Image | Role |
|-------|------|
| `mohds5252/rag4all-api` | API + worker + widget |
| `mohds5252/rag4all-setup-wizard` | Setup UI |
| `mohds5252/rag4all-admin-ui` | Document manager |

## Full monorepo

For source builds, SaaS multi-tenant, and development — see the main repo [README](../README.md) and [docs/deployment/](../docs/deployment/).

## License

MIT
