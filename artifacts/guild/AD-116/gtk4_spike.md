# AD-116 GTK4/Tauri Spike

Date: 2026-01-31

## Findings
- `cargo tree -i glib --target x86_64-pc-windows-msvc` shows **no glib** on Windows target.
- `cargo tree -i glib --target all` shows glib pulled via GTK3: tauri -> wry -> webkit2gtk/gtk3 -> glib 0.18.x.
- GTK3 crate is unmaintained and pins glib < 0.20; no gtk4 path exposed in current wry features (0.54.x).

## Implications
- Dependabot alert is **non-Windows only**; lockfile contains all-target deps.

## Options
1) Track upstream Tauri/Wry GTK4 migration and upgrade when available.
2) Consider target-specific lockfiles or Windows-only lockfile generation to avoid GTK3 deps in lockfile.
3) Dependabot ignore for glib with explicit note; revisit on GTK4 support.

## Recommendation
Short-term: option (3) with documented risk. Mid-term: option (1).
