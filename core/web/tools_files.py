import base64
from typing import Dict, Any, List
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub
from core.security.auth import AuthGate

def register_tools_files_routes(app: FastAPI, hub: ManagerHub, auth_gate: AuthGate):
    # ===== Tools =====

    @app.get("/tools/catalog")
    async def get_tools_catalog():
        """Retrieve available tool descriptors via the capabilities registry."""
        try:
            return {"tools": hub.capability_router.get_tool_descriptors()}
        except Exception as e:
            logger.error(f"Web: Failed to retrieve tools catalog: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/tools/catalog/{tool_id}")
    async def get_tool(tool_id: str):
        """Get details for a specific tool descriptor."""
        try:
            descriptors = hub.capability_router.get_tool_descriptors()
            for t in descriptors:
                name = t.get("name") or t.get("function", {}).get("name")
                if name == tool_id:
                    return {"tool": t}
            raise HTTPException(status_code=404, detail="Tool not found")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to retrieve tool {tool_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tools/catalog")
    async def register_tool(request: Request):
        """Register a new tool capability."""
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise HTTPException(status_code=400, detail="Invalid tool definition")
            # Tools API registration goes via capabilities router if supported, or tools registry directly.
            # Assuming capability_router supports dynamic registration
            hub.capability_router.register_tool(body)
            return {"ok": True, "message": "Tool registered successfully"}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to register tool: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tools/catalog/{tool_id}/status")
    async def update_tool_status(tool_id: str, request: Request):
        """Enable or disable a specific tool."""
        try:
            body = await request.json()
            enabled = body.get("enabled", True)
            hub.capability_router.update_tool_status(tool_id, enabled)
            return {"ok": True, "message": f"Tool status updated to {'enabled' if enabled else 'disabled'}"}
        except Exception as e:
            logger.error(f"Web: Failed to update tool status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # ===== File Access =====

    def _get_file_roots() -> list[Path]:
        roots = []
        for root in hub.config.file_access_roots:
            try:
                roots.append(Path(root).expanduser().resolve())
            except Exception:
                continue
        return roots

    def _is_hidden(path: Path) -> bool:
        return any(part.startswith(".") for part in path.parts)

    def _resolve_file_path(raw_path: str) -> Path:
        if not raw_path:
            raise HTTPException(status_code=400, detail="Path is required")
        roots = _get_file_roots()
        if not roots:
            raise HTTPException(status_code=400, detail="File access not configured")
        candidate = Path(raw_path).expanduser()
        if not candidate.is_absolute():
            candidate = roots[0] / candidate
        resolved = candidate.resolve()
        for root in roots:
            try:
                resolved.relative_to(root)
                return resolved
            except ValueError:
                continue
        raise HTTPException(status_code=403, detail="Path is outside allowed roots")

    @app.get("/files/list")
    async def list_files(request: Request, path: str = ""):
        auth_gate.require_scope(request, "files:read")
        resolved = _resolve_file_path(path or ".")
        if not resolved.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if resolved.is_file():
            return {"path": str(resolved), "entries": []}
        entries = []
        for entry in sorted(resolved.iterdir(), key=lambda p: p.name.lower()):
            if not hub.config.file_access_allow_hidden and _is_hidden(entry):
                continue
            try:
                stat = entry.stat()
            except Exception:
                continue
            entries.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "is_dir": entry.is_dir(),
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                }
            )
        return {"path": str(resolved), "entries": entries}

    @app.get("/files/read")
    async def read_file(request: Request, path: str, mode: str = "text"):
        auth_gate.require_scope(request, "files:read")
        resolved = _resolve_file_path(path)
        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        size = resolved.stat().st_size
        if size > hub.config.file_access_max_bytes:
            raise HTTPException(status_code=413, detail="File too large")
        data = resolved.read_bytes()
        if mode == "base64":
            return {
                "path": str(resolved),
                "mode": mode,
                "content": base64.b64encode(data).decode("ascii"),
            }
        return {
            "path": str(resolved),
            "mode": mode,
            "content": data.decode("utf-8", errors="replace"),
        }

    @app.post("/files/write")
    async def write_file(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        content = body.get("content", "")
        mode = body.get("mode", "text")
        overwrite = bool(body.get("overwrite", True))
        create_parents = bool(body.get("create_parents", True))
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        if resolved.exists() and not overwrite:
            raise HTTPException(status_code=409, detail="File already exists")
        if create_parents:
            resolved.parent.mkdir(parents=True, exist_ok=True)
        if mode == "base64":
            try:
                data = base64.b64decode(content)
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid base64 content")
            resolved.write_bytes(data)
        else:
            resolved.write_text(content, encoding="utf-8")
        return {"path": str(resolved), "ok": True}

    @app.post("/files/mkdir")
    async def mkdir(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        resolved.mkdir(parents=True, exist_ok=True)
        return {"path": str(resolved), "ok": True}

    @app.post("/files/delete")
    async def delete_file(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        if resolved.is_dir():
            raise HTTPException(status_code=400, detail="Refuse to delete directories")
        if resolved.exists():
            resolved.unlink()
        return {"path": str(resolved), "ok": True}
