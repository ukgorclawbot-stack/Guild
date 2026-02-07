# Plugin APIs

Inventory, capability discovery, and runtime control for AAS plugins and services.

## Inventory

`GET /plugins/inventory`

Returns the unified inventory of plugins/services (local, runtime, and submodules).

Example response:

```json
{
  "plugins": [
    {
      "id": "plugin_inventory",
      "name": "plugin_inventory",
      "type": "plugin",
      "version": "0.1.0",
      "description": "Inventory and registry for plugins/services.",
      "source": "runtime",
      "installed": true,
      "running": true,
      "mesh_registered": true,
      "capabilities": ["plugin.inventory.list"],
      "health": "running",
      "last_seen": "2026-02-05T02:14:22.123456",
      "interfaces": []
    }
  ]
}
```

## Capabilities

`GET /capabilities`

Returns the capability registry across installed providers.

Example response:

```json
{
  "capabilities": {
    "plugin.inventory.list": [
      { "plugin": "plugin_inventory", "version": "0.1.0" }
    ]
  }
}
```

## Status

`GET /plugins/status`

Returns aggregate counts across inventory (installed, running, mesh_registered, services).

## Command invocation

`POST /plugins/{plugin_id}/command`

Body:

```json
{
  "command": "inventory.list",
  "args": {}
}
```

Response:

```json
{
  "ok": true,
  "result": { "nodes": [] }
}
```

## Runtime control

`POST /plugins/{plugin_id}/start`

`POST /plugins/{plugin_id}/stop`

## Legacy endpoints

These are kept for compatibility, but new clients should use `/plugins/inventory`
`/plugins/status`, and `/capabilities`.

- `GET /plugins/list` (deprecated; returns inventory list)
- `GET /registry/nodes`
- `GET /registry/status`
- `GET /registry/capabilities`
