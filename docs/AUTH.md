# Authentication

The hub supports API tokens and OIDC JWT validation.

## Modes

Set `AAS_AUTH_MODE` to:
- `disabled`
- `token`
- `oidc`
- `oidc_or_token`

## API Tokens

Use either a single token or a JSON list with scopes:

```
AAS_API_TOKEN=single-secret
```

```
AAS_API_TOKENS='[
  {"token":"merlin-key","scopes":["merlin"]},
  {"token":"files-key","scopes":["files:read","files:write"]}
]'
```

Tokens are accepted via `X-AAS-Token` or `Authorization: Bearer <token>`.

## OIDC

Provide issuer + audience or explicit JWKS URL:

```
AAS_OIDC_ISSUER_URL=https://example.auth0.com/
AAS_OIDC_AUDIENCE=https://aas.local
AAS_OIDC_JWKS_URL=
AAS_OIDC_ALLOWED_ALGS=RS256
```

OIDC tokens can be sent via `Authorization: Bearer` or `CF-Access-Jwt-Assertion`
(Cloudflare Access).

## Scopes

Scopes are taken from `scope`, `scp`, or `roles` claims. If a token has no
scopes, it is treated as full access.
