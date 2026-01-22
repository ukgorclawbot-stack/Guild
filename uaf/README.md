# Unified Agent Framework (UAF)

Phase 1 scaffold for consolidating agent orchestration across AAS.

## Layout

- `orchestrator.py` — core routing stub (non-breaking placeholder)
- `merlin_core.py` — Merlin bridge to UAF
- `config.schema.json` — minimal config schema for future expansion

## Notes

- This is intentionally light to avoid breaking existing Merlin/OpenCode flows.
- Future phases will wire real adapters (LM Studio, Copilot, OpenAI, Gemini, etc.).
