from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles


def register_public_routes(
    app: FastAPI,
    *,
    public_dir: Path,
    index_path: Optional[Path] = None,
) -> None:
    """Register public (unauthenticated) routes.

    Kept small and self-contained so the main web_server can be carved into
    modules without changing behavior.
    """

    public_index = index_path or (public_dir / "index.html")

    # Serve assets folder if it exists
    assets_dir = public_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    # Serve lite folder if it exists
    lite_dir = public_dir / "lite"
    if lite_dir.exists():
        app.mount("/lite", StaticFiles(directory=str(lite_dir)), name="lite")

    @app.get("/", include_in_schema=False)
    async def public_home():
        if public_index.exists():
            return HTMLResponse(public_index.read_text(encoding="utf-8"))
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Aaroneous Automation Suite</title></head>"
            "<body><h1>Aaroneous Automation Suite</h1>"
            "<p>Hub: <a href='https://hub.aaroneous.me'>hub.aaroneous.me</a></p>"
            "</body></html>"
        )
