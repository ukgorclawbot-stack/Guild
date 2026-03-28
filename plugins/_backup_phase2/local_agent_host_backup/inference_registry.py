from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def _utc_from_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def _safe_ext_list(exts: Iterable[str] | None) -> list[str]:
    out: list[str] = []
    for e in exts or []:
        e = str(e or "").strip().lower()
        if not e:
            continue
        if not e.startswith("."):
            e = "." + e
        if e not in out:
            out.append(e)
    return out


@dataclass
class ModelEntry:
    model_id: str
    path: str
    fmt: str
    size_bytes: int
    mtime_utc: str
    tags: list[str]


def infer_tags(*, model_id: str, path: str) -> list[str]:
    mid = (model_id or "").lower()
    p = (path or "").lower().replace("\\", "/")

    tags: list[str] = ["local"]

    if "mmproj" in mid or "mmproj" in p:
        tags.append("mmproj")
    if "embed" in mid or "embed" in p or "embedding" in mid:
        tags.append("embedding")
    if "coder" in mid or "coder" in p:
        tags.append("coder")
    if "instruct" in mid or "instruct" in p or "-it-" in mid or "-it-" in p:
        tags.append("instruct")
    if "vl" in mid or "/vl-" in p or "vision" in mid:
        tags.append("vision")

    # Preserve insertion order while deduping.
    out: list[str] = []
    for t in tags:
        if t not in out:
            out.append(t)
    return out


def default_model_roots() -> list[str]:
    roots_raw = os.getenv("AAS_INFERENCE_MODEL_ROOTS")
    if roots_raw:
        return [p.strip() for p in roots_raw.split(",") if p.strip()]
    # Safer default: no scanning unless explicitly configured.
    return []


def scan_models(
    *,
    roots: list[str],
    extensions: list[str] | None = None,
    max_depth: int = 4,
    max_entries: int = 200,
) -> tuple[list[ModelEntry], bool]:
    exts = _safe_ext_list(extensions) or [".gguf"]
    max_depth = max(1, int(max_depth))
    max_entries = max(1, int(max_entries))

    entries: list[ModelEntry] = []
    truncated = False

    def _walk(root: Path, depth: int) -> None:
        nonlocal truncated
        if truncated:
            return
        if depth > max_depth:
            return
        try:
            for child in root.iterdir():
                if truncated:
                    return
                try:
                    if child.is_dir():
                        _walk(child, depth + 1)
                        continue
                    if child.suffix.lower() not in exts:
                        continue
                    st = child.stat()
                    entries.append(
                        ModelEntry(
                            model_id=child.stem,
                            path=str(child),
                            fmt=child.suffix.lower().lstrip("."),
                            size_bytes=int(st.st_size),
                            mtime_utc=_utc_from_ts(st.st_mtime),
                            tags=infer_tags(model_id=child.stem, path=str(child)),
                        )
                    )
                    if len(entries) >= max_entries:
                        truncated = True
                        return
                except Exception:
                    continue
        except Exception:
            return

    for raw in roots:
        p = Path(raw).expanduser()
        if not p.exists() or not p.is_dir():
            continue
        _walk(p, depth=1)
        if truncated:
            break

    return entries, truncated
