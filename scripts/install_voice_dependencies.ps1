$ErrorActionPreference = "Stop"

function Get-PipCommand {
    if ($env:VOICE_PYTHON -and (Test-Path $env:VOICE_PYTHON)) {
        return @($env:VOICE_PYTHON, "-m", "pip")
    }
    if ($env:PYTHON_BIN -and (Test-Path $env:PYTHON_BIN)) {
        return @($env:PYTHON_BIN, "-m", "pip")
    }
    $condaVoice = Join-Path $env:LOCALAPPDATA "Programs\Miniconda3\envs\voice\python.exe"
    if (Test-Path $condaVoice) {
        return @($condaVoice, "-m", "pip")
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return @("py", "-3", "-m", "pip")
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return @("python", "-m", "pip")
    }
    if (Get-Command pip -ErrorAction SilentlyContinue) {
        return @("pip")
    }
    throw "Python/pip not found. Install Python 3 and re-run."
}

$pip = Get-PipCommand
Write-Host "Using pip command: $($pip -join ' ')"

function Invoke-Pip {
    param([string[]]$Args)
    if ($pip.Count -gt 1) {
        & $pip[0] @($pip[1..($pip.Length - 1)]) @Args
    } else {
        & $pip[0] @Args
    }
}

Invoke-Pip @("install", "--upgrade", "pip")

$packages = @(
    "pyttsx3",
    "SpeechRecognition",
    "pyaudio",
    "simpleaudio"
)

try {
    Invoke-Pip (@("install") + $packages)
} catch {
    Write-Warning "pip install failed. Attempting pipwin for PyAudio..."
    Invoke-Pip @("install", "pipwin")
    if (Get-Command pipwin -ErrorAction SilentlyContinue) {
        pipwin install pyaudio
    } else {
        Write-Warning "pipwin not available in PATH. Try `python -m pip install pipwin` then `pipwin install pyaudio`."
    }
}

Write-Host "Optional system tools:"
Write-Host "  - ffmpeg (for MP3/OGG/FLAC output): winget install Gyan.FFmpeg"
Write-Host "  - espeak (fallback TTS): choco install espeak"
Write-Host "Done."
