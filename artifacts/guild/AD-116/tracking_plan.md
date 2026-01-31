# AD-116 Tracking Plan

Date: 2026-01-31

## Plan
- Monitor Tauri/Wry release notes for GTK4 or glib>=0.20 support.
- Re-run `cargo tree -i gtk --target all` after each Tauri minor upgrade.
- If GTK4 support lands, prototype upgrade and validate Linux build.
- If no upstream movement by Q2 2026, consider target-specific lockfiles or Linux-only lockfile generation.
