# Local Agent Host

FastAPI HTTP + WebSocket host that exposes a local agent with shell execution, file ops, LM Studio proxying, and optional tunneling. Can run under the AAS hub or standalone via CLI.

## Features
- HTTP + WS API (`/health`, `/system/info`)
- Shell/tool execution (`/tool`, `/shell/run`)
- Filesystem ops (`/fs/*`) + stream read/write
- Queue-based command runner (`/queue/*`)
- LM Studio proxying (native v1 + OpenAI/Anthropic compat) with streaming support
- Generic LM Studio proxy (`/lmstudio/proxy`) over HTTP + WS
- AAS-managed inference backends (optional): start/switch a local OpenAI-compatible backend without LM Studio
- Tunnel providers: ngrok, cloudflared, tailscale

## Run

### With AAS Hub
Start the hub normally. The plugin auto-loads if `aiohttp`, `fastapi`, and `uvicorn` are available.

### Standalone
```bash
python -m plugins.local_agent_host.cli serve --host 127.0.0.1 --port 8031
```

### Windows helper scripts (on-demand tunnels)
From repo root:
```powershell
# Start the agent only
.\scripts\start_local_agent.ps1 -PythonExe "C:\Path\To\python.exe"

# Start a tunnel only when needed
.\scripts\start_local_agent_tunnel.ps1 -Provider ngrok
```

CMD equivalents:
```cmd
.\scripts\start_local_agent.cmd "C:\Path\To\python.exe"
.\scripts\start_local_agent_tunnel.cmd "C:\Path\To\python.exe" --provider ngrok
```

Note: `start_local_agent_with_tunnel.*` now only starts the agent and points you to the on-demand tunnel script.

## Quick Use
```bash
python -m plugins.local_agent_host.cli chat "hello" --stream
python -m plugins.local_agent_host.cli chat "hello" --ws --stream
python -m plugins.local_agent_host.cli tool "dir"
python -m plugins.local_agent_host.cli tool "dir" --ws

# Inference control-plane (AAS-managed backends)
python -m plugins.local_agent_host.cli inference-models-list --roots "C:\\Users\\aarog\\.lmstudio" --extensions ".gguf,.safetensors"
python -m plugins.local_agent_host.cli inference-models-recommend --purpose both --prefer small --roots "C:\\Users\\aarog\\.lmstudio" --extensions ".gguf"
python -m plugins.local_agent_host.cli inference-bootstrap --purpose both --prefer small --roots "C:\\Users\\aarog\\.lmstudio" --extensions ".gguf"  # plan only
python -m plugins.local_agent_host.cli inference-bootstrap --purpose both --prefer small --roots "C:\\Users\\aarog\\.lmstudio" --extensions ".gguf" --apply
python -m plugins.local_agent_host.cli inference-load --backend-type stub --model-id stub-model --wait-ready-sec 3
python -m plugins.local_agent_host.cli inference-active
python -m plugins.local_agent_host.cli inference-backends
```

## Parallel agents (single-host + multi-host)
Use the parallel runner to fan out tasks across one host or many:

```bash
python tools/parallel_agents/parallel_runner.py --config tools/parallel_agents/sample_single.json
python tools/parallel_agents/parallel_runner.py --config tools/parallel_agents/sample_multi.json
```

### LM Studio Compat CLI
```bash
python -m plugins.local_agent_host.cli openai-responses '{"model":"your-model","input":"hi"}'
python -m plugins.local_agent_host.cli openai-chat '{"model":"your-model","messages":[{"role":"user","content":"hi"}]}'
python -m plugins.local_agent_host.cli anthropic-messages '{"model":"your-model","messages":[{"role":"user","content":"hi"}]}'
```

Streaming + WS:
```bash
python -m plugins.local_agent_host.cli openai-responses '{"model":"your-model","input":"hi","stream":true}' --ws
python -m plugins.local_agent_host.cli anthropic-messages '{"model":"your-model","messages":[{"role":"user","content":"hi"}],"stream":true}' --stream
```


