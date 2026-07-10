# SaaS Production

Run RAG4All as a multi-tenant platform. Customers sign up at `app.yourdomain.com`, bring their own LLM keys, upload docs, and embed the widget.

## Files

| File | Purpose |
|------|---------|
| `deploy/saas/docker-compose.yml` | Full SaaS stack |
| `deploy/saas/.env` | Operator secrets |

## Deploy

From the **repo root**:

```bash
docker compose -f deploy/saas/docker-compose.yml --env-file deploy/saas/.env up -d --build
```

## DNS

| Record | Points to |
|--------|-----------|
| `app.yourdomain.com` | Your server |
| `api.yourdomain.com` | Same server |

## `.env` template

```env
# Required
DOMAIN=yourdomain.com
PLATFORM_URL=https://app.yourdomain.com
API_PUBLIC_URL=https://api.yourdomain.com
SECRET_KEY=generate-a-long-random-string
ENCRYPTION_KEY=generate-a-32-char-key
SUPER_ADMIN_API_KEY=super_admin_change_me
PLATFORM_ADMIN_EMAIL=admin@rag4all.local
PLATFORM_ADMIN_PASSWORD=change-me-in-production

# Database / storage
POSTGRES_PASSWORD=strong-password
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=strong-minio-password

# Production (default)
SITE_URL_ALLOW_LOCALHOST=false
```

**Note:** SaaS operators do not need platform LLM keys — customers supply their own (BYOK) during onboarding.

## Local SaaS testing

Create `deploy/saas/.env`:

```env
DOMAIN=localhost
PLATFORM_URL=http://app.localhost
API_PUBLIC_URL=http://api.localhost
SITE_URL_ALLOW_LOCALHOST=true
SECRET_KEY=dev-secret
ENCRYPTION_KEY=dev-encryption-key-32chars!!
SUPER_ADMIN_API_KEY=super_admin_dev
POSTGRES_PASSWORD=rag
```

```bash
docker compose -f deploy/saas/docker-compose.yml --env-file deploy/saas/.env up -d --build
```

Windows: `deploy\saas\local-up.bat`

| URL | Service |
|-----|---------|
| http://app.localhost | Platform UI |
| http://api.localhost | API |

## Customer flow

1. Sign up at `https://app.{DOMAIN}`
2. Complete onboarding (website URL, LLM API key)
3. Upload documents
4. Copy embed snippet from Embed page
5. Paste on their website

## Embed snippet (per customer)

```html
<script
  src="https://api.yourdomain.com/widget/v1/embed.js"
  data-widget-key="wk_..."
  data-api-url="https://api.yourdomain.com"
  data-site-url="https://customer-site.com"
  async></script>
```

## Operator admin

### Platform UI admin (recommended)

Set platform admin credentials in Docker Compose / `.env`. Use the **same login page** as customers (`/login`). Admin credentials unlock `/admin` with global analytics, tenant management, and cross-tenant document/database/settings control.

```env
PLATFORM_ADMIN_EMAIL=admin@yourdomain.com
PLATFORM_ADMIN_PASSWORD=strong-password-here
```

Local stack: `deploy/saas-local/docker-compose.yml` — platform UI at http://localhost:3001, login with the credentials above.

### API key admin (automation)

Create tenants manually via API key (legacy / scripts):

```bash
curl -X POST https://api.yourdomain.com/v1/admin/tenants \
  -H "Authorization: Bearer $SUPER_ADMIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name":"Acme","site_url":"https://acme.com"}'
```

## Publish Docker images

```bash
docker login
export DOCKERHUB_USER=yourusername
./deploy/saas/push-images.sh
```

## vs self-hosted

| | SaaS | Self-hosted |
|--|------|-------------|
| Compose | `deploy/saas/docker-compose.yml` | `deploy/self-hosted/docker-compose.yml` |
| Mode | `multi_tenant` | `single_tenant` |
| Login | Yes (signup) | No (wizard) |
| LLM keys | Per tenant BYOK | Global `.env` |
| UI | platform-ui | setup-wizard + admin-ui |
| Domains | `app.*`, `api.*` | root, `wizard.*`, `admin.*` |

## Cloud deploy (Render)

See [render/RENDER.md](render/RENDER.md) and [render/FREE-DEPLOY.md](render/FREE-DEPLOY.md).
