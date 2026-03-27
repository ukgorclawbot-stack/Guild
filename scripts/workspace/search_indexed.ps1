param(
    [Parameter(Mandatory = $true)]
    [string]$Query,
    [string]$IndexDir,
    [switch]$FallbackAllRepos,
    [string]$PythonExe
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $IndexDir) {
    $IndexDir = Join-Path $repoRoot "artifacts\search-index"
}

$sqliteSearcher = Join-Path $repoRoot "scripts\workspace\search_sqlite_index.py"
$sqliteDb = Join-Path $IndexDir "aas_index.db"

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

$zoektCmd = Get-Command zoekt -ErrorAction SilentlyContinue
if (-not $zoektCmd) {
    $local = Join-Path $repoRoot "tools\search-index\bin\zoekt.exe"
    if (Test-Path $local) {
        $zoektCmd = Get-Item $local
    }
}

$indexFiles = @()

if (Test-Path $IndexDir) {
    $indexFiles = Get-ChildItem -Path $IndexDir -Filter "*.zoekt" -ErrorAction SilentlyContinue
}

if ($zoektCmd -and $indexFiles.Count -gt 0) {
    Write-Host "[zoekt] querying indexed search" -ForegroundColor DarkGray
    & $zoektCmd -index $IndexDir $Query
    if ($LASTEXITCODE -eq 0) {
        return
    }

    Write-Host "[info] zoekt returned no results, using scoped rg" -ForegroundColor Yellow
} else {
    Write-Host "[info] zoekt index unavailable" -ForegroundColor Yellow
}

if (Test-Path $sqliteDb) {
    if ($pythonBin) {
        Write-Host "[sqlite] querying fallback index" -ForegroundColor DarkGray
        $sqliteExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments @($sqliteSearcher, "--index-file", $sqliteDb, "--query", $Query)
        if ($sqliteExitCode -eq 0) {
            return
        }

        if ($sqliteExitCode -eq 2) {
            Write-Host "[info] sqlite index returned no results, using scoped rg" -ForegroundColor Yellow
        } else {
            Write-Host "[warn] sqlite index query failed, using scoped rg" -ForegroundColor Yellow
        }
    } else {
        Write-Host "[warn] sqlite index exists but no Python runtime is available; using scoped rg fallback" -ForegroundColor Yellow
    }
}

if ($FallbackAllRepos) {
    Write-Host "[info] indexed backend unavailable; falling back to local scan across all registered repos" -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "search_local.ps1") -Query $Query -AllRepos
} else {
    Write-Host "[info] indexed backend unavailable; falling back to primary repo only (use -FallbackAllRepos for cross-repo scan)" -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "search_local.ps1") -Query $Query
}
