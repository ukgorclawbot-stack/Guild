import secrets
from datetime import datetime
from urllib.parse import urlencode
from typing import Dict, Any, Optional
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from loguru import logger
from core.managers import ManagerHub

oauth_state_cache: Dict[str, Any] = {}

def register_auth_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/auth/github/url")
    async def github_oauth_url(request: Request, client_state: str | None = None):
        """Return the GitHub OAuth authorization URL (or fallback login URL)."""
        client_id = getattr(hub.config, "github_oauth_client_id", None)
        authorize_url = (
            getattr(hub.config, "github_oauth_authorize_url", None)
            or "https://github.com/login/oauth/authorize"
        )
        if not client_id:
            return {
                "configured": False,
                "url": "https://github.com/login",
                "message": "GitHub OAuth not configured (missing GITHUB_OAUTH_CLIENT_ID).",
            }

        redirect_uri = getattr(hub.config, "github_oauth_redirect_uri", None)
        if not redirect_uri:
            redirect_uri = str(request.base_url) + "auth/github/callback"
        scopes = getattr(hub.config, "github_oauth_scopes", None) or ""
        state = client_state or secrets.token_urlsafe(16)
        oauth_state_cache[state] = {
            "created_at": datetime.utcnow().isoformat(),
            "status": "pending",
            "token": None,
            "user": None,
            "error": None,
        }
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": scopes,
            "state": state,
        }
        poll_url = str(request.base_url) + f"auth/github/session?state={state}"
        return {
            "configured": True,
            "url": f"{authorize_url}?{urlencode(params)}",
            "redirect_uri": redirect_uri,
            "state": state,
            "poll_url": poll_url,
        }

    @app.get("/auth/github/session")
    async def github_oauth_session(
        request: Request, state: str | None = None, consume: bool = False
    ):
        """Check the OAuth session state and return a token when ready."""
        if not state:
            raise HTTPException(status_code=400, detail="Missing state")
        entry = oauth_state_cache.get(state)
        if not entry:
            return {"status": "unknown"}
        status = entry.get("status") or "pending"
        payload = {
            "status": status,
            "error": entry.get("error"),
            "user": entry.get("user"),
            "token": entry.get("token"),
        }
        if consume and status == "ready":
            oauth_state_cache.pop(state, None)
        return payload

    @app.get("/auth/github/callback", response_class=HTMLResponse)
    async def github_oauth_callback(
        request: Request,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
    ):
        """Capture GitHub OAuth callback data and exchange for a session token."""
        payload = {
            "received_at": datetime.utcnow().isoformat(),
            "code": code,
            "state": state,
            "error": error,
        }

        entry = oauth_state_cache.get(state) if state else None
        if entry is None and state:
            entry = {
                "created_at": datetime.utcnow().isoformat(),
                "status": "pending",
                "token": None,
                "user": None,
                "error": None,
            }
            oauth_state_cache[state] = entry

        if error:
            logger.warning(f"OAuth Callback Error: {error}")
            if entry:
                entry["status"] = "error"
                entry["error"] = error
            return _render_oauth_response(payload, error=error)

        if not code:
            err = "No code provided in callback"
            if entry:
                entry["status"] = "error"
                entry["error"] = err
            return _render_oauth_response(payload, error=err)

        if not entry:
            # Fallback if state was not found or not provided (shouldn't happen in normal flow)
            entry = {"status": "processing"}
            if state:
                oauth_state_cache[state] = entry

        client_id = getattr(hub.config, "github_oauth_client_id", None)
        client_secret = getattr(hub.config, "github_oauth_client_secret", None)

        if not client_id or not client_secret:
            err = "OAuth credentials not configured on server"
            entry["status"] = "error"
            entry["error"] = err
            return _render_oauth_response(payload, error=err)

        redirect_uri = getattr(hub.config, "github_oauth_redirect_uri", None)
        if not redirect_uri:
            redirect_uri = str(request.base_url) + "auth/github/callback"

        token_url = getattr(hub.config, "github_oauth_token_url", None)
        if not token_url:
            token_url = "https://github.com/login/oauth/access_token"

        data = {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    token_url,
                    data=data,
                    headers={"Accept": "application/json"},
                )
                res.raise_for_status()
                token_data = res.json()

                if "error" in token_data:
                    err = token_data.get("error_description", token_data.get("error"))
                    entry["status"] = "error"
                    entry["error"] = err
                    return _render_oauth_response(payload, error=err)

                access_token = token_data.get("access_token")

                if access_token:
                    # Fetch user info
                    user_url = getattr(hub.config, "github_api_url", None)
                    if not user_url:
                        user_url = "https://api.github.com/user"

                    user_res = await client.get(
                        user_url,
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Accept": "application/json",
                            "User-Agent": "AAS-Mission-Control",
                        },
                    )
                    user_res.raise_for_status()
                    user_data = user_res.json()

                    # Generate a session token
                    from core.security.auth import generate_session_token

                    session_token = generate_session_token(
                        str(user_data.get("id")),
                        user_data.get("login"),
                        roles=["admin"],
                    )

                    entry["status"] = "ready"
                    entry["token"] = session_token
                    entry["user"] = {
                        "id": user_data.get("id"),
                        "login": user_data.get("login"),
                        "name": user_data.get("name"),
                        "avatar_url": user_data.get("avatar_url"),
                    }
                    payload["token"] = session_token
                    payload["user"] = entry["user"]

                    # Persist session to store
                    # The implementation details of this depend on how sessions are stored
                    # This is a placeholder for where that logic would go.

                    return _render_oauth_response(payload)
                else:
                    err = "No access token in response"
                    entry["status"] = "error"
                    entry["error"] = err
                    return _render_oauth_response(payload, error=err)

        except Exception as e:
            logger.error(f"Failed to exchange OAuth code: {e}")
            err = str(e)
            entry["status"] = "error"
            entry["error"] = err
            return _render_oauth_response(payload, error=err)

def _render_oauth_response(payload: dict, error: str | None = None) -> HTMLResponse:
    import json
    data_str = json.dumps(payload)
    if error:
        status_text = f"Authentication Failed: {error}"
        color = "red"
    else:
        status_text = "Authentication Successful! You can close this window."
        color = "green"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>AAS Authentication</title>
        <style>
            body {{ font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; background-color: #f0f0f0; margin: 0; }}
            .container {{ background-color: white; padding: 2rem; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); text-align: center; max-width: 80%; }}
            h1 {{ color: {color}; }}
            pre {{ background-color: #eee; padding: 1rem; border-radius: 4px; overflow-x: auto; text-align: left; font-size: 0.9em; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{status_text}</h1>
            <p>Processing payload:</p>
            <pre>{data_str}</pre>
            <script>
                // Attempt to send message to parent window if opened as popup
                if (window.opener) {{
                    window.opener.postMessage({{ type: 'oauth_callback', payload: {data_str} }}, '*');
                    setTimeout(() => window.close(), 3000);
                }}
            </script>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html)
