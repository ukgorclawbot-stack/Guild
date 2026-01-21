from __future__ import annotations

from typing import Any, Dict, List, Optional

import requests
from loguru import logger


def search_repositories(
    query: str,
    token: Optional[str] = None,
    per_page: int = 5,
    timeout: int = 15,
) -> Dict[str, Any]:
    """Search GitHub repositories and return normalized results."""
    if not query:
        return {"items": [], "error": "empty_query"}

    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": max(1, min(per_page, 50)),
    }

    try:
        response = requests.get(
            "https://api.github.com/search/repositories",
            headers=headers,
            params=params,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        logger.warning(f"GitHub search failed: {exc}")
        return {"items": [], "error": str(exc)}

    if response.status_code != 200:
        logger.warning(
            "GitHub search returned %s: %s",
            response.status_code,
            response.text[:200],
        )
        return {
            "items": [],
            "error": f"status_{response.status_code}",
            "message": response.text[:200],
        }

    try:
        payload = response.json()
    except ValueError as exc:
        logger.warning(f"GitHub search JSON parse failed: {exc}")
        return {"items": [], "error": "invalid_json"}

    items: List[Dict[str, Any]] = []
    for repo in payload.get("items", []):
        items.append(
            {
                "name": repo.get("full_name") or repo.get("name"),
                "description": repo.get("description") or "",
                "url": repo.get("html_url"),
                "stars": repo.get("stargazers_count", 0),
                "language": repo.get("language"),
                "updated_at": repo.get("updated_at"),
                "license": (repo.get("license") or {}).get("spdx_id"),
            }
        )

    return {"items": items, "error": None}
