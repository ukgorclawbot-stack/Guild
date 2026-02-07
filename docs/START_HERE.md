# Start Here: AAS Quick Start (10 minutes)

This guide gets the Hub running, validates health, and shows you where to go next.

## 0) What you get
- AAS Hub running locally (API + Mission Control UI)
- CLI health check + task list
- Optional dashboard (React + Tauri)

## 1) Prerequisites
- Python 3.12+ (recommended)
- Git
- Optional: Node 18+ (dashboard)
- Optional: Docker (NATS + Hub)
- Optional: OpenAI API key or a local LLM (Ollama / LM Studio)

## 2) Install dependencies

### macOS/Linux
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -c constraints.txt
```

### Windows PowerShell
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -c constraints.txt
```

## 3) Configure (.env)

Copy the template and set only what you need:

### macOS/Linux
```bash
cp .env.example .env
```

### Windows PowerShell
```powershell
Copy-Item .env.example .env
```

Minimal local dev (optional):
```env
# Use cloud models
OPENAI_API_KEY=sk-your-key-here

# Or prefer local models (Ollama / LM Studio)
AAS_PREFER_LOCAL_LLM=1
OLLAMA_URL=http://localhost:11434
LM_STUDIO_URL=http://localhost:1234
```

Notes:
- If you don’t set an API key, AAS runs in offline-safe mode where applicable.
- Local LLM support is optional but recommended for faster iteration.

Optional helper:
```bash
python scripts/aas_cli.py setup
```

Optional CLI alias:
```bash
./scripts/aas health
```
```powershell
.\scripts\aas.ps1 health
```

Non-interactive (CI/scriptable):
```bash
python scripts/aas_cli.py setup --non-interactive \\
  --set OPENAI_API_KEY=sk-your-key \\
  --set AAS_PREFER_LOCAL_LLM=1 \\
  --set OLLAMA_URL=http://localhost:11434 \\
  --set LM_STUDIO_URL=http://localhost:1234
```

## 4) Launch the Hub

Recommended launcher (preflight + registry):
```bash
python scripts/aas_orchestrator.py launch
```

Alternative quick start:
```bash
python hub.py
```

## 5) Verify health + tasks
```bash
python scripts/aas_cli.py health
python scripts/aas_cli.py task list
```

## 6) Dashboard (optional)
The main Mission Control UI is served by the Hub at:
```
http://127.0.0.1:8000/
```

The React dashboard (separate dev server) lives in `dashboard/`:
```bash
cd dashboard
npm install
VITE_API_BASE_URL=http://localhost:8000 npm run dev
```

Then open:
```
http://localhost:5173
```

You can also override the API base URL from the Settings panel in the UI.

## 7) Next steps
- Plugins: `python scripts/plugin_cli.py list`
- Plugin validation: `python scripts/plugin_cli.py validate`
- ManagerHub quick start: `docs/MANAGER_QUICK_START.md`
- Local LLM setup: `docs/LM_STUDIO_SETUP.md`

## Troubleshooting
- **Port already in use (8000/50051):** stop the process or use `scripts/aas_orchestrator.py launch --no-kill-zombies`.
- **No API key:** set `OPENAI_API_KEY` or enable local LLMs.
- **Dashboard API errors:** confirm the Hub is running and the base URL is correct.
