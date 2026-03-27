param(
    [switch]$InstallScheduler,
    [string]$StartTime = "02:15",
    [switch]$SkipIndexBuild,
    [switch]$DiscoverSiblings,
    [switch]$IncludeSubmodules,
    [string[]]$Repo,
    [string]$ReposFile,
    [switch]$PropagateIgnoreBlocks,
    [switch]$SkipScopeValidation,
    [string]$PythonExe
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$applyScript = Join-Path $PSScriptRoot "apply_hybrid_repo_profile.py"
$scopeValidatorScript = Join-Path $PSScriptRoot "validate_repo_scope.py"

function Invoke-PythonCommand {
    param(
        [string]$PythonBin,
        [string[]]$Arguments,
        [switch]$Quiet
    )

    $stdoutPath = [System.IO.Path]::GetTempFileName()
    $stderrPath = [System.IO.Path]::GetTempFileName()
    $escapedArgs = @()
    foreach ($arg in $Arguments) {
        if ($null -eq $arg) {
            continue
        }
        $text = [string]$arg
        if ($text -match '[\s"]') {
            $text = '"' + ($text.Replace('"', '\"')) + '"'
        }
        $escapedArgs += $text
    }
    $argumentLine = ($escapedArgs -join " ")
    try {
        $proc = Start-Process `
            -FilePath $PythonBin `
            -ArgumentList $argumentLine `
            -NoNewWindow `
            -Wait `
            -PassThru `
            -RedirectStandardOutput $stdoutPath `
            -RedirectStandardError $stderrPath `
            -ErrorAction Stop

        if (-not $Quiet) {
            $stdout = Get-Content -LiteralPath $stdoutPath -Raw -ErrorAction SilentlyContinue
            $stderr = Get-Content -LiteralPath $stderrPath -Raw -ErrorAction SilentlyContinue
            if ($stdout) {
                Write-Host $stdout.TrimEnd()
            }
            if ($stderr) {
                Write-Host $stderr.TrimEnd()
            }
        }

        return [int]$proc.ExitCode
    } catch {
        if (-not $Quiet) {
            Write-Host "[warn] failed to run python command: $($_.Exception.Message)" -ForegroundColor Yellow
        }
        return 9009
    } finally {
        Remove-Item -LiteralPath $stdoutPath -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $stderrPath -ErrorAction SilentlyContinue
    }
}

function Test-PythonBinary {
    param([string]$PythonBin)
    $exitCode = Invoke-PythonCommand -PythonBin $PythonBin -Arguments @("--version") -Quiet
    return ($exitCode -eq 0)
}

function Resolve-PythonBinary {
    param(
        [string]$RepoRootPath,
        [string]$PreferredPython
    )

    $candidates = @()
    if ($PreferredPython) {
        $candidates += $PreferredPython
    }

    $candidates += @(
        (Join-Path $RepoRootPath ".venv\Scripts\python.exe"),
        (Join-Path $RepoRootPath ".venv_win\Scripts\python.exe"),
        (Join-Path $RepoRootPath ".venv-local-agent\Scripts\python.exe"),
        "python",
        "python.exe",
        "py",
        "py.exe"
    )

    foreach ($candidate in $candidates) {
        $resolved = $null
        if (Test-Path $candidate) {
            $resolved = (Resolve-Path -LiteralPath $candidate -ErrorAction SilentlyContinue).Path
        } else {
            $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
            if ($cmd) {
                $resolved = $cmd.Source
            }
        }

        if (-not $resolved) {
            continue
        }

        if (Test-PythonBinary -PythonBin $resolved) {
            return $resolved
        }
    }

    return $null
}

$pythonBin = Resolve-PythonBinary -RepoRootPath $repoRoot -PreferredPython $PythonExe
if (-not $pythonBin) {
    throw "No Python runtime found. Install Python or pass -PythonExe."
}

Write-Host "[1/3] Applying workspace scope profile" -ForegroundColor Cyan
$applyArgs = @()
if ($DiscoverSiblings) {
    $applyArgs += "--discover-siblings"
}
if ($IncludeSubmodules) {
    $applyArgs += "--include-submodules"
}
if ($ReposFile) {
    $applyArgs += "--repos-file"
    $applyArgs += $ReposFile
}
if ($Repo) {
    foreach ($repoArg in $Repo) {
        $applyArgs += "--repo"
        $applyArgs += $repoArg
    }
}
if ($PropagateIgnoreBlocks) {
    $applyArgs += "--propagate-ignore-blocks"
}

$applyInvokeArgs = @($applyScript) + $applyArgs
$applyExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments $applyInvokeArgs
if ($applyExitCode -ne 0) {
    throw "apply_hybrid_repo_profile.py failed (exit=$applyExitCode)."
}

if (-not $SkipScopeValidation -and (Test-Path $scopeValidatorScript)) {
    Write-Host "[scope] Validating repo registry scope" -ForegroundColor Cyan
    $scopeReport = Join-Path $repoRoot "artifacts\diagnostics\repo_scope_validation.json"
    $scopeArgs = @($scopeValidatorScript, "--require-primary", "--json-out", $scopeReport)

    $isWidened = $DiscoverSiblings -or $IncludeSubmodules -or (($Repo -ne $null) -and $Repo.Count -gt 0) -or (-not [string]::IsNullOrWhiteSpace($ReposFile))
    if ($isWidened) {
        $scopeArgs += @("--max-repos", "250", "--allow-any")
    } else {
        $scopeArgs += @("--max-repos", "1")
    }

    $scopeExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments $scopeArgs
    if ($scopeExitCode -ne 0) {
        throw "validate_repo_scope.py failed (exit=$scopeExitCode)."
    }
    Write-Host "[scope] Validation report: $scopeReport" -ForegroundColor DarkGray
} elseif ($SkipScopeValidation) {
    Write-Host "[scope] Scope validation skipped by flag" -ForegroundColor Yellow
}

if (-not $SkipIndexBuild) {
    Write-Host "[2/3] Building search index" -ForegroundColor Cyan
    $indexArgs = @()
    if ($pythonBin) {
        $indexArgs += "-PythonExe"
        $indexArgs += $pythonBin
    }
    & (Join-Path $PSScriptRoot "index_build.ps1") @indexArgs
} else {
    Write-Host "[2/3] Skipped index build" -ForegroundColor Yellow
}

if ($InstallScheduler) {
    Write-Host "[3/3] Installing nightly scheduler" -ForegroundColor Cyan
    & (Join-Path $PSScriptRoot "install_index_scheduler.ps1") -StartTime $StartTime
} else {
    Write-Host "[3/3] Scheduler unchanged (use -InstallScheduler to enable)" -ForegroundColor Yellow
}

Write-Host "Hybrid rollout complete." -ForegroundColor Green
