# AAS Local MCP Server (Python, stdio)

This is a minimal MCP server for local development. It runs with stdio transport by default.

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

## Run (stdio)

```bash
python server.py
```

## Run (HTTP) for AAS ping testing

```bash
MCP_TRANSPORT=streamable-http MCP_HOST=127.0.0.1 MCP_PORT=8001 python server.py
```

## Notes
- The AAS MCP client (`core/integrations/mcp_client.py`) currently uses HTTP ping. If you want the AAS `/mcp/ping` flow to succeed, use the HTTP transport.
- For stdio usage with a client, configure the client to launch this server as a stdio command.