### OpenAI /v1 compatibility
Point OpenAI-compatible clients at the local agent host and use the same payloads.

Endpoints:
- `POST /v1/chat/completions`
- `POST /v1/responses`
- `POST /v1/embeddings`
- `GET /v1/models`

These endpoints proxy to LM Studio by default, but can be switched to an AAS-managed backend
via the inference control-plane endpoints (`/inference/*`).

### Inference backend control plane

Endpoints:
- `POST /inference/models/list`
- `POST /inference/models/load`
- `POST /inference/models/recommend`
- `POST /inference/models/bootstrap`
- `GET /inference/capabilities`
- `GET /inference/active`
- `POST /inference/active/clear`
- `POST /inference/backend/run`
- `POST /inference/backend/run-stub`
- `POST /inference/backend/activate`
- `GET /inference/backend/status/{backend_id}`
- `GET /inference/backend/list`
- `POST /inference/backend/stop`
- `POST /inference/backend/remove`

Logs:
- `GET /runtime/unit/logs/{unit_id}`
- `GET /runtime/unit/list`
- `GET /inference/backend/logs/{backend_id}`

Notes:
- `/inference/models/list` and `/inference/models/load` enforce `AAS_LOCAL_AGENT_ROOTS`.
- Use `AAS_LOCAL_AGENT_INFERENCE_STATE_FILE` to persist backend registry across restarts.

Example:
```bash
curl -s   -H "Authorization: Bearer $AAS_LOCAL_AGENT_TOKEN"   -H "Content-Type: application/json"   http://127.0.0.1:8031/v1/chat/completions   -d '{"model":"your-model","messages":[{"role":"user","content":"hi"}]}'
```

### Tunnel control
```bash
python -m plugins.local_agent_host.cli tunnel-start --provider ngrok
python -m plugins.local_agent_host.cli tunnel-start --provider tailscale --funnel
python -m plugins.local_agent_host.cli tunnel-status
python -m plugins.local_agent_host.cli tunnel-stop
```

WS tunnel control:
```bash
python -m plugins.local_agent_host.cli tunnel-start --provider ngrok --ws
python -m plugins.local_agent_host.cli tunnel-status --ws
python -m plugins.local_agent_host.cli tunnel-stop --ws
```

### Generic LM Studio proxy
```bash
python -m plugins.local_agent_host.cli proxy /models --method GET
python -m plugins.local_agent_host.cli proxy /chat --json '{"model":"your-model","messages":[{"role":"user","content":"hi"}]}' --stream
```

## WebSocket Types
Supported `type` values on `/ws`:
- `chat`
- `tool`
- `openai_responses` / `openai-responses`
- `openai_chat` / `openai-chat`
- `anthropic_messages` / `anthropic-messages`
- `proxy`
- `fs_read`, `fs_write`, `fs_list`, `fs_stat`, `fs_delete`, `fs_mkdir`
- `tunnel_start`, `tunnel_stop`, `tunnel_status`

## Config

### Core
- `AAS_LOCAL_AGENT_HOST` (default `127.0.0.1`)
- `AAS_LOCAL_AGENT_PORT` (default `8031`)
- `AAS_LOCAL_AGENT_TOKEN` (optional auth token)
- `AAS_LOCAL_AGENT_ALLOW_SHELL` (default `true`)
- `AAS_LOCAL_AGENT_READ_ONLY` (default `false`)
- `AAS_LOCAL_AGENT_MAX_OUTPUT_CHARS` (default `200000`)
- `AAS_LOCAL_AGENT_MAX_READ_BYTES` (default `5000000`)
- `AAS_LOCAL_AGENT_MAX_WRITE_BYTES` (default `5000000`)
- `AAS_LOCAL_AGENT_MAX_LIST_ENTRIES` (default `5000`)
- `AAS_LOCAL_AGENT_LOG_ENABLED` (default `false`)
- `AAS_LOCAL_AGENT_LOG_DIR` (default `artifacts/local_agent/logs`)
- `AAS_LOCAL_AGENT_LOG_PAYLOADS` (default `false`)
- `AAS_LOCAL_AGENT_LOG_MAX_PAYLOAD_CHARS` (default `4000`)
- `AAS_LOCAL_AGENT_LOG_REDACT_KEYS` (default `authorization,token,api_key,secret,password,passwd,key`)
- `AAS_LOCAL_AGENT_LOG_REDACT_PATTERNS` (optional regex list)
- `AAS_LOCAL_AGENT_ROOTS` (default `cwd`, comma-separated allowlist)
- `AAS_LOCAL_AGENT_ALLOWED_EXTENSIONS` (optional allowlist)
- `AAS_LOCAL_AGENT_DENIED_EXTENSIONS` (optional denylist)
- `AAS_LOCAL_AGENT_INFERENCE_STATE_FILE` (default `artifacts/local_agent/inference_state.json`)

