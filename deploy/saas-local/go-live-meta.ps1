# Meta go-live (saas-local)
# Run from repo root:  .\deploy\saas-local\go-live-meta.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location $Root

Write-Host "==> Building and starting saas-local stack..."
docker compose -f deploy/saas-local/docker-compose.yml --env-file deploy/saas-local/.env up -d --build api worker platform-ui

Write-Host "==> Waiting for API health..."
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    try {
        $r = Invoke-RestMethod -Uri "http://localhost:8001/v1/health" -TimeoutSec 5
        if ($r.status -eq "ok") { $ok = $true; break }
    } catch { Start-Sleep -Seconds 3 }
}
if (-not $ok) { throw "API did not become healthy on :8001" }

Write-Host "==> Meta setup info (paste into developers.facebook.com):"
$info = Invoke-RestMethod -Uri "http://localhost:8001/v1/meta/setup-info"
$info | ConvertTo-Json -Depth 5

Write-Host ""
Write-Host "==> Webhook verify test (local):"
$token = (Get-Content deploy/saas-local/.env | Where-Object { $_ -match '^META_VERIFY_TOKEN=' }) -replace 'META_VERIFY_TOKEN=',''
$challenge = "12345"
$uri = "http://localhost:8001/v1/webhooks/meta?hub.mode=subscribe&hub.verify_token=$token&hub.challenge=$challenge"
$resp = Invoke-WebRequest -Uri $uri -UseBasicParsing
if ($resp.Content -eq $challenge) {
    Write-Host "OK webhook GET verify returned challenge"
} else {
    Write-Host "WARN unexpected response: $($resp.Content)"
}

Write-Host ""
Write-Host "Platform UI:  http://localhost:3001/app/channels"
Write-Host "API docs:     http://localhost:8001/docs"
Write-Host ""
Write-Host "Still required (Meta Developer account login):"
Write-Host "  1. Create Business app at developers.facebook.com"
Write-Host "  2. Set META_APP_ID + META_APP_SECRET in deploy/saas-local/.env"
Write-Host "  3. For webhooks from Meta: tunnel port 8001 (ngrok) and set API_PUBLIC_URL to HTTPS URL"
Write-Host "  4. App Review + Tech Provider for production WhatsApp"
