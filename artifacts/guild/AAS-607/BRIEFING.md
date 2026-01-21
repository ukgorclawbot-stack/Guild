# Quest Briefing: AAS-607

## whisper.cpp Local STT Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Enable offline speech-to-text for Merlin chat on desktop and mobile clients.

## Scope
- Capabilities: assistant.audio.transcribe.v1
- Contracts: audio-transcription.v1
- Plugin: `plugins/stt_local`

## MVP Slice
Push-to-talk capture -> local transcription -> Merlin chat input.

## Milestones
- M1: Local STT runner + transcription contract.
- M2: Desktop integration (Tauri).
- M3: Android integration + model selection.

## Risks / Dependencies
- CPU usage and model size.
- Mobile packaging complexity.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
