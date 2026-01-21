# LM Studio setup helper for Windows

param(
    [int]$Port = 1234,
    [string]$Model,
    [switch]$StartServer,
    [switch]$Persist,
    [switch]$PersistApiKey,
    [switch]$Force
)

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

$lmStudioUrl = "http://localhost:$Port"
$openAiBaseUrl = "$lmStudioUrl/v1"
$defaultApiKey = "lm-studio"

function Get-EnvValue {
    param([string]$Name)

    foreach ($scope in @("Process", "User", "Machine")) {
        $value = [Environment]::GetEnvironmentVariable($Name, $scope)
        if ($value) {
            return @{ Value = $value; Scope = $scope }
        }
    }

    return $null
}

function Format-EnvValue {
    param(
        [string]$Name,
        [string]$Value
    )

    if ($Name -match "KEY|TOKEN|SECRET") {
        return "<hidden>"
    }
    return $Value
}

function Set-EnvValue {
    param(
        [string]$Name,
        [string]$Value,
        [switch]$PersistValue
    )

    $existing = Get-EnvValue -Name $Name
    if (-not $Force -and $existing) {
        if (-not [Environment]::GetEnvironmentVariable($Name, "Process")) {
            Set-Item -Path "Env:$Name" -Value $existing.Value
        }
        Write-Host "[skip] $Name already set in $($existing.Scope) (use -Force to override)" -ForegroundColor Yellow
        return
    }

    Set-Item -Path "Env:$Name" -Value $Value
    $displayValue = Format-EnvValue -Name $Name -Value $Value
    Write-Host "[set] $Name=$displayValue" -ForegroundColor Green

    if ($PersistValue) {
        [Environment]::SetEnvironmentVariable($Name, $Value, "User")
        Write-Host "[persist] $Name saved to user environment" -ForegroundColor Cyan
    }
}

Write-Host "LM Studio URL: $lmStudioUrl" -ForegroundColor Gray
Write-Host "OpenAI Base URL: $openAiBaseUrl" -ForegroundColor Gray

Set-EnvValue -Name "LM_STUDIO_URL" -Value $lmStudioUrl -PersistValue:$Persist
Set-EnvValue -Name "OPENAI_BASE_URL" -Value $openAiBaseUrl -PersistValue:$Persist

$existingKey = Get-EnvValue -Name "OPENAI_API_KEY"
if ($existingKey -and -not $Force) {
    if (-not [Environment]::GetEnvironmentVariable("OPENAI_API_KEY", "Process")) {
        Set-Item -Path "Env:OPENAI_API_KEY" -Value $existingKey.Value
    }
    Write-Host "[skip] OPENAI_API_KEY already set in $($existingKey.Scope)" -ForegroundColor Yellow
} else {
    Set-EnvValue -Name "OPENAI_API_KEY" -Value $defaultApiKey -PersistValue:$PersistApiKey
    if ($Persist -and -not $PersistApiKey) {
        Write-Host "[warn] OPENAI_API_KEY not persisted (use -PersistApiKey to save)" -ForegroundColor Yellow
    }
}

if ($Model) {
    Set-EnvValue -Name "OPENAI_MODEL" -Value $Model -PersistValue:$Persist
}

if ($StartServer) {
    $lmsCommand = Get-Command lms -ErrorAction SilentlyContinue
    if (-not $lmsCommand) {
        Write-Host "[warn] 'lms' CLI not found. Start LM Studio server manually." -ForegroundColor Yellow
    } else {
        Write-Host "Starting LM Studio server on port $Port..." -ForegroundColor Cyan
        Start-Process -FilePath $lmsCommand.Source -ArgumentList "server", "start", "--port", $Port | Out-Null
    }
}

Write-Host "Tip: Update .env with the same values if needed." -ForegroundColor Gray
