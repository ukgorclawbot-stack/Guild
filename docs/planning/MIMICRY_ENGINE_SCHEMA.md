# SHAPE SHIFTER: Mimicry Engine & Local Scanner Schema
## Design Document
**Date**: March 28, 2026  
**Status**: Active Research

---

## 1. Goal: Behavioral Adaptation
The **Mimicry Engine** is the component that allows the AAS GUI to change its "Shape" based on the user's active environment. This document defines how we map application signatures to specific UI "Personalities."

---

## 2. Mimicry Catalog (Personality Mapping)

| Target App | AAS Persona | UI Characteristics | Inspiration |
|------------|-------------|--------------------|-------------|
| `Code.exe` / `VS Code` | **WizCode** | High-density grids, mono-spaced fonts, sidebars | VS Code |
| `Studio64.exe` | **DroidScribe** | Heavy profiling gauges, log streams, floating tool windows | Android Studio |
| `Steam.exe` | **ChimeraFlow** | Rounded progress bars, high-contrast imagery, dark glass | Steam |
| `Overwolf.exe` | **GhostSide** | Vertical slide-out, semi-transparent, minimal borders | Overwolf |
| `Wizard101.exe` | **MaelstromLive**| Overlay HUD, performance bars (CPU/RAM), Achievement alerts | Xbox Game Bar |

---

## 3. Data Schema (Mimicry Rule)

```json
{
  "rule_id": "MIMIC_VSCODE_01",
  "trigger": {
    "process_name": "Code.exe",
    "window_title_pattern": ".* - Visual Studio Code",
    "confidence_threshold": 0.85
  },
  "transformation": {
    "theme": "vscode-dark-pro",
    "layout": "SIDEBAR_ONLY",
    "font": "JetBrains Mono",
    "opacity": 0.95,
    "border_radius": "0px"
  },
  "marionette_auto_summon": ["merlin-code-advisory", "aas-git-status"]
}
```

---

## 4. Implementation Logic (The Scanner)

### Phase 1: Passive Observation (Python)
- **Tool**: `core/local_environment_scanner.py` (to be created).
- **Function**: Polls `GetForegroundWindow` (Windows) or `getActiveWindow` (Linux) every 5 seconds.
- **Reporting**: Sends a `ENV_CONTEXT` message over the AAS Event Bus.

### Phase 2: Reactive Morphing (Tauri/React)
- **Tauri Listener**: Receives `ENV_CONTEXT`.
- **Match Logic**: Checks against the `Mimicry Catalog`.
- **Action**:
  - Updates CSS variables in React (`--aas-primary-color`, etc.).
  - Tells Rust to resize/reposition the Sidebar window if `GhostSide` is the target.

---

## 5. Next Research Steps
- Verify performance impact of constant active window polling in Python.
- Test Tauri `set_theme()` or CSS variable injection for instantaneous morphing.
- Define "Persona Baseline" (The standard AAS look when no mimicry is active).
