# Self-Hosted Production

Deploy one RAG chatbot on your own server with HTTPS.

## Files

| File | Purpose |
|------|---------|
| `deploy/self-hosted/docker-compose.yml` | Full production stack |
| `deploy/self-hosted/.env` | Secrets and configuration |

Create `.env` in `deploy/self-hosted/` (see template below).

## Deploy

From the **repo root**:

```bash
docker compose -f deploy/self-hosted/docker-compose.yml --env-file deploy/self-hosted/.env up -d --build
```

## DNS

Point these records to your server IP:

| Record | Service |
|--------|---------|
| `example.com` | API + widget |
| `wizard.example.com` | Setup wizard |
| `admin.example.com` | Document manager |

Set `DOMAIN=example.com` in `.env`. Caddy provisions TLS automatically.

## URLs (DOMAIN=example.com)

| Service | URL |
|---------|-----|
| API + widget JS | `https://example.com` |
| Setup wizard | `https://wizard.example.com` |
| Document manager | `https://admin.example.com` |

## `.env` template

```env
# Required
DOMAIN=example.com
SECRET_KEY=generate-a-long-random-string
API_KEY=rag_your_secure_key
WIDGET_KEY=wk_your_secure_key
SITE_URL=https://yoursite.com

# Database / storage
POSTGRES_PASSWORD=strong-password
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=strong-minio-password

# Public URLs (optional — defaults from DOMAIN)
API_PUBLIC_URL=https://example.com
ADMIN_PUBLIC_URL=https://admin.example.com

# LLM (pick one provider)
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-your-key
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSION=768

# Optional: pull pre-built images instead of building
# RAG4ALL_VERSION=latest
```

## Embed snippet

```html
<script
  src="https://example.com/widget/v1/embed.js"
  data-widget-key="wk_your_secure_key"
  data-api-url="https://example.com"
  data-site-url="https://yoursite.com"
  async></script>
```

## Backups

```bash
docker compose -f deploy/self-hosted/docker-compose.yml exec postgres \
  pg_dump -U rag rag > backup.sql
```

## Security notes

- Postgres, Redis, and MinIO are not exposed on host ports — only Caddy 80/443.
- Use strong `API_KEY`, `WIDGET_KEY`, and `POSTGRES_PASSWORD`.
- Set `SITE_URL_ALLOW_LOCALHOST=false` (default in production compose).

## Pull-only deploy (no source build)

For users without the monorepo, see [rag4all-deploy/](../../rag4all-deploy/) — same stack using pre-built Docker Hub images.
