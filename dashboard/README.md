# AAS Dashboard (React + Tauri)

This dashboard is the Mission Control UI for AAS. It talks to the Hub API (default: `http://localhost:8000`).

## What it shows
- System health + uptime
- Task board and activity feed
- Agent roster and batch status
- Merlin / Maelstrom / Home gateway status
- Config toggles and runtime settings

## Run in development

```bash
cd dashboard
npm install
VITE_API_BASE_URL=http://localhost:8000 npm run dev
```

Then open:
```
http://localhost:5173
```

Notes:
- If `VITE_API_BASE_URL` is not set, the UI falls back to `http://localhost:8000` on localhost.
- You can override the API base URL from the Settings panel in the UI.
- The Hub must be running: `python scripts/aas_orchestrator.py launch`.

## Build (optional)
```bash
npm run build
```

## Tauri (optional)
If you want a native desktop build, use the `src-tauri` workflow (requires Rust toolchain).

## Troubleshooting
- **API errors**: verify the Hub is running and the base URL is correct.
- **CORS**: local dev uses the Hub CORS defaults; use the same origin or set the API base in Settings.
