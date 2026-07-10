@echo off
REM Start RAG4All SaaS stack locally (app.localhost + api.localhost via Caddy)
cd /d "%~dp0\..\.."
echo Starting SaaS stack...
docker compose -f deploy/saas/docker-compose.yml --env-file deploy/saas/.env up -d --build
echo.
echo Waiting for API health...
timeout /t 15 /nobreak >nul
curl -s http://api.localhost/v1/health
echo.
echo Platform UI:  http://app.localhost
echo API:          http://api.localhost
echo.
echo Ensure deploy/saas/.env has DOMAIN=localhost, PLATFORM_URL=http://app.localhost,
echo API_PUBLIC_URL=http://api.localhost, SITE_URL_ALLOW_LOCALHOST=true