### Queue
- `AAS_LOCAL_AGENT_QUEUE_ENABLED` (default `true`)
- `AAS_LOCAL_AGENT_QUEUE_DIR` (default `artifacts/local_agent/queue`)
- `AAS_LOCAL_AGENT_QUEUE_RESULTS_DIR` (default `artifacts/local_agent/results`)
- `AAS_LOCAL_AGENT_QUEUE_PROCESSED_DIR` (default `artifacts/local_agent/processed`)
- `AAS_LOCAL_AGENT_QUEUE_POLL_SEC` (default `1.0`)

### LM Studio
- `LMSTUDIO_BASE_URL` (default `http://localhost:1234/api/v1`)
- `LMSTUDIO_API_MODE` (`native_v1`, `openai_compat`, or `auto`)
- `LMSTUDIO_MODEL` (optional default model)
- `LMSTUDIO_API_KEY` (optional)
- `LMSTUDIO_OPENAI_BASE_URL` (default `http://localhost:1234/v1`)
- `LMSTUDIO_ANTHROPIC_BASE_URL` (default `http://localhost:1234/v1`)

Legacy env names `LM_STUDIO_*` are also accepted.

### Native inference backend (llama.cpp server)

If you want `/inference/models/load` to launch a `llama.cpp` OpenAI-compatible server directly,
set:
- `AAS_INFERENCE_LLAMA_CPP_SERVER_BIN` to your `server.exe` path

Alternatively, you can run the OpenAI-compatible server from `llama-cpp-python`:
- Install: `pip install 'llama-cpp-python[server]'`
- Use `backendType=llama_cpp_python_server` with `modelPath` pointing at a `.gguf`

### Tunnel
- `AAS_LOCAL_AGENT_TUNNEL_ENABLED` (default `true`)
- `AAS_LOCAL_AGENT_TUNNEL_PROVIDER` (`ngrok`, `cloudflared`, `tailscale`)
- `AAS_LOCAL_AGENT_TUNNEL_REGION`
- `AAS_LOCAL_AGENT_TUNNEL_SUBDOMAIN`
- `AAS_LOCAL_AGENT_TUNNEL_DOMAIN`
- `AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN`
- `AAS_LOCAL_AGENT_TUNNEL_API_ADDR` (default `http://127.0.0.1:4040`)
- `AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_BIN` (default `cloudflared`)
- `AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_HOSTNAME`
- `AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_QUICK` (default `true`)
- `AAS_LOCAL_AGENT_TUNNEL_CLOUDFLARED_URL` (optional override)
- `AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_BIN` (default `tailscale`)
- `AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_HOSTNAME`
- `AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL` (default `false`)
- `AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_URL` (optional override)

## Security Notes
This host can execute shell commands and access the filesystem. Set `AAS_LOCAL_AGENT_TOKEN` in any environment with an exposed tunnel, and restrict `AAS_LOCAL_AGENT_ROOTS` to the minimum required paths.

## Session Correlation
Use `X-Merlin-Session-Id` to correlate logs across tools and the local agent host.
