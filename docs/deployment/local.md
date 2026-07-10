# Local Testing

Develop and test RAG4All on your machine before deploying to production.

## Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Local stack (repo root) |
| `.env` | Your local config (repo root) |

Copy the template:

```bash
cp .env.example .env
```

## Start

```bash
# Default (uses LLM keys from .env)
docker compose up -d --build

# With local Ollama (no API keys needed)
docker compose --profile local-llm up -d --build
```

Or use the helper script:

```bash
./scripts/quickstart.sh
```

## Local URLs

| Service | URL |
|---------|-----|
| API + widget | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Setup wizard | http://localhost:8080 |
| Admin UI | http://localhost:8090 |
| MinIO console | http://localhost:9001 |

Default keys (change in `.env`):

- API Key: `rag_dev_api_key_change_me`
- Widget Key: `wk_dev_widget_key_change_me`

## Key `.env` variables

| Variable | Example | Description |
|----------|---------|-------------|
| `SECRET_KEY` | random string | App signing secret |
| `API_KEY` | `rag_dev_...` | Bearer token for admin API |
| `WIDGET_KEY` | `wk_dev_...` | Key in embed snippet |
| `SITE_URL` | `http://localhost:3000` | Where you embed the widget |
| `SITE_URL_ALLOW_LOCALHOST` | `true` | Allow localhost origins |
| `LLM_PROVIDER` | `ollama` or `openai` | LLM backend |
| `LLM_MODEL` | `llama3.2` / `gpt-4o-mini` | Model name |
| `OPENAI_API_KEY` | `sk-...` | When using OpenAI |
| `EMBEDDING_PROVIDER` | `ollama` / `openai` | Embedding backend |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model |
| `EMBEDDING_DIMENSION` | `768` | Vector dimension |

See [.env.example](../../.env.example) for the full list.

## Embed snippet (local)

```html
<script
  src="http://localhost:8000/widget/v1/embed.js"
  data-widget-key="wk_dev_widget_key_change_me"
  data-api-url="http://localhost:8000"
  data-site-url="http://localhost:3000"
  async></script>
```

Test with the sample site:

```bash
cd sample-site && python -m http.server 3000
```

## SaaS local testing

## SaaS local testing (landing page + full platform)

Use `deploy/saas-local/` — pre-configured `.env`, direct ports (no Caddy):

```bash
docker compose -f deploy/saas-local/docker-compose.yml --env-file deploy/saas-local/.env up -d --build
```

| URL | Service |
|-----|---------|
| http://localhost:3001 | **Landing page** + platform UI |
| http://localhost:3001/signup | Sign up |
| http://localhost:8001 | API + widget |
| http://localhost:8001/docs | API docs |

**Alternative** (Caddy + `app.localhost`): `deploy/saas/docker-compose.yml` — see [saas.md](saas.md).

## Stop / reset

```bash
docker compose down          # stop, keep data
docker compose down -v       # stop, wipe volumes
```
