# Local/cloud LLM routing helper

param(
    [int]$Port = 1234,
    [string]$Model,
    [string]$FallbackModel,
    [int]$CpuThreshold = 75,
    [int]$MemoryThreshold = 85,
    [int]$GpuUtilThreshold = 75,
    [int]$GpuMemoryThreshold = 85,
    [switch]$SkipGpuCheck,
    [bool]$PreferLocal = $true
)

$lmStudioUrl = "http://localhost:$Port"
$openAiBaseUrl = "$lmStudioUrl/v1"

if (-not $Model) {
    $Model = $env:OPENAI_MODEL
}
if (-not $FallbackModel) {
    $FallbackModel = $env:OPENAI_FALLBACK_MODEL
}

function Get-LocalLoad {
    $cpuSamples = Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average
    $cpuLoad = if ($cpuSamples.Average -ne $null) { [math]::Round($cpuSamples.Average, 2) } else { 0 }

    $os = Get-CimInstance Win32_OperatingSystem
    $totalMemMb = if ($os.TotalVisibleMemorySize) { $os.TotalVisibleMemorySize / 1024 } else { 0 }
    $freeMemMb = if ($os.FreePhysicalMemory) { $os.FreePhysicalMemory / 1024 } else { 0 }
    $memUsedPct = if ($totalMemMb -gt 0) {
        [math]::Round((1 - ($freeMemMb / $totalMemMb)) * 100, 2)
    } else {
        0
    }

    return @{ Cpu = $cpuLoad; Memory = $memUsedPct }
}

function Get-GpuLoad {
    $nvidiaSmi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if (-not $nvidiaSmi) {
        return $null
    }

    try {
        $output = & $nvidiaSmi.Source --query-gpu=utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits 2>$null
        if (-not $output) {
            return $null
        }

        $rows = @()
        $lines = if ($output -is [string]) { $output -split "`r?`n" } else { $output }
        foreach ($line in $lines) {
            if ([string]::IsNullOrWhiteSpace($line)) {
                continue
            }
            $parts = $line -split ","
            if ($parts.Count -lt 3) {
                continue
            }
            $util = 0.0
            $memUsed = 0.0
            $memTotal = 0.0
            if (-not [double]::TryParse($parts[0].Trim(), [ref]$util)) {
                continue
            }
            if (-not [double]::TryParse($parts[1].Trim(), [ref]$memUsed)) {
                continue
            }
            if (-not [double]::TryParse($parts[2].Trim(), [ref]$memTotal)) {
                continue
            }
            $memPct = if ($memTotal -gt 0) { ($memUsed / $memTotal) * 100 } else { 0 }
            $rows += [pscustomobject]@{ Util = $util; MemoryPct = $memPct }
        }

        if (-not $rows) {
            return $null
        }

        $avgUtil = ($rows | Measure-Object -Property Util -Average).Average
        $avgMem = ($rows | Measure-Object -Property MemoryPct -Average).Average
        return @{ Util = [math]::Round($avgUtil, 2); Memory = [math]::Round($avgMem, 2); Count = $rows.Count }
    } catch {
        return $null
    }
}

function Test-LocalModel {
    param([string]$Name)

    if (-not $Name) {
        return $false
    }

    if ($Name -match "gpt-oss") {
        return $true
    }

    return $Name.Contains("/")
}

$load = Get-LocalLoad
$cpuLoad = $load.Cpu
$memUsed = $load.Memory
$gpuLoad = $null
if (-not $SkipGpuCheck) {
    $gpuLoad = Get-GpuLoad
}

$useLocal = $PreferLocal
$reasons = @()
if ($PreferLocal) {
    if ($cpuLoad -ge $CpuThreshold -or $memUsed -ge $MemoryThreshold) {
        $useLocal = $false
        $reasons += "cpu/memory"
    }
    if ($gpuLoad) {
        if ($gpuLoad.Util -ge $GpuUtilThreshold -or $gpuLoad.Memory -ge $GpuMemoryThreshold) {
            $useLocal = $false
            $reasons += "gpu"
        }
    }
}

$gpuMessage = if ($gpuLoad) { "GPU $($gpuLoad.Util)%/$($gpuLoad.Memory)%" } else { "GPU n/a" }
$reasonMessage = if ($reasons.Count -gt 0) { " (${reasons} high)" } else { "" }
$routeReason = if ($useLocal) { "ok" } elseif ($reasons.Count -gt 0) { $reasons -join " & " } else { "threshold" }

$env:AAS_LLM_ROUTE_STATUS = if ($useLocal) { "local" } else { "cloud" }
$env:AAS_LLM_ROUTE_REASON = $routeReason
$env:AAS_LLM_ROUTE_CPU = "$cpuLoad"
$env:AAS_LLM_ROUTE_MEMORY = "$memUsed"
if ($gpuLoad) {
    $env:AAS_LLM_ROUTE_GPU = "$($gpuLoad.Util)"
    $env:AAS_LLM_ROUTE_GPU_MEMORY = "$($gpuLoad.Memory)"
} else {
    Remove-Item Env:AAS_LLM_ROUTE_GPU -ErrorAction SilentlyContinue
    Remove-Item Env:AAS_LLM_ROUTE_GPU_MEMORY -ErrorAction SilentlyContinue
}

if ($useLocal) {
    $env:OPENAI_BASE_URL = $openAiBaseUrl
    $env:LM_STUDIO_URL = $lmStudioUrl
    if ($Model) {
        $env:OPENAI_MODEL = $Model
    }
    Write-Host "[route] local (CPU $cpuLoad%, Memory $memUsed%, $gpuMessage)" -ForegroundColor Green
} else {
    Remove-Item Env:OPENAI_BASE_URL -ErrorAction SilentlyContinue
    Remove-Item Env:LM_STUDIO_URL -ErrorAction SilentlyContinue

    if ($FallbackModel) {
        $env:OPENAI_MODEL = $FallbackModel
    } else {
        $currentModel = $env:OPENAI_MODEL
        if (Test-LocalModel -Name $currentModel) {
            Remove-Item Env:OPENAI_MODEL -ErrorAction SilentlyContinue
            Write-Host "[warn] OPENAI_MODEL cleared; set OPENAI_FALLBACK_MODEL for cloud" -ForegroundColor Yellow
        }
    }

    Write-Host "[route] cloud$reasonMessage (CPU $cpuLoad%, Memory $memUsed%, $gpuMessage)" -ForegroundColor Yellow
}
