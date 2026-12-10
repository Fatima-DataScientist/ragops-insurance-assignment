$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .env)) { throw "Restore your local .env (with rotated Groq key) before starting." }
$compose = @("-f","docker-compose.yml","-f","docker-compose.cluster.yml","-f","docker-compose.monitoring.yml")
docker volume create qdrant_storage | Out-Null
docker compose @compose config --quiet
if ($LASTEXITCODE) { throw "Compose validation failed" }
docker compose @compose up -d --build --wait --wait-timeout 300 --scale embedding=1 --scale gateway=1 --scale retrieval=1 --scale generation=1
if ($LASTEXITCODE) { throw "Deployment failed; inspect docker compose logs" }
Start-Sleep -Seconds 15
Invoke-RestMethod http://127.0.0.1:8000/health
$count = (Invoke-RestMethod http://127.0.0.1:6339/collections/insurance_512_10 -ErrorAction SilentlyContinue).result.points_count
Write-Host "Cluster points: $count"
Write-Host "Grafana: http://127.0.0.1:3000/d/ragops-ops"
