Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

docker compose -f docker-compose.nats.yml up -d
docker compose -f docker-compose.nats.yml ps
