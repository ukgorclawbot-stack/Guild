# MARIONETTE PROTOCOL: External Application Overlay Interface
## Technical Design & API Definition
**Date**: March 28, 2026  
**Status**: Research & Prototype Specs

---

## 1. Objective: Direct Neighbor Assistance
The **Marionette Protocol** is the communication layer that allows AAS (AaroneousAutomationSuite) to assist the user *inside* another application's context (e.g., VS Code, Android Studio, Chrome). Instead of switching contexts, AAS "pulls the strings" (hence *Marionette*) to provide a fluid UI overlay on top of that specific neighbor.

---

## 2. Component Architecture

### 2.1 The Context Scanner (Python Core)
- **Role**: Continuously monitors the active window using `psutil` or `win32gui`.
- **Logic**:
  - Detects `WindowName` (e.g., `* - Visual Studio Code`) and `ProcessID`.
  - Maps these to "Neighbor Roles" (e.g., `DEVELOPER_WORKBENCH`).
  - Emits an IPC event: `{"type": "CONTEXT_CHANGE", "target_app": "VSCODE", "monitor_index": 0}`.

### 2.2 The Overlay Host (Tauri/Rust)
- **Role**: Spawns and manages specialized transparent windows (`tauri::WindowBuilder`).
- **Features**:
  - **Click-through**: Option to make the overlay non-interactive so it doesn't block clicks to the app below.
  - **Pinning**: Automatically repositions based on the target window's geometry.
  - **Blur/Glass**: Uses native effects (Vibrancy) to look integrated.

### 2.3 The Assistant (Merlin/Maelstrom)
- **Role**: Feeds data to the overlay.
- **Data Flow**: `Python Service` -> `REST/WS` -> `Tauri Dashboard` -> `Tauri Overlay Window`.

---

## 3. The API (IPC Schema)

```json
{
  "protocol": "MARIONETTE_V1",
  "command": "SUMMON_OVERLAY",
  "params": {
    "overlay_type": "ASSISTANT_BUBBLE | CODE_REFACTOR | HEALTH_GAUGE",
    "anchor": "BOTTOM_RIGHT | TOP_RIGHT | CENTER",
    "target_app": "VSCODE",
    "content": {
      "title": "Merlin Advisory",
      "body": "This function has high cyclomatic complexity. Would you like a refactor suggestion?",
      "actions": [
        {"label": "Show Suggestion", "id": "refactor_show"},
        {"label": "Dismiss", "id": "dismiss"}
      ]
    }
  }
}
```

---

## 4. The "Shape Shifter" Connection
When Marionette is active, the **Shape Shifter** milestone logic is triggered. 
1.  **Scanner** sees you are working in `Android Studio`.
2.  **Shape Shifter** suggests: *"I see you're in Android Studio. Should I switch my 'Task' tab to the 'Profiler' skin to help your neighbor?"*
3.  **User** confirms.
4.  **AAS** morphs the UI into the **Chimera** skin (Android Studio-like metrics display).

---

## 5. Security & Safety
- **Privacy**: Context scanning only tracks `ProcessName` and `WindowTitle`. No keystrokes or screen content are captured unless explicitly requested for "Visual Debugging" (user-initiated).
- **Stability**: Overlays are sandboxed and will not interfere with the target application's memory or process.
- **Dismissal**: A global "Kill All Overlays" hotkey (`Ctrl+Esc` by default) is always active.
