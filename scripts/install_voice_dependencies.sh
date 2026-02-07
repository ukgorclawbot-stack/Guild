#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PATH="${VENV_PATH:-$REPO_ROOT/.venv-voice}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "python3 not found. Install Python 3 and re-run."
  exit 1
fi

if [[ ! -d "$VENV_PATH" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_PATH"
fi

source "$VENV_PATH/bin/activate"
python -m pip install --upgrade pip

if command -v apt-get >/dev/null 2>&1; then
  if command -v sudo >/dev/null 2>&1; then
    if sudo -n true >/dev/null 2>&1; then
      sudo apt-get update
      sudo apt-get install -y ffmpeg espeak portaudio19-dev libasound2-dev
    else
      echo "sudo available but requires a password; skipping system package install."
    fi
  else
    echo "sudo not available; skipping system package install."
  fi
else
  echo "apt-get not found. Install ffmpeg, espeak, portaudio, and ALSA dev packages via your package manager."
fi

python -m pip install pyttsx3 SpeechRecognition
python -m pip install pyaudio simpleaudio || true

echo "Optional: install vosk for offline ASR: python -m pip install vosk"
echo "Venv: $VENV_PATH"
echo "Done."
