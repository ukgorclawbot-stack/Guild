# SHAPE SHIFTER: Fluid-Dynamic GUI & Multiple-UI Integration
## Phase 1 Architecture & Technical Specification
**Date**: March 28, 2026  
**Status**: Planning / Research  
**Priority**: Highest

---

## 1. Vision: The "Neighborly" UI
Instead of one monolithic window, AAS will operate as a **federated UI layer**. Every major component (Maelstrom, Guild, Library, Merlin) will have the capability to summon its own "fluid" interface, while the parent dashboard acts as the **Orchestration Hub**.

### Key Interface Types:
1.  **The Hub (Dashboard)**: The central control point (Tauri/React).
2.  **The Slide-Out (Overwolf-Style)**: A lightweight, always-available sidebar for Merlin (AI) and Maelstrom (Control).
3.  **The Overlay (Marionette)**: Transparent floating windows that sit on top of active work (e.g., a "Code Advisory" overlay on top of VS Code).
4.  **The Tray (GuildTray)**: The resident system-level controller for global state.

---

## 2. Technical Stack (Tauri v2)
Based on current `Cargo.toml`, we are utilizing **Tauri v2.5.3**. We need to activate several features to support the "Shape Shifter" requirements.

### Feature Requirements:
- `multi-window`: To allow individual agents to spawn independent UIs.
- `window-transparency`: For Marionette overlays.
- `tray-icon`: For global visibility and quick actions.
- `global-shortcut`: For summoning the Merlin/Maelstrom sidebars.

### Rust-Side Manager (The "Nervous System"):
A central `WindowManager` module will handle:
- **Spawning/Dismissing** windows via backend events (e.g., `EMIT_UI_ALERT`).
- **Positioning**: Ensuring overlays stick to the correct "Neighbor" window.
- **Mimicry**: Adjusting window decorations based on detected active applications (e.g., Dark/Light mode, border-radius).

---

## 3. The Protocols

### 3.1 The Chimera Protocol (Bespoke GUI)
- **Goal**: Allow users to mix-and-match UI elements from "Role Models" (Steam, Overwolf, Driver Booster).
- **Implementation**: We will implement a `ThemeEngine` that maps CSS/Tailwind profiles to these role models.
- **Discovery**: The `LocalEnvironmentScanner` will feed the system a list of installed apps; AAS will suggest: *"I see Steam is active. Would you like me to use the 'Download Progress' drawer for your current data ingestion task?"*

### 3.2 The Marionette Protocol (Native Hooks)
- **Goal**: Direct assistance within external apps.
- **Implementation**: Transparent Tauri windows positioned using `monitor` coordinates. 
- **Example**: If `VSCode` is detected as the foreground window, Merlin can summon a "Refactoring Advice" overlay in the bottom right corner of that specific monitor.

---

## 4. Implementation Steps (Immediate Focus)

1.  **Window Registry**: Define a structured JSON schema for window types (Dashboard, Sidebar, Overlay, Alert).
2.  **Tauri Enhancement**: Update `src-tauri/Cargo.toml` with necessary features.
3.  **Event Bus**: Establish an `async` bridge where Python/Node.js services can request a specific UI "Shape" via IPC.
4.  **Prototype Overlay**: Create a single, transparent "Ghost Window" that can be summoned via hotkey.

---

## 5. Risk Assessment & Mitigations
- **Window Fatigue**: Multiple windows can clutter the desktop. 
  - *Mitigation*: Implementation of an "Auto-Collapse" timer and a global "Hide All AAS" hotkey.
- **Focus Stealing**: Unexpected popups are disruptive.
  - *Mitigation*: Windows will spawn as "Non-Focus" (unfocused) by default unless they are high-priority alerts.
