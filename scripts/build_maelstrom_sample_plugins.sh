#!/usr/bin/env bash
set -euo pipefail

CONFIGURATION="${1:-Debug}"
RUNTIME_ROOT="${2:-}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIVE_PROJECT="$REPO_ROOT/Maelstrom/plugins/SampleLiveBackendPlugin/SampleLiveBackendPlugin.csproj"
REPLAY_PROJECT="$REPO_ROOT/Maelstrom/plugins/SampleReplayAnalyzerPlugin/SampleReplayAnalyzerPlugin.csproj"

if [[ ! -f "$LIVE_PROJECT" ]]; then
  echo "Live backend project not found: $LIVE_PROJECT"
  exit 1
fi
if [[ ! -f "$REPLAY_PROJECT" ]]; then
  echo "Replay analyzer project not found: $REPLAY_PROJECT"
  exit 1
fi

dotnet build "$LIVE_PROJECT" -c "$CONFIGURATION" -p:EnableWindowsTargeting=true
dotnet build "$REPLAY_PROJECT" -c "$CONFIGURATION" -p:EnableWindowsTargeting=true

if [[ -z "$RUNTIME_ROOT" ]]; then
  RUNTIME_ROOT="$REPO_ROOT/Maelstrom/src/ProjectMaelstrom/bin/$CONFIGURATION/net8.0-windows"
fi

LIVE_DLL="$REPO_ROOT/Maelstrom/plugins/SampleLiveBackendPlugin/bin/$CONFIGURATION/net8.0-windows/SampleLiveBackendPlugin.dll"
REPLAY_DLL="$REPO_ROOT/Maelstrom/plugins/SampleReplayAnalyzerPlugin/bin/$CONFIGURATION/net9.0-windows10.0.22621.0/SampleReplayAnalyzerPlugin.dll"
REPLAY_MANIFEST="$REPO_ROOT/Maelstrom/plugins/SampleReplayAnalyzerPlugin/plugin.manifest.json"

if [[ ! -f "$LIVE_DLL" ]]; then
  echo "Live backend DLL not found: $LIVE_DLL"
  exit 1
fi
if [[ ! -f "$REPLAY_DLL" ]]; then
  echo "Replay analyzer DLL not found: $REPLAY_DLL"
  exit 1
fi
if [[ ! -f "$REPLAY_MANIFEST" ]]; then
  echo "Replay analyzer manifest not found: $REPLAY_MANIFEST"
  exit 1
fi

LIVE_DEST="$RUNTIME_ROOT/plugins/live-backends"
REPLAY_DEST="$RUNTIME_ROOT/Scripts/.cache/plugins/SampleReplayAnalyzer"

mkdir -p "$LIVE_DEST" "$REPLAY_DEST"

cp -f "$LIVE_DLL" "$LIVE_DEST/"
cp -f "$REPLAY_DLL" "$REPLAY_DEST/"
cp -f "$REPLAY_MANIFEST" "$REPLAY_DEST/"

echo "Installed live backend to: $LIVE_DEST"
echo "Installed replay analyzer to: $REPLAY_DEST"
