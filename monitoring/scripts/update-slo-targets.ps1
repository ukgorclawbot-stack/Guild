#!/usr/bin/env pwsh
<#
.SYNOPSIS
Update SLO targets and reload Prometheus configuration.

.DESCRIPTION
This script updates SLO targets in .env.slo, regenerates Prometheus recording rules,
and reloads the Prometheus configuration without downtime.

.PARAMETER Target
Specify which SLO target to update: availability, latency, durability, or all

.PARAMETER Value
New target value (e.g., 0.999 for 99.9%)

.PARAMETER P95Ms
For latency: new P95 threshold in milliseconds

.PARAMETER Generate
Generate rules after updating configuration

.PARAMETER Reload
Reload Prometheus after generation

.EXAMPLE
.\update-slo-targets.ps1 -Target availability -Value 0.9995 -Generate -Reload
Updates availability target to 99.95% and reloads Prometheus

.EXAMPLE
.\update-slo-targets.ps1 -Target latency -Value 0.97 -P95Ms 300 -Generate -Reload
Updates latency target to 97% with P95=300ms and reloads

#>

param(
    [ValidateSet("availability", "latency", "durability", "cluster", "all")]
    [string]$Target = "availability",
    
    [ValidateRange(0.0, 1.0)]
    [double]$Value,
    
    [ValidateRange(0, 10000)]
    [int]$P95Ms,
    
    [switch]$Generate,
    [switch]$Reload,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

function Write-Header {
    param([string]$Message)
    Write-Host "`n" + ("=" * 70) -ForegroundColor Cyan
    Write-Host $Message -ForegroundColor Cyan
    Write-Host ("=" * 70) -ForegroundColor Cyan
}

function Write-Success {
    param([string]$Message)
    Write-Host "✅ $Message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "⚠️  $Message" -ForegroundColor Yellow
}

function Write-Error-Custom {
    param([string]$Message)
    Write-Host "❌ $Message" -ForegroundColor Red
}

function Update-EnvFile {
    param(
        [string]$Key,
        [string]$Value
    )
    
    $envFile = ".env.slo"
    if (-not (Test-Path $envFile)) {
        Write-Error-Custom "Configuration file not found: $envFile"
        exit 1
    }
    
    $content = Get-Content $envFile -Raw
    
    # Check if key exists
    if ($content -match "^$Key=") {
        # Update existing value
        $content = $content -replace "^$Key=.*$", "$Key=$Value"
        Write-Success "Updated $Key=$Value"
    } else {
        # Append new value
        if (-not $content.EndsWith("`n")) {
            $content += "`n"
        }
        $content += "$Key=$Value`n"
        Write-Success "Added $Key=$Value"
    }
    
    Set-Content $envFile $content -NoNewline
}

function Validate-SLOValue {
    param(
        [double]$Value,
        [string]$Type
    )
    
    if ($Value -le 0 -or $Value -gt 1) {
        Write-Error-Custom "Invalid SLO value: $Value (must be between 0 and 1)"
        return $false
    }
    
    if ($Type -eq "availability" -and $Value -lt 0.99) {
        Write-Warning "Availability SLO < 99% is very permissive (typical: 99.9%)"
    }
    
    if ($Type -eq "latency" -and $Value -lt 0.90) {
        Write-Warning "Latency compliance < 90% is very permissive (typical: 95%)"
    }
    
    return $true
}

# Main Script
Write-Header "SLO Target Update Tool"

# Validate inputs
if ($Target -ne "all" -and -not $Value) {
    Write-Error-Custom "Value parameter required for single target update"
    exit 1
}

# Update configuration
Write-Host "`nUpdating SLO configuration..." -ForegroundColor Cyan

switch ($Target) {
    "availability" {
        if (-not (Validate-SLOValue $Value "availability")) { exit 1 }
        Update-EnvFile "SLO_AVAILABILITY_TARGET" $Value.ToString()
    }
    
    "latency" {
        if (-not (Validate-SLOValue $Value "latency")) { exit 1 }
        Update-EnvFile "SLO_LATENCY_TARGET" $Value.ToString()
        if ($P95Ms) {
            Update-EnvFile "SLO_LATENCY_P95_MS" $P95Ms.ToString()
        }
    }
    
    "durability" {
        if (-not (Validate-SLOValue $Value "durability")) { exit 1 }
        Update-EnvFile "SLO_DURABILITY_TARGET" $Value.ToString()
    }
    
    "cluster" {
        if (-not (Validate-SLOValue $Value "cluster")) { exit 1 }
        Update-EnvFile "SLO_CLUSTER_NODE_AVAILABILITY_TARGET" $Value.ToString()
    }
    
    "all" {
        Write-Warning "Updating all SLO targets requires individual values"
        exit 1
    }
}

Write-Success "Configuration updated in .env.slo"

# Generate rules
if ($Generate) {
    Write-Host "`nGenerating Prometheus recording rules..." -ForegroundColor Cyan
    
    try {
        $output = & python3 monitoring/scripts/generate-slo-rules.py --validate 2>&1
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Recording rules generated and validated"
        } else {
            Write-Error-Custom "Rule generation failed"
            Write-Host $output
            exit 1
        }
    } catch {
        Write-Error-Custom "Failed to execute generate-slo-rules.py: $_"
        exit 1
    }
}

# Reload Prometheus
if ($Reload) {
    Write-Host "`nReloading Prometheus configuration..." -ForegroundColor Cyan
    
    try {
        $response = Invoke-WebRequest `
            -Uri "http://localhost:9090/-/reload" `
            -Method POST `
            -ErrorAction Stop
        
        if ($response.StatusCode -eq 200) {
            Write-Success "Prometheus configuration reloaded successfully"
        } else {
            Write-Warning "Prometheus reload returned status: $($response.StatusCode)"
        }
    } catch {
        Write-Error-Custom "Failed to reload Prometheus: $_"
        Write-Host "Make sure Prometheus is running and accessible at http://localhost:9090" -ForegroundColor Yellow
        exit 1
    }
}

# Summary
Write-Header "Update Summary"
Write-Host "Target Updated: $Target"
if ($Value) { Write-Host "New Value: $Value" }
if ($P95Ms) { Write-Host "P95 Threshold: $P95Ms ms" }
Write-Host "Rules Generated: $(if ($Generate) { "Yes" } else { "No" })"
Write-Host "Prometheus Reloaded: $(if ($Reload) { "Yes" } else { "No" })"

Write-Host "`n📋 Next Steps:" -ForegroundColor Cyan
if (-not $Generate) {
    Write-Host "1. Generate rules: python3 monitoring/scripts/generate-slo-rules.py --validate"
}
if (-not $Reload) {
    Write-Host "$(if ($Generate) { "2" } else { "1" }). Reload Prometheus: curl -X POST http://localhost:9090/-/reload"
}
Write-Host "✓ Verify changes in SLO dashboards (5 minute delay for metrics)"

Write-Host "`n" -ForegroundColor Cyan
