# LM Studio Local Agent Setup

Use this guide to route local tools and AAS to LM Studio's OpenAI-compatible server.

## Requirements
- LM Studio installed
- A model loaded in LM Studio

## Start LM Studio server
- UI: Enable the local server in LM Studio.
- CLI: `lms server start --port 1234`

## Environment variables
Set these in your shell or `.env` file:

```ini
OPENAI_BASE_URL=http://localhost:1234/v1
OPENAI_API_KEY=your-real-openai-key-or-placeholder
OPENAI_MODEL=your-model-id
LM_STUDIO_URL=http://localhost:1234
```

Notes:
- `OPENAI_BASE_URL` and `OPENAI_API_KEY` are used by most IDE tools.
- `LM_STUDIO_URL` is used by AAS services that speak directly to LM Studio.
- LM Studio ignores the key; keeping a real key enables cloud fallback.

## Helper script (Windows)
Run the setup script from the repo root:

```powershell
./scripts/setup_lm_studio.ps1 -StartServer -Model "your-model-id" -Persist
```

Flags:
- `-StartServer`: Starts LM Studio via the `lms` CLI if available.
- `-Model`: Sets `OPENAI_MODEL` for this session.
- `-Persist`: Saves variables to the user environment.
- `-PersistApiKey`: Saves `OPENAI_API_KEY` to the user environment.
- `-Force`: Overwrites existing env vars.

## Auto routing (local unless system load is high)
Use the routing helper to prefer LM Studio unless CPU or memory is high.

```powershell
./scripts/route_llm.ps1 -Model "openai/gpt-oss-20b" -FallbackModel "gpt-4o-mini"
```

Defaults:
- CPU threshold: 75%
- Memory threshold: 85%
- GPU util threshold: 75% (uses `nvidia-smi` when available)
- GPU memory threshold: 85%

Optional environment variables:
- `OPENAI_FALLBACK_MODEL`: Cloud model used when routing to OpenAI.
- `AAS_ROUTE_LLM`: Set to `false` to disable auto routing in `scripts/start_hub.ps1`.
- `AAS_ROUTE_LLM`: Also disables auto routing in `scripts/aas_orchestrator.py`.
- `AAS_LLM_ROUTE_CPU_THRESHOLD`: Override CPU threshold.
- `AAS_LLM_ROUTE_MEMORY_THRESHOLD`: Override memory threshold.
- `AAS_LLM_ROUTE_GPU_THRESHOLD`: Override GPU util threshold.
- `AAS_LLM_ROUTE_GPU_MEMORY_THRESHOLD`: Override GPU memory threshold.

The orchestrator writes the routing decision into `artifacts/bootstrap_report.json` as `llm_routing`.

Optional flags:
- `-SkipGpuCheck`: Disable GPU utilization checks.

## Tool notes
- Aider, Continue, Cursor, OpenCode: use `OPENAI_BASE_URL` + `OPENAI_API_KEY`.
- GitHub Copilot: cannot be redirected to local models.
- JetBrains AI Assistant: cannot be redirected; use Continue plugin instead.

## ChatGPT Pro note
ChatGPT Pro is UI-only. For API access, use an OpenAI API key (separate billing).

## Verify LM Studio
Open `http://localhost:1234/v1/models` in a browser or run:

```bash
curl http://localhost:1234/v1/models
```

## Common error: `Cannot truncate prompt with n_keep >= n_ctx`
This means the "keep" value is larger than or equal to the model context length.
Fixes:

- Lower **n_keep** in LM Studio (e.g., 0–256).
- Or increase **n_ctx** to the model’s maximum and keep `n_keep < n_ctx`.
- If using API requests, remove `n_keep` or set it to `0`.
- Start a fresh chat to clear oversized history.
