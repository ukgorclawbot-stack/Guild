from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from loguru import logger
from core.managers import ManagerHub

def register_ui_imaging_routes(app: FastAPI, hub: ManagerHub, ui_imaging_dir: Path):
    def _iter_ui_images(limit: int = 50) -> List[Dict[str, Any]]:
        if not ui_imaging_dir.exists():
            return []
        extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
        entries: List[Dict[str, Any]] = []
        for path in ui_imaging_dir.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in extensions:
                continue
            try:
                stats = path.stat()
                entries.append(
                    {
                        "name": path.name,
                        "path": str(path.relative_to(ui_imaging_dir)).replace(
                            "\\", "/"
                        ),
                        "size_bytes": stats.st_size,
                        "updated_at": datetime.fromtimestamp(
                            stats.st_mtime
                        ).isoformat(),
                    }
                )
            except Exception as exc:
                logger.debug(f"Failed to inspect ui image {path}: {exc}")
        entries.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return entries[:limit]

    def _resolve_ui_image(path_value: str) -> Path:
        candidate = (ui_imaging_dir / path_value).resolve()
        try:
            candidate.relative_to(ui_imaging_dir.resolve())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid path") from exc
        if not candidate.exists() or not candidate.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        return candidate

    @app.get("/ui-imaging/list")
    async def ui_imaging_list(limit: int = 50):
        try:
            return {"images": _iter_ui_images(limit=max(1, min(limit, 200)))}
        except Exception as e:
            logger.error(f"Web: Failed to list ui images: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/ui-imaging/file")
    async def ui_imaging_file(path: str):
        file_path = _resolve_ui_image(path)
        return FileResponse(file_path)
