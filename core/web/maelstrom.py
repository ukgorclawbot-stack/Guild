import os
import json
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_maelstrom_routes(app: FastAPI, hub: ManagerHub):
    def _normalize_state(value: str | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower().replace(" ", "_")

    def _resolve_script_library_path() -> Path | None:
        env_path = os.getenv("MAELSTROM_SCRIPT_LIBRARY_PATH")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts/Library"),
            Path("Maelstrom/src/Scripts/Library"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _resolve_scripts_root(library_path: Path | None) -> Path | None:
        env_path = os.getenv("MAELSTROM_SCRIPTS_ROOT")
        candidates = [
            Path(env_path) if env_path else None,
            library_path.parent if library_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts"),
            Path("Maelstrom/src/Scripts"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _get_case(data: dict, *keys):
        for key in keys:
            if key in data:
                return data[key]
        return None

    def _resolve_maelstrom_source_root() -> Path | None:
        env_path = os.getenv("MAELSTROM_SOURCE_ROOT")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/src/ProjectMaelstrom"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _resolve_plugins_root() -> Path | None:
        env_path = os.getenv("MAELSTROM_PLUGINS_PATH")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/plugins"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _is_reference_name(name: str) -> bool:
        lowered = name.lower()
        return (
            "wizwalker" in lowered
            or "wizsdk" in lowered
            or "wizproxy" in lowered
            or "wizwiki" in lowered
            or "wizwad" in lowered
            or "wiz-packet" in lowered
            or "wad-reader" in lowered
            or "proto" in lowered
            or "sample" in lowered
            or "utilities" in lowered
            or "trivia" in lowered
            or "gallery" in lowered
        )

    def _derive_kind(manifest: dict) -> str:
        status = (manifest.get("status") or "").strip()
        if status:
            return status
        name = (manifest.get("name") or "").strip()
        if name and _is_reference_name(name):
            return "reference"
        source_url = (manifest.get("source_url") or "").strip()
        if source_url:
            return "external"
        return "native"

    def _load_manifest(manifest_path: Path) -> dict | None:
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(raw, dict):
            return None
        data = {}
        data["name"] = raw.get("name") or raw.get("Name")
        data["description"] = raw.get("description") or raw.get("Description")
        data["author"] = raw.get("author") or raw.get("Author")
        data["source_url"] = raw.get("sourceUrl") or raw.get("SourceUrl")
        data["status"] = raw.get("status") or raw.get("Status")
        data["entry_point"] = raw.get("entryPoint") or raw.get("EntryPoint")
        data["arguments"] = raw.get("arguments") or raw.get("Arguments")
        data["required_resolution"] = raw.get("requiredResolution") or raw.get(
            "RequiredResolution"
        )
        data["required_templates"] = raw.get("requiredTemplates") or raw.get(
            "RequiredTemplates"
        )
        return data

    def _resolve_entry_point(
        script_dir: Path, entry_point: str | None
    ) -> tuple[str | None, bool]:
        if not entry_point:
            return None, False
        entry_path = script_dir / entry_point
        if entry_path.exists():
            return entry_point, True
        # Attempt a shallow nested lookup (common for external archives).
        for child in script_dir.iterdir():
            if not child.is_dir():
                continue
            nested = child / entry_point
            if nested.exists():
                try:
                    return str(nested.relative_to(script_dir)), True
                except Exception:
                    return entry_point, True
        return entry_point, False

    def _load_wizwiki_zones() -> dict:
        path = Path("Maelstrom/plugins/wizwiki_zones.json")
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.error(f"Failed to parse wizwiki_zones.json: {e}")
            return {}

    async def _handle_maelstrom_heartbeat(payload: dict) -> None:
        hub.set_maelstrom_heartbeat(payload)
        snapshot = payload.get("payload") if isinstance(payload, dict) else None
        if not isinstance(snapshot, dict):
            snapshot = payload if isinstance(payload, dict) else {}

        if hub.ws:
            from datetime import datetime, timezone

            try:
                await hub.ws.broadcast(
                    {
                        "event_type": "MAELSTROM_SCRIPT_UPDATE",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "active_script": _get_case(
                            snapshot, "ActiveScript", "activeScript"
                        ),
                        "script_running": _get_case(
                            snapshot, "ScriptRunning", "scriptRunning"
                        ),
                    }
                )
                await hub.ws.broadcast(
                    {
                        "event_type": "MAELSTROM_SYNC_UPDATE",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "sync_status": _get_case(snapshot, "SyncStatus", "syncStatus"),
                        "sync_message": _get_case(
                            snapshot, "SyncMessage", "syncMessage"
                        ),
                        "guards": _get_case(snapshot, "Guards", "guards"),
                        "zone": _get_case(snapshot, "Zone", "zone"),
                    }
                )
            except Exception as exc:
                logger.warning(f"Failed to broadcast Maelstrom heartbeat: {exc}")

    @app.get("/maelstrom/status", tags=["Maelstrom"])
    async def maelstrom_status(client_id: str | None = None):
        """Expose current Maelstrom system status and active snapshot."""
        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot_cache = {
                "data": payload,
                "updated": heartbeat.get("timestamp"),
                "source": "heartbeat",
                "valid": True,
                "errors": [],
            }
        else:
            snapshot_cache = {
                "data": None,
                "updated": None,
                "source": None,
                "valid": False,
                "errors": [],
            }

        snapshot = snapshot_cache["data"] or {}
        updated = snapshot_cache["updated"]

        sync = _get_case(snapshot, "SyncStatus", "syncStatus")
        zone_label = _get_case(snapshot, "Zone", "zone")
        guards = _get_case(snapshot, "Guards", "guards") or []
        raw_warnings = _get_case(snapshot, "Warnings", "warnings") or []

        try:
            if updated:
                from datetime import datetime, timezone
                dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                age_seconds = (datetime.now(timezone.utc) - dt).total_seconds()
                ttl_seconds = int(os.getenv("MAELSTROM_HEARTBEAT_TTL_SECONDS", "15"))
                stale = age_seconds > ttl_seconds
            else:
                stale = True
                age_seconds = -1
        except Exception:
            stale = False
            age_seconds = -1

        zones = _load_wizwiki_zones()
        zone_world = None
        if zone_label:
            match = zones.get(str(zone_label).lower())
            if match:
                zone_world = match.get("World") or match.get("world")

        return {
            "success": True,
            "sync": sync,
            "sync_state": _normalize_state(sync),
            "zone": zone_label,
            "zone_world": zone_world,
            "zones_available": sorted(zones.keys()) if zones else [],
            "guards": "OK" if not guards else ", ".join(sorted(set(guards))),
            "guards_state": "ok" if not guards else "triggered",
            "source": snapshot_cache["source"] or "none",
            "updated": updated,
            "warnings": raw_warnings,
            "warning_count": len(raw_warnings),
            "stale": stale,
            "age_seconds": age_seconds,
            "schema_valid": snapshot_cache["valid"],
            "schema_errors": snapshot_cache["errors"],
        }

    @app.get("/maelstrom/scripts", tags=["Maelstrom"])
    async def maelstrom_scripts(client_id: str | None = None):
        """Expose script library inventory and status."""
        library_path = _resolve_script_library_path()
        if not library_path:
            return {
                "success": False,
                "source": "none",
                "scripts": [],
                "library_path": None,
            }

        scripts = []
        for script_dir in sorted(library_path.iterdir()):
            if not script_dir.is_dir():
                continue
            manifest_path = script_dir / "manifest.json"
            if not manifest_path.exists():
                continue
            manifest = _load_manifest(manifest_path)
            if not manifest:
                continue

            validation_errors = []
            setup_notes = []
            if not manifest.get("name"):
                validation_errors.append("Name is required")
            kind = _derive_kind(manifest)
            entry_point, entry_exists = _resolve_entry_point(
                script_dir, manifest.get("entry_point")
            )
            if not entry_point:
                if kind == "native":
                    validation_errors.append("Entry point is required")
                else:
                    note_label = "External" if kind == "external" else "Reference"
                    setup_notes.append(
                        f"{note_label} entry point not bundled; open source to continue."
                    )
            elif not entry_exists:
                if kind == "native":
                    validation_errors.append("Entry point missing")
                else:
                    note_label = "External" if kind == "external" else "Reference"
                    setup_notes.append(
                        f"{note_label} entry point not bundled; open source to continue."
                    )

            scripts.append(
                {
                    "name": manifest.get("name"),
                    "description": manifest.get("description"),
                    "author": manifest.get("author"),
                    "source_url": manifest.get("source_url"),
                    "status": manifest.get("status"),
                    "entry_point": entry_point,
                    "arguments": manifest.get("arguments"),
                    "required_resolution": manifest.get("required_resolution"),
                    "required_templates": manifest.get("required_templates"),
                    "manifest_path": str(manifest_path),
                    "root_path": str(script_dir),
                    "package": None,
                    "validation_errors": validation_errors,
                    "setup_notes": setup_notes,
                    "kind": kind,
                }
            )

        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        active_script = _get_case(snapshot, "activeScript", "ActiveScript")
        script_running = _get_case(snapshot, "scriptRunning", "ScriptRunning")
        current_session = None
        if active_script:
            current_session = {
                "script_name": active_script,
                "running": bool(script_running),
            }

        for entry in scripts:
            run_state = "Ready"
            if entry["validation_errors"]:
                run_state = "Needs setup"
            elif entry.get("kind") == "external":
                run_state = "External"
            elif entry.get("kind") == "reference":
                run_state = "Reference"
            if active_script and entry.get("name") == active_script and script_running:
                run_state = "Running"
            entry["run_state"] = run_state
            entry["run_state_code"] = _normalize_state(run_state)

        from datetime import datetime, timezone

        return {
            "success": True,
            "source": "filesystem",
            "library_path": str(library_path),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": bool(os.getenv("MAELSTROM_DRY_RUN", "false").lower() == "true"),
            "player_preview_mode": bool(
                os.getenv("MAELSTROM_PLAYER_PREVIEW", "false").lower() == "true"
            ),
            "current_session": current_session,
            "scripts": scripts,
            "count": len(scripts),
        }

    @app.get("/maelstrom/macros", tags=["Maelstrom"])
    async def maelstrom_macros():
        """Expose available macro files."""
        library_path = _resolve_script_library_path()
        scripts_root = _resolve_scripts_root(library_path)
        if not scripts_root:
            return {
                "success": False,
                "source": "none",
                "macros": [],
                "macros_path": None,
            }

        macros_path = scripts_root / "Macros"
        macros = []
        if macros_path.exists():
            for macro_file in sorted(macros_path.glob("*.json")):
                try:
                    stat = macro_file.stat()
                    updated_at = (
                        __import__("datetime")
                        .datetime.fromtimestamp(
                            stat.st_mtime, __import__("datetime").timezone.utc
                        )
                        .isoformat()
                    )
                except Exception:
                    updated_at = None
                macros.append(
                    {
                        "name": macro_file.stem,
                        "path": str(macro_file),
                        "updated_at": updated_at,
                    }
                )

        return {
            "success": True,
            "source": "filesystem",
            "scripts_root": str(scripts_root),
            "macros_path": str(macros_path),
            "macros": macros,
            "count": len(macros),
        }

    @app.get("/maelstrom/settings", tags=["Maelstrom"])
    async def maelstrom_settings(client_id: str | None = None):
        """Expose Maelstrom policy/profile settings from heartbeat."""
        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot:
            return {
                "success": False,
                "source": "none",
                "settings": None,
            }

        return {
            "success": True,
            "source": "heartbeat",
            "settings": {
                "client_id": _get_case(snapshot, "ClientId", "clientId"),
                "profile": _get_case(snapshot, "Profile", "profile"),
                "policy_mode": _get_case(snapshot, "PolicyMode", "policyMode"),
                "policy_path": _get_case(snapshot, "PolicyPath", "policyPath"),
                "policy_loaded_utc": _get_case(
                    snapshot, "PolicyLoadedUtc", "policyLoadedUtc"
                ),
                "allow_live_automation": bool(
                    _get_case(snapshot, "AllowLiveAutomation", "allowLiveAutomation")
                ),
                "resolution": _get_case(snapshot, "Resolution", "resolution"),
            },
        }

    @app.get("/maelstrom/telemetry", tags=["Maelstrom"])
    async def maelstrom_telemetry(client_id: str | None = None):
        """Expose Maelstrom telemetry metrics from heartbeat."""
        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot:
            return {
                "success": False,
                "source": "none",
                "metrics": None,
            }

        from datetime import datetime, timezone

        return {
            "success": True,
            "source": "heartbeat",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "metrics": {
                "health": _get_case(snapshot, "Health", "health"),
                "mana": _get_case(snapshot, "Mana", "mana"),
                "energy": _get_case(snapshot, "Energy", "energy"),
                "gold": _get_case(snapshot, "Gold", "gold"),
            },
        }

    @app.get("/maelstrom/bots", tags=["Maelstrom"])
    async def maelstrom_bots():
        """Expose known bot definitions."""
        source_root = _resolve_maelstrom_source_root()
        if not source_root:
            return {
                "success": False,
                "source": "none",
                "bots": [],
            }

        heartbeat = hub.get_maelstrom_heartbeat() or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}
        active_bot = _get_case(snapshot, "ActiveBot", "activeBot", "botId", "bot_id")
        bot_running = bool(
            _get_case(snapshot, "BotRunning", "botRunning", "bot_running")
        )
        maelstrom_online = bool(snapshot)

        def parse_bot(
            file_name: str, fallback_id: str, fallback_name: str
        ) -> dict | None:
            path = source_root / file_name
            if not path.exists():
                return None
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                return None
            import re

            id_match = re.search(r'BotId\s*=>\s*"([^"]+)"', text)
            name_match = re.search(r'BotName\s*=>\s*"([^"]+)"', text)
            if not name_match:
                text_match = re.search(r'Text\s*=\s*"([^"]+)"', text)
                name_match = text_match
            bot_id = id_match.group(1) if id_match else fallback_id
            status = "offline"
            if maelstrom_online:
                status = "idle"
            if active_bot and bot_id == active_bot:
                status = "running" if bot_running or maelstrom_online else "offline"
            return {
                "bot_id": bot_id,
                "name": name_match.group(1) if name_match else fallback_name,
                "source_file": str(path),
                "status": status,
            }

        bots = []
        for entry in [
            ("HalfangFarmingBot.cs", "halfang-farming-bot", "Halfang Farming Bot"),
            ("BazaarReagentBot.cs", "bazaar-reagent-bot", "Bazaar Reagent Bot"),
            ("PetDanceBot.cs", "pet-dance-bot", "Wizard101 DanceBot"),
        ]:
            bot = parse_bot(*entry)
            if bot:
                bots.append(bot)

        return {
            "success": True,
            "source": "source_files",
            "bots": bots,
            "count": len(bots),
        }

    @app.get("/maelstrom/overlay", tags=["Maelstrom"])
    async def maelstrom_overlay(client_id: str | None = None):
        """Expose overlay widget metadata and snapshot state."""
        overlay_snapshot_path = os.getenv("MAELSTROM_OVERLAY_SNAPSHOT_PATH")
        snapshot_data = None
        if overlay_snapshot_path:
            candidate = Path(overlay_snapshot_path)
            try:
                if candidate.exists():
                    snapshot_data = json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                snapshot_data = None

        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            hb_snapshot = payload
        else:
            hb_snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot_data:
            snapshot_data = {
                "TimestampUtc": __import__("datetime")
                .datetime.now(__import__("datetime").timezone.utc)
                .isoformat()
                + "Z",
                "Profile": _get_case(hb_snapshot, "Profile", "profile") or "Public",
                "Mode": _get_case(hb_snapshot, "PolicyMode", "policyMode")
                or "SimulationOnly",
                "AllowLiveAutomation": bool(
                    _get_case(hb_snapshot, "AllowLiveAutomation", "allowLiveAutomation")
                ),
                "LastExecutorStatus": "Unknown",
                "RecentActions": [],
                "LoadedPluginsCount": None,
                "BlockedPluginsCount": None,
            }

        plugins_root = _resolve_plugins_root()
        widgets = []
        if plugins_root:
            for manifest_path in plugins_root.rglob("plugin.manifest.json"):
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(manifest, dict):
                    continue
                capabilities = (
                    manifest.get("declaredCapabilities")
                    or manifest.get("DeclaredCapabilities")
                    or []
                )
                if "OverlayWidgets" not in capabilities:
                    continue
                widgets.append(
                    {
                        "plugin_id": manifest.get("pluginId")
                        or manifest.get("PluginId"),
                        "name": manifest.get("name") or manifest.get("Name"),
                        "version": manifest.get("version") or manifest.get("Version"),
                        "required_profile": manifest.get("requiredProfile")
                        or manifest.get("RequiredProfile"),
                        "manifest_path": str(manifest_path),
                    }
                )

        return {
            "success": True,
            "source": "snapshot" if overlay_snapshot_path else "heartbeat",
            "snapshot": snapshot_data,
            "widgets": widgets,
            "count": len(widgets),
        }

    @app.post("/maelstrom/heartbeat", tags=["Maelstrom"])
    async def maelstrom_heartbeat(request: Request):
        """Receive and store latest Maelstrom heartbeat payload."""
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        import asyncio
        asyncio.create_task(_handle_maelstrom_heartbeat(payload))
        return {"success": True}
