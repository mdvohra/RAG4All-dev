# Build and push RAG4All SaaS images to Docker Hub.
# Usage:
#   $env:DOCKERHUB_USER = "yourusername"
#   .\deploy\saas\push-images.ps1
#   .\deploy\saas\push-images.ps1 -User yourusername -Tag v1.0.0

param(
    [string]$User = $env:DOCKERHUB_USER,
    [string]$Tag = $env:RAG4ALL_VERSION
)

if (-not $User) {
    Write-Error "Set DOCKERHUB_USER or pass -User your-dockerhub-username"
    exit 1
}
if (-not $Tag) { $Tag = "latest" }

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$apiImage = "${User}/rag4all-api:${Tag}"
$uiImage = "${User}/rag4all-platform-ui:${Tag}"
$wizardImage = "${User}/rag4all-setup-wizard:${Tag}"
$adminImage = "${User}/rag4all-admin-ui:${Tag}"

Write-Host "Building $apiImage ..."
docker build -f (Join-Path $root "backend\Dockerfile") -t $apiImage $root

Write-Host "Building $uiImage ..."
docker build -t $uiImage (Join-Path $root "platform-ui")

Write-Host "Building $wizardImage ..."
docker build -t $wizardImage (Join-Path $root "setup-wizard")

Write-Host "Building $adminImage ..."
docker build -t $adminImage (Join-Path $root "admin-ui")

Write-Host "Pushing $apiImage ..."
docker push $apiImage

Write-Host "Pushing $uiImage ..."
docker push $uiImage

Write-Host "Pushing $wizardImage ..."
docker push $wizardImage

Write-Host "Pushing $adminImage ..."
docker push $adminImage

Write-Host ""
Write-Host "Done. Images published:"
Write-Host "  $apiImage   (api + worker)"
Write-Host "  $uiImage   (SaaS platform-ui)"
Write-Host "  $wizardImage   (single-tenant setup)"
Write-Host "  $adminImage   (single-tenant admin)"
Write-Host ""
Write-Host "Deploy on any server (from monorepo root):"
Write-Host "  1. Create deploy/saas/.env (see docs/deployment/saas.md)"
Write-Host "  2. docker compose -f deploy/saas/docker-compose.yml --env-file deploy/saas/.env up -d --build"
Write-Host ""
Write-Host "Or pull pre-built images (rag4all-deploy/):"
Write-Host "  docker pull $apiImage"
Write-Host "  docker tag $apiImage rag4all-api:$Tag"
