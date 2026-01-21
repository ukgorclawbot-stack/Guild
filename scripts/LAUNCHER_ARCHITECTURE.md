# AAS Hub Launcher Architecture

## Primary Entry Point: Orchestrator + Unified Launcher UI

As of Jan 2026, the **AAS Orchestrator** (`scripts/aas_orchestrator.py`) is the
single entry point for starting and managing the AAS Hub. The launcher UI is the
hub interface itself (Unified view), so the same surface is used in dev and
production.

### Why Consolidate?

1. **Single Source of Truth** - Orchestrator owns lifecycle + readiness
2. **Unified UI** - Launcher and Mission Control are the same interface
3. **Instance Safety** - Registry/lock files prevent duplicate trays
4. **Better UX** - Merlin-themed preflight + 3-2-1 readiness ritual
5. **Future-Proof** - Same path for dev and prod (no rehearsal mode)

### How It Works

```
User runs `python scripts/aas_orchestrator.py launch`
    |
Orchestrator preflights (LM Studio/Docker/network/ports)
    |
Bootstrap report + runtime registry written
    |
Launcher UI loads (Unified view in public/index.html)
    |
Hub starts in background and UI transitions into Mission Control
```

### Startup Validation (Built-In)

The orchestrator performs these checks before starting Hub:

- ✅ Virtual environment exists
- ✅ Configuration file present (`.env`)
- ✅ Artifacts directory writable
- ✅ Log rotation (auto-archives logs > 100MB)
- ✅ Zombie process cleanup (ports 50051, 8000)
- ✅ Runtime registry + readiness checks

### Files

| File | Purpose |
|------|---------|
| `scripts/aas_orchestrator.py` | Primary launcher + preflight + registry |
| `public/index.html` | Unified Launcher + Mission Control UI |
| `core/web_server.py` | `/.well-known/aas-runtime` and `/.well-known/aas-bootstrap` |
| `scripts/aas_launcher.py` | Legacy launcher (still supported) |
| `scripts/aas_tray.py` | Legacy tray entry point (superseded) |

### User Workflow

**Starting AAS:**
1. Run `python scripts/aas_orchestrator.py launch`
2. Open `http://127.0.0.1:8000`
3. Watch Merlin Gate Sequence, then transition into Mission Control

**Daily Use:**
- The launcher UI is the hub UI
- Preflight status and system telemetry live at the top
- Mission Control panels live below

### Future: Desktop Wrapper

If we later wrap the UI as a desktop shell (Tauri/Electron), it should point at
the same launcher/hub URL and keep the orchestrator as the only lifecycle owner.

Legacy note:
- `scripts/aas_launcher.py` remains for compatibility but is now considered legacy.

### Migration Notes

**For developers:**
- Start Hub via orchestrator, not tray or PowerShell script
- Launcher UI is the same in dev and prod
- No need to manually clean zombie processes
- Logs still go to `artifacts/hub.log`

### Troubleshooting

**Launcher won't start:**
```powershell
# Check virtual environment
python -m venv .venv
.venv\Scripts\python.exe --version
```

**Hub fails to start from orchestrator:**
- Check `artifacts/hub.log` for errors
- Verify `.env` file has required keys

### Technical Details

**Process Architecture:**
```
python scripts/aas_orchestrator.py launch
  └─ (preflight + registry)
      └─ python hub.py (AAS Hub)
      └─ Unified UI at /
```
