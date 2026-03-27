param(
    [string]$IndexDir,
    [int]$SqliteMaxFileSize = 500000,
    [string]$PythonExe
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$reposFile = Join-Path $repoRoot "config\workspace\repos.txt"
$sqliteBuilder = Join-Path $repoRoot "scripts\workspace\build_sqlite_index.py"
$applyProfileScript = Join-Path $PSScriptRoot "apply_hybrid_repo_profile.py"

if (-not $IndexDir) {
    $IndexDir = Join-Path $repoRoot "artifacts\search-index"
}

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

if (-not (Test-Path $reposFile)) {
    Write-Host "[info] repos registry missing; generating workspace profile..." -ForegroundColor Yellow
    $applyExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments @($applyProfileScript)
    if ($applyExitCode -ne 0) {
        throw "apply_hybrid_repo_profile.py failed while regenerating repos registry (exit=$applyExitCode)."
    }
}

$zoektIndex = Get-Command zoekt-index -ErrorAction SilentlyContinue
if (-not $zoektIndex) {
    $local = Join-Path $repoRoot "tools\search-index\bin\zoekt-index.exe"
    if (Test-Path $local) {
        $zoektIndex = Get-Item $local
    }
}

if (-not $zoektIndex) {
    Write-Host "[info] zoekt-index unavailable; building sqlite index instead" -ForegroundColor Yellow
    $sqliteDb = Join-Path $IndexDir "aas_index.db"

    # Ensure the file shrinks on rebuild.
    Remove-Item -Force -ErrorAction SilentlyContinue $sqliteDb
    Remove-Item -Force -ErrorAction SilentlyContinue "$sqliteDb-wal"
    Remove-Item -Force -ErrorAction SilentlyContinue "$sqliteDb-shm"

    $sqliteExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments @($sqliteBuilder, "--repos-file", $reposFile, "--index-file", $sqliteDb, "--max-file-size", "$SqliteMaxFileSize")
    if ($sqliteExitCode -ne 0) {
        throw "sqlite index build failed"
    }
    Write-Host "Index build complete: $sqliteDb" -ForegroundColor Green
    return
}

New-Item -ItemType Directory -Path $IndexDir -Force | Out-Null

$repos = Get-Content $reposFile |
    Where-Object { $_ -and -not $_.TrimStart().StartsWith("#") }

foreach ($repo in $repos) {
    if (-not (Test-Path $repo)) {
        continue
    }

    Write-Host "[index] $repo" -ForegroundColor DarkGray
    & $zoektIndex -index $IndexDir $repo
}

Write-Host "Index build complete: $IndexDir" -ForegroundColor Green
