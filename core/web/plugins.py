import asyncio
import inspect
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_plugins_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/plugins/list")
    async def list_plugins():
        try:
            plugins = hub.plugin_inventory.list_nodes()
            for plugin in plugins:
                plugin.setdefault(
                    "runtime_installed", plugin.get("source") == "runtime"
                )
            return {"plugins": plugins}
        except Exception as e:
            logger.error(f"Web: Failed to list plugins: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    async def _invoke_plugin_command(
        plugin_id: str, command: str, args: Optional[Dict[str, Any]] = None
    ) -> Any:
        args = args or {}
        runtime = getattr(hub, "plugin_runtime", None)
        if runtime is not None:
            try:
                installed = runtime.list_installed()
                if plugin_id in installed:
                    return await runtime.invoke_command(plugin_id, command, args)
            except Exception:
                pass

        manager = hub.plugin_manager
        manager.discover()
        instance = manager.get_plugin(plugin_id)
        if instance is None:
            instance = await manager.start_plugin(plugin_id)
        if instance is None:
            raise HTTPException(status_code=404, detail="Plugin not found")
        commands = getattr(instance, "commands", None)
        if callable(commands):
            commands = commands()
        if not isinstance(commands, dict) or command not in commands:
            raise HTTPException(status_code=404, detail="Command not found")
        handler = commands[command]
        try:
            result = handler(**args)
        except TypeError:
            result = handler(args)
        if asyncio.iscoroutine(result) or inspect.isawaitable(result):
            result = await result
        return result

    @app.post("/plugins/{plugin_id}/command")
    async def invoke_plugin_command(plugin_id: str, request: Request):
        body = await request.json()
        command = body.get("command")
        args = body.get("args") or {}
        if not command:
            raise HTTPException(status_code=400, detail="command is required")
        try:
            result = await _invoke_plugin_command(plugin_id, command, args)
            return {"ok": True, "result": result}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to invoke plugin command: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/inventory")
    async def plugin_inventory():
        try:
            return {"plugins": hub.plugin_inventory.list_nodes()}
        except Exception as e:
            logger.error(f"Web: Failed to list plugin inventory: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/status")
    async def plugin_inventory_status():
        try:
            return {"status": hub.plugin_inventory.status()}
        except Exception as e:
            logger.error(f"Web: Failed to get plugin inventory status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/capabilities")
    async def capability_registry():
        try:
            return {"capabilities": hub.plugin_inventory.list_capabilities()}
        except Exception as e:
            logger.error(f"Web: Failed to list capabilities: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/capabilities/providers")
    async def capability_providers():
        try:
            providers: Dict[str, List[Dict[str, Any]]] = {}
            summary = {
                "modules": 0,
                "plugin_local": 0,
                "plugin_runtime": 0,
                "capabilities": 0,
            }

            module_registry = getattr(hub, "module_registry", None)
            if module_registry is not None:
                summary["modules"] = len(module_registry.hives)
                for module_id, hive in module_registry.hives.items():
                    try:
                        caps = (
                            hive.kernel.capabilities() if hive and hive.kernel else []
                        )
                    except Exception:
                        caps = []
                    if not caps:
                        continue
                    provider = {
                        "id": module_id,
                        "type": "module",
                        "display_name": getattr(hive.kernel, "display_name", module_id)
                        if hive and getattr(hive, "kernel", None)
                        else module_id,
                        "module_id": module_id,
                    }
                    for cap in caps:
                        if not cap:
                            continue
                        providers.setdefault(cap, []).append(provider)

            plugin_local_ids: set[str] = set()
            plugin_runtime_ids: set[str] = set()
            try:
                nodes = hub.plugin_inventory.list_nodes()
            except Exception:
                nodes = []
            for node in nodes:
                node_id = node.get("id")
                if not node_id:
                    continue
                source = str(node.get("source") or "").lower()
                provider_type = (
                    "plugin_runtime" if source == "runtime" else "plugin_local"
                )
                if provider_type == "plugin_runtime":
                    plugin_runtime_ids.add(node_id)
                else:
                    plugin_local_ids.add(node_id)
                caps = node.get("capabilities") or []
                if not caps:
                    continue
                provider = {
                    "id": node_id,
                    "type": provider_type,
                    "source": source,
                    "display_name": node.get("name") or node_id,
                    "hive": node.get("hive"),
                }
                for cap in caps:
                    if not cap:
                        continue
                    providers.setdefault(cap, []).append(provider)

            summary["plugin_local"] = len(plugin_local_ids)
            summary["plugin_runtime"] = len(plugin_runtime_ids)
            summary["capabilities"] = len(providers)
            return {"providers": providers, "summary": summary}
        except Exception as e:
            logger.error(f"Web: Failed to list capability providers: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/{plugin_id}/start")
    async def start_plugin(plugin_id: str):
        try:
            await hub.plugin_runtime.start_plugin(plugin_id)
            return {"ok": True}
        except Exception as e:
            logger.error(f"Web: Failed to start plugin {plugin_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/{plugin_id}/stop")
    async def stop_plugin(plugin_id: str):
        try:
            await hub.plugin_runtime.stop_plugin(plugin_id)
            return {"ok": True}
        except Exception as e:
            logger.error(f"Web: Failed to stop plugin {plugin_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/install")
    async def install_plugin(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id")
            url = body.get("url")
            ref = body.get("ref") or body.get("re") or "main"
            if not plugin_id or not url:
                raise HTTPException(status_code=400, detail="id and url are required")
            hub.plugin_runtime.install_git(plugin_id, url, ref)
            return {"ok": True, "message": f"Plugin {plugin_id} installation triggered"}
        except Exception as e:
            logger.error(f"Web: Failed to install plugin: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/catalog")
    async def list_plugin_catalog():
        try:
            entries = hub.plugin_runtime.list_catalog()
            return {"plugins": [entry.to_dict() for entry in entries]}
        except Exception as e:
            logger.error(f"Web: Failed to list plugin catalog: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/catalog/install")
    async def install_plugin_from_catalog(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id")
            ref = body.get("ref") or body.get("re")
            if not plugin_id:
                raise HTTPException(status_code=400, detail="id is required")
            record = await asyncio.to_thread(
                hub.plugin_runtime.install_from_catalog, plugin_id, ref
            )
            return {"ok": True, "plugin": record.to_dict()}
        except Exception as e:
            logger.error(f"Web: Failed to install plugin from catalog: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/updates")
    async def list_plugin_updates(
        plugin_id: Optional[str] = None,
        respect_auto_update: bool = False,
    ):
        try:
            updates = await hub.plugin_runtime.check_updates(plugin_id=plugin_id)
            if respect_auto_update:
                updates = [u for u in updates if u.get("auto_update")]
            return {"updates": updates}
        except Exception as e:
            logger.error(f"Web: Failed to check plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/updates")
    async def apply_plugin_updates(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id") or body.get("plugin_id")
            respect_auto_update = bool(
                body.get("respect_auto_update") or body.get("auto_only")
            )
            check_only = bool(body.get("check_only") or body.get("check"))
            if check_only:
                updates = await hub.plugin_runtime.check_updates(plugin_id=plugin_id)
                if respect_auto_update:
                    updates = [u for u in updates if u.get("auto_update")]
                return {"updates": updates}
            results = await hub.plugin_runtime.update_plugins(
                plugin_id=plugin_id, respect_auto_update=respect_auto_update
            )
            return {"ok": True, "results": results}
        except Exception as e:
            logger.error(f"Web: Failed to apply plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/mesh/status")
    async def get_plugin_mesh_status():
        """Get the current status of the Plugin Intelligence Mesh."""
        try:
            if hasattr(hub, "plugin_mesh"):
                report = hub.plugin_mesh.get_mesh_intelligence_report()
                return {"ok": True, "mesh_report": report}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get mesh status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/mesh/recommendations/{capability}")
    async def get_plugin_recommendations(capability: str):
        """Get plugin recommendations for a specific capability."""
        try:
            if hasattr(hub, "plugin_mesh"):
                recommendations = hub.plugin_mesh.get_plugin_recommendations(
                    capability=capability, context={"source": "web_api"}
                )
                return {"ok": True, "recommendations": recommendations}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get plugin recommendations: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/mesh/collaborate")
    async def request_plugin_collaboration(
        requesting_plugin: str,
        capability_needed: str,
        context: Optional[dict] = None,
        target_plugin: str = None,
        priority: float = 0.5,
    ):
        """Request collaboration between plugins via the mesh."""
        try:
            if hasattr(hub, "plugin_mesh"):
                if context is None:
                    context = {}
                collaboration_id = hub.plugin_mesh.request_collaboration(
                    requesting_plugin=requesting_plugin,
                    capability_needed=capability_needed,
                    context=context,
                    target_plugin=target_plugin,
                    priority=priority,
                )

                if collaboration_id:
                    return {"ok": True, "collaboration_id": collaboration_id}
                else:
                    return {"ok": False, "message": "Collaboration request failed"}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to request collaboration: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # Registry aliases
    @app.get("/registry/nodes")
    async def registry_nodes():
        try:
            return {"nodes": hub.plugin_inventory.list_nodes()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry nodes: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/registry/capabilities")
    async def registry_capabilities():
        try:
            return {"capabilities": hub.plugin_inventory.list_capabilities()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry capabilities: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/registry/status")
    async def registry_status():
        try:
            return {"status": hub.plugin_inventory.status()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry status: {e}")
            raise HTTPException(status_code=500, detail=str(e))
