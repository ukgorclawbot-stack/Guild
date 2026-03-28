from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Mapping

import jwt
from fastapi import HTTPException, Request, WebSocket
from jwt import PyJWKClient
from loguru import logger
import requests


@dataclass
class AuthContext:
    subject: Optional[str]
    scopes: List[str]
    auth_type: str


class AuthGate:
    """
    Simple authentication gate for AAS Mission Control.
    """

    def __init__(self, config):
        self.config = config
        self.auth_mode = getattr(config, "auth_mode", "token")
        self._tokens = self._load_tokens()
        self._oidc = self._build_oidc_validator()
        self._oauth_required = bool(
            getattr(config, "github_oauth_client_id", None)
            and getattr(config, "github_oauth_client_secret", None)
        )
        self._has_auth = (
            bool(self._tokens) or self._oidc is not None or self._oauth_required
        )
        self.exempt_paths = [
            "/",
            "/health",
            "/status",
            "/merlin/status",
            "/merlin/operations/capabilities",
            "/.well-known/aas-runtime",
            "/.well-known/aas-bootstrap",
            "/maelstrom/heartbeat",
            "/ws/events",
            "/auth/github/url",
            "/auth/github/callback",
            "/auth/github/session",
            "/webhook/unified",
        ]

    def is_exempt(self, path: str) -> bool:
        return path in self.exempt_paths or path.startswith(("/health", "/status"))

    def authenticate_request(self, request: Request) -> AuthContext:
        if self.auth_mode == "disabled":
            ctx = AuthContext(subject=None, scopes=["*"], auth_type="disabled")
            request.state.auth = ctx
            return ctx
        if not self._has_auth:
            ctx = AuthContext(subject=None, scopes=["*"], auth_type="open")
            request.state.auth = ctx
            return ctx

        token = self._extract_token(request)
        if token:
            ctx = self._authenticate_token(token)
            if ctx:
                request.state.auth = ctx
                return ctx
            ctx = self._authenticate_oidc(token)
            if ctx:
                request.state.auth = ctx
                return ctx

        logger.warning(f"Unauthorized access attempt to {request.url.path}")
        raise HTTPException(status_code=401, detail="Invalid or missing credentials")

    def authenticate_websocket(self, websocket: WebSocket) -> AuthContext:
        if self.auth_mode == "disabled":
            return AuthContext(subject=None, scopes=["*"], auth_type="disabled")
        if not self._has_auth:
            return AuthContext(subject=None, scopes=["*"], auth_type="open")

        token = self._extract_token_values(websocket.headers, websocket.query_params)
        if token:
            ctx = self._authenticate_token(token)
            if ctx:
                return ctx
            ctx = self._authenticate_oidc(token)
            if ctx:
                return ctx

        logger.warning("Unauthorized websocket access attempt")
        raise HTTPException(status_code=401, detail="Invalid or missing credentials")

    def require_scope(self, request: Request, scope: str) -> None:
        ctx = getattr(request.state, "auth", None)
        if ctx is None:
            ctx = self.authenticate_request(request)
        if "*" in ctx.scopes or scope in ctx.scopes:
            return
        raise HTTPException(status_code=403, detail=f"Missing scope: {scope}")

    def _load_tokens(self) -> Dict[str, List[str]]:
        tokens: Dict[str, List[str]] = {}
        raw = os.getenv("AAS_API_TOKENS")
        if raw:
            try:
                payload = json.loads(raw)
                if isinstance(payload, list):
                    for entry in payload:
                        token = entry.get("token")
                        scopes = entry.get("scopes") or entry.get("scope") or []
                        if token:
                            tokens[token] = _normalize_scopes(scopes)
                elif isinstance(payload, dict):
                    for token, scopes in payload.items():
                        tokens[token] = _normalize_scopes(scopes)
            except json.JSONDecodeError:
                logger.warning("AAS_API_TOKENS is not valid JSON")
        single = os.getenv("AAS_API_TOKEN")
        if single:
            tokens.setdefault(single, ["*"])
        return tokens

    def _authenticate_token(self, token: str) -> Optional[AuthContext]:
        if self.auth_mode not in {"token", "oidc_or_token"}:
            return None
        scopes = self._tokens.get(token)
        if scopes is None:
            return None
        if not scopes:
            scopes = ["*"]
        return AuthContext(subject="api-token", scopes=scopes, auth_type="token")

    def _authenticate_oidc(self, token: str) -> Optional[AuthContext]:
        if self.auth_mode not in {"oidc", "oidc_or_token"}:
            return None
        if not self._oidc:
            return None
        try:
            claims = self._oidc.validate(token)
        except Exception as exc:
            logger.debug(f"OIDC validation failed: {exc}")
            return None
        scopes = _extract_scopes(claims) or ["*"]
        subject = claims.get("sub")
        return AuthContext(subject=subject, scopes=scopes, auth_type="oidc")

    def _extract_token(self, request: Request) -> Optional[str]:
        header_token = request.headers.get("X-AAS-Token")
        if header_token:
            return header_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            return auth_header.split(" ", 1)[1].strip()
        cf_header = request.headers.get("CF-Access-Jwt-Assertion")
        if cf_header:
            return cf_header.strip()
        return None

    def _extract_token_values(
        self, headers: Mapping[str, str], query_params: Mapping[str, str]
    ) -> Optional[str]:
        header_token = headers.get("X-AAS-Token") or headers.get("x-aas-token")
        if header_token:
            return header_token
        auth_header = headers.get("Authorization") or headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            return auth_header.split(" ", 1)[1].strip()
        cf_header = headers.get("CF-Access-Jwt-Assertion") or headers.get(
            "cf-access-jwt-assertion"
        )
        if cf_header:
            return cf_header.strip()
        token = query_params.get("token") if query_params else None
        if token:
            return token
        return None

    def _build_oidc_validator(self) -> Optional["OIDCValidator"]:
        if self.auth_mode not in {"oidc", "oidc_or_token"}:
            return None
        issuer = getattr(self.config, "oidc_issuer_url", None)
        audience = getattr(self.config, "oidc_audience", None)
        jwks_url = getattr(self.config, "oidc_jwks_url", None)
        algs_raw = getattr(self.config, "oidc_allowed_algs", None) or "RS256"
        algs = [alg.strip() for alg in algs_raw.split(",") if alg.strip()]
        if not jwks_url and issuer:
            jwks_url = _discover_jwks_url(issuer)
        if not jwks_url:
            logger.warning("OIDC auth enabled but no JWKS URL configured")
            return None
        return OIDCValidator(
            jwks_url=jwks_url, issuer=issuer, audience=audience, algs=algs
        )


