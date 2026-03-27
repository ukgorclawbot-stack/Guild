param(
    [ValidateRange(1, 500)]
    [int]$MaxRepoScope = 1,
    [switch]$SkipApplyProfile,
    [switch]$DiscoverSiblings,
    [switch]$IncludeSubmodules,
    [string[]]$Repo,
    [string]$ReposFile,
    [switch]$PropagateIgnoreBlocks,
    [string[]]$AllowRepo,
    [switch]$AllowAny,
    [switch]$StrictExists,
    [switch]$SkipHealth,
    [switch]$FailOnHealthIssues,
    [string]$PythonExe
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$applyProfileScript = Join-Path $PSScriptRoot "apply_hybrid_repo_profile.py"
$validatorScript = Join-Path $PSScriptRoot "validate_repo_scope.py"
$healthScript = Join-Path $repoRoot "scripts\agentic_health.ps1"
$reposFilePath = Join-Path $repoRoot "config\workspace\repos.txt"
$scopeReport = Join-Path $repoRoot "artifacts\diagnostics\repo_scope_validation_preflight.json"

function Invoke-PythonCommand {
    param(
        [string]$PythonBin,
        [string[]]$Arguments,
        [switch]$QuietOutput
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

        if (-not $QuietOutput) {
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
        if (-not $QuietOutput) {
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
    $exitCode = Invoke-PythonCommand -PythonBin $PythonBin -Arguments @("--version") -QuietOutput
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

if (-not (Test-Path $validatorScript)) {
    throw "Scope validator script missing: $validatorScript"
}

if (-not $SkipApplyProfile) {
    Write-Host "[1/3] Applying workspace profile" -ForegroundColor Cyan
    if (-not (Test-Path $applyProfileScript)) {
        throw "Profile apply script missing: $applyProfileScript"
    }

    $applyArgs = @($applyProfileScript)
    if ($DiscoverSiblings) {
        $applyArgs += "--discover-siblings"
    }
    if ($IncludeSubmodules) {
        $applyArgs += "--include-submodules"
    }
    if ($Repo) {
        foreach ($repoArg in $Repo) {
            $applyArgs += "--repo"
            $applyArgs += $repoArg
        }
    }
    if (-not [string]::IsNullOrWhiteSpace($ReposFile)) {
        $applyArgs += "--repos-file"
        $applyArgs += $ReposFile
    }
    if ($PropagateIgnoreBlocks) {
        $applyArgs += "--propagate-ignore-blocks"
    }

    $applyExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments $applyArgs
    if ($applyExitCode -ne 0) {
        throw "apply_hybrid_repo_profile.py failed (exit=$applyExitCode)."
    }
} else {
    Write-Host "[1/3] Skipped profile apply" -ForegroundColor Yellow
}

Write-Host "[2/3] Validating repo scope (max_repos=$MaxRepoScope)" -ForegroundColor Cyan
$scopeArgs = @(
    $validatorScript,
    "--repo-root", $repoRoot,
    "--repos-file", $reposFilePath,
    "--require-primary",
    "--max-repos", "$MaxRepoScope",
    "--json-out", $scopeReport
)
if ($AllowAny) {
    $scopeArgs += "--allow-any"
}
if ($StrictExists) {
    $scopeArgs += "--strict-exists"
}
if ($AllowRepo) {
    foreach ($allowItem in $AllowRepo) {
        $scopeArgs += "--allow"
        $scopeArgs += $allowItem
    }
}

$scopeExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments $scopeArgs
if ($scopeExitCode -ne 0) {
    throw "validate_repo_scope.py failed (exit=$scopeExitCode)."
}
Write-Host "[scope] Validation report: $scopeReport" -ForegroundColor DarkGray

if (-not $SkipHealth) {
    Write-Host "[3/3] Health summary" -ForegroundColor Cyan
    if (-not (Test-Path $healthScript)) {
        throw "Health script missing: $healthScript"
    }

    $healthOutput = & $healthScript -Quiet -MaxRepoScope $MaxRepoScope
    if ($healthOutput) {
        Write-Host $healthOutput
        if ($FailOnHealthIssues -and ($healthOutput -match "AAS_HEALTH NEEDS_ACTION")) {
            throw "agentic_health reported NEEDS_ACTION."
        }
    }
} else {
    Write-Host "[3/3] Skipped health summary" -ForegroundColor Yellow
}

Write-Host "Scope preflight complete." -ForegroundColor Green
