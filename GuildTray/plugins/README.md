# GuildTray Plugins

This directory is reserved for optional GuildTray plugin adapters.

## Contract
1. Keep plugin assets isolated under this folder.
2. Do not modify core tray runtime files from plugin load paths.
3. Prefer additive behavior and feature flags over replacing baseline watcher behavior.
4. Document plugin dependencies and runtime expectations in each plugin folder.

## Suggested Layout
1. `plugins/<plugin-id>/manifest.json`
2. `plugins/<plugin-id>/README.md`
3. `plugins/<plugin-id>/runtime/`