class OIDCValidator:
    def __init__(
        self,
        *,
        jwks_url: str,
        issuer: Optional[str],
        audience: Optional[str],
        algs: List[str],
    ) -> None:
        self.jwks_url = jwks_url
        self.issuer = issuer
        self.audience = audience
        self.algs = algs
        self._jwk_client = PyJWKClient(jwks_url)

    def validate(self, token: str) -> dict:
        signing_key = self._jwk_client.get_signing_key_from_jwt(token)
        options = {"verify_aud": bool(self.audience)}
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=self.algs,
            audience=self.audience,
            issuer=self.issuer,
            options=options,
        )


def _discover_jwks_url(issuer: str) -> Optional[str]:
    try:
        url = issuer.rstrip("/") + "/.well-known/openid-configuration"
        response = requests.get(url, timeout=5)
        if response.status_code != 200:
            return None
        data = response.json()
        return data.get("jwks_uri")
    except Exception:
        return None


def _normalize_scopes(scopes: object) -> List[str]:
    if isinstance(scopes, str):
        return [s for s in scopes.replace(",", " ").split() if s]
    if isinstance(scopes, list):
        return [str(s) for s in scopes if s]
    return []


def _extract_scopes(claims: dict) -> List[str]:
    if "scope" in claims:
        return _normalize_scopes(claims["scope"])
    if "scp" in claims:
        return _normalize_scopes(claims["scp"])
    if "roles" in claims:
        return _normalize_scopes(claims["roles"])
    return []
