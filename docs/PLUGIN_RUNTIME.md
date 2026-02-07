# Plugin Runtime (Out-of-Process)

This runtime installs each plugin in its own venv and runs it via the JSON-RPC
plugin runner. The hub communicates over stdio.

## Layout

Default install path:

```
~/.aas/plugins/<plugin_id>/<version>/venv/
```

Lockfile:

```
plugins.lock
```

## SDK

The SDK is packaged in `sdk/` and publishes as `aas-plugin-sdk`.

## CLI

```
python hub.py plugins list
python hub.py plugins catalog
python hub.py plugins install <plugin_id> [git_url] [--ref <ref>]
python hub.py plugins start <plugin_id> [--detach]
python hub.py plugins stop <plugin_id>
python hub.py plugins command <plugin_id> <command> [--args '{"key":"value"}']
python hub.py plugins job <plugin_id> <job_id> [--payload '{"key":"value"}']
python hub.py plugins schedule add <plugin_id> <job_id> <interval_sec> [--payload '{"key":"value"}']
python hub.py plugins schedule start
python hub.py plugins schedule stop
python hub.py plugins update [plugin_id] [--auto] [--check]
```


## Plugin CLI Updates

Use the plugin CLI to check/apply updates:

```
python scripts/plugin_cli.py updates
python scripts/plugin_cli.py updates <plugin_id>
python scripts/plugin_cli.py update
python scripts/plugin_cli.py update <plugin_id>
python scripts/plugin_cli.py update --auto
```

## Repository Catalog

Create `plugins/repositories.json` to enable repo-based discovery and installs:

```json
{
  "version": 1,
  "plugins": [
    {
      "id": "example_plugin",
      "url": "https://github.com/example/aas-example-plugin",
      "ref": "main",
      "description": "Example runtime plugin",
      "auto_update": false,
      "mimic_analysis": true,
      "tags": ["example"]
    }
  ]
}
```

`plugins install <plugin_id>` will use the catalog entry when `git_url` is omitted.

Override the catalog location with:

```
PLUGIN_REPO_REGISTRY_PATH=/path/to/repositories.json
```


## Web API

Plugin update endpoints (when the hub web server is running):

- `GET /plugins/updates?plugin_id=<id>&respect_auto_update=true`
- `POST /plugins/updates` with JSON:
  - `{ "id": "plugin_id", "respect_auto_update": true }`
  - `{ "check_only": true }` to only check updates


## Scheduled Updates (Windows)

```
powershell -ExecutionPolicy Bypass -File scripts/windows/register_plugin_update_task.ps1 -Auto -RunNow
```

Logs: `logs/plugin_updates.log`

## Auto Updates

Enable background update checks with environment variables:

```
PLUGIN_AUTO_UPDATE=true
PLUGIN_UPDATE_INTERVAL_SEC=3600
```

Updates use the catalog to decide which plugins are eligible (`auto_update: true`).

## RPC

Hub -> plugin:
- `plugin.health`
- `plugin.commands.list`
- `plugin.command.invoke`
- `plugin.jobs.run`
- `plugin.ui.describe`

Plugin -> hub:
- `hub.log`
- `hub.events.emit`
- `hub.config.get`
- `hub.secrets.get`
- `hub.storage.kv_get`
- `hub.storage.kv_put`

## Notes

The hub injects its repo root into `PYTHONPATH` when launching the plugin runner
so `core.plugin_runner` is importable inside the plugin venv.

### Source Plugins (In-Tree)

The hub can also run in-tree plugins (from `plugins/` and other hive roots)
out-of-process without installing them first.

- Execution: separate process (same interpreter as the hub by default)
- Entrypoint: file path resolved from the plugin manifest `entry` (e.g. `plugin.py`)
- Protocol: identical JSON-RPC surface as installed runtime plugins

This mode exists to enforce kernel/plugin boundaries and crash isolation during
development while the repo migrates toward fully packaged runtime plugins.

Scheduling stores job definitions in the hub database using `ConfigRepository`
under the key `plugin:schedule:jobs`.
