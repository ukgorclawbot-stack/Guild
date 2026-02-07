# Local Agent Access

The local agent host supports multiple access methods:

## 1) Localhost (same machine)
- HTTP: `http://127.0.0.1:8031`
- WS: `ws://127.0.0.1:8031/ws`

## 2) ngrok tunnel
Start:
```
python -m plugins.local_agent_host.cli tunnel-start --provider ngrok
python -m plugins.local_agent_host.cli tunnel-status
```

## 3) Tailscale Funnel
Start:
```
python -m plugins.local_agent_host.cli tunnel-start --provider tailscale
python -m plugins.local_agent_host.cli tunnel-status
```

## 4) Reverse proxy (Caddy/Nginx/Cloudflare Tunnel)
- Point your proxy at `http://127.0.0.1:8031`
- Use `AAS_LOCAL_AGENT_TOKEN` auth header

## CLI helper
```
python -m plugins.local_agent_host.cli access-methods
python -m plugins.local_agent_host.cli tunnel-list
```
