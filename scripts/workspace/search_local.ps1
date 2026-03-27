param(
    [Parameter(Mandatory = $true)]
    [string]$Query,
    [int]$Threads = 1,
    [string]$MaxFileSize = "1M",
    [switch]$AllRepos,
    [string[]]$Repo,
    [ValidateRange(1, 100)]
    [int]$MaxRepos = 1
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$reposFile = Join-Path $repoRoot "config\workspace\repos.txt"

if ($PSVersionTable.PSVersion.Major -ge 7) {
    $PSNativeCommandUseErrorActionPreference = $false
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

function Resolve-RgBinary {
    $rgCmd = Get-Command rg -ErrorAction SilentlyContinue
    if ($rgCmd) {
        return $rgCmd.Source
    }

    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Microsoft VS Code\resources\app\node_modules\@vscode\ripgrep\bin\rg.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Kiro\resources\app\node_modules\@vscode\ripgrep\bin\rg.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Cursor\resources\app\node_modules\@vscode\ripgrep\bin\rg.exe")
    )

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    return $null
}

function Resolve-PythonBinary {
    param([string]$RepoRootPath)

    $candidates = @(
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

function Load-RepoRegistry {
    param(
        [string]$RegistryPath,
        [string]$PythonBin
    )

    if (-not (Test-Path $RegistryPath)) {
        if (-not $PythonBin) {
            throw "Repo registry missing and no Python runtime found to generate it."
        }
        Write-Host "[info] repos registry missing; generating workspace profile..." -ForegroundColor Yellow
        $exitCode = Invoke-PythonCommand -PythonBin $PythonBin -Arguments @((Join-Path $PSScriptRoot "apply_hybrid_repo_profile.py"))
        if ($exitCode -ne 0) {
            throw "Failed to generate repo registry with apply_hybrid_repo_profile.py (exit=$exitCode)."
        }
    }

    if (-not (Test-Path $RegistryPath)) {
        throw "Repo registry missing after profile generation: $RegistryPath"
    }

    $entries = Get-Content $RegistryPath |
        Where-Object { $_ -and -not $_.TrimStart().StartsWith("#") } |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ }

    if ($entries.Count -eq 0) {
        throw "Repo registry is empty: $RegistryPath"
    }

    return $entries
}

function Select-TargetRepos {
    param([string[]]$Repos)

    $targets = New-Object System.Collections.Generic.List[string]

    if ($Repo -and $Repo.Count -gt 0) {
        foreach ($selector in $Repo) {
            $needle = $selector.Trim()
            if (-not $needle) {
                continue
            }

            $matched = $false
            foreach ($candidate in $Repos) {
                $leaf = Split-Path -Leaf $candidate
                if ($candidate -ieq $needle -or $leaf -ieq $needle) {
                    if (-not $targets.Contains($candidate)) {
                        [void]$targets.Add($candidate)
                    }
                    $matched = $true
                }
            }

            if (-not $matched) {
                $explicitCandidates = @($needle, (Join-Path $repoRoot $needle))
                foreach ($explicit in $explicitCandidates) {
                    $resolved = Resolve-Path -LiteralPath $explicit -ErrorAction SilentlyContinue
                    if (-not $resolved) {
                        continue
                    }

                    $resolvedPath = $resolved.Path
                    if (Test-Path -LiteralPath (Join-Path $resolvedPath ".git")) {
                        if (-not $targets.Contains($resolvedPath)) {
                            [void]$targets.Add($resolvedPath)
                            Write-Host "[scope] using explicit repo path outside registry: $resolvedPath" -ForegroundColor DarkGray
                        }
                        $matched = $true
                        break
                    }
                }
            }

            if (-not $matched) {
                Write-Host "[warn] repo selector not found in registry or local repo paths: $needle" -ForegroundColor Yellow
            }
        }

        return $targets
    }

    if ($AllRepos) {
        foreach ($candidate in $Repos) {
            [void]$targets.Add($candidate)
        }
        return $targets
    }

    $limit = [Math]::Min($MaxRepos, $Repos.Count)
    if ($limit -lt $Repos.Count) {
        Write-Host "[scope] safe mode scanning $limit/$($Repos.Count) repo(s). Use -AllRepos for cross-repo scan." -ForegroundColor DarkGray
    }

    for ($i = 0; $i -lt $limit; $i++) {
        [void]$targets.Add($Repos[$i])
    }

    return $targets
}

$rgBin = Resolve-RgBinary
if (-not $rgBin) {
    Write-Host "[warn] rg not found in PATH; falling back to git grep (tracked files only)." -ForegroundColor Yellow
}

$pythonBin = Resolve-PythonBinary -RepoRootPath $repoRoot
$registeredRepos = Load-RepoRegistry -RegistryPath $reposFile -PythonBin $pythonBin
$targetRepos = Select-TargetRepos -Repos $registeredRepos |
    Where-Object { Test-Path $_ }

if (-not $targetRepos -or $targetRepos.Count -eq 0) {
    throw "No target repos resolved. Check config/workspace/repos.txt and selector parameters."
}

foreach ($repo in $targetRepos) {
    Write-Host "[rg] $repo" -ForegroundColor DarkGray

    if ($rgBin) {
        $args = @(
            "--line-number",
            "--hidden",
            "--no-heading",
            "--glob", "!**/.git/**",
            "--threads", "$Threads",
            "--max-filesize", "$MaxFileSize",
            "--",
            "$Query",
            "$repo"
        )

        & $rgBin @args
        $exitCode = $LASTEXITCODE
        if ($exitCode -gt 1) {
            Write-Host "[warn] rg failed in $repo (exit=$exitCode)" -ForegroundColor Yellow
        }
        continue
    }

    if (Test-Path (Join-Path $repo ".git")) {
        git -C $repo grep -n -- $Query
        $exitCode = $LASTEXITCODE
        if ($exitCode -gt 1) {
            Write-Host "[warn] git grep failed in $repo (exit=$exitCode)" -ForegroundColor Yellow
        }
    }
}
