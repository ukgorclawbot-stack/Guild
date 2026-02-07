# AAS Bridge (VS Code)

Lightweight VS Code extension that calls the AAS Local Agent Host for chat, tool commands, file operations, and session logging.

## Setup
1. Ensure the local agent host is running.
2. In VS Code Settings, configure:
   - `aasBridge.baseUrl` (default `http://127.0.0.1:8031`)
   - `aasBridge.token` (use `AAS_LOCAL_AGENT_TOKEN` if set)
   - `aasBridge.defaultModel` (optional)

## Session logging
By default the extension records session events to `artifacts/merlin/events` in your workspace.

Key settings:
- `aasBridge.session.enabled`
- `aasBridge.session.logDir`
- `aasBridge.session.captureFileContents`
- `aasBridge.session.captureCommandInputs`
- `aasBridge.session.redactPatterns`
- `aasBridge.session.maxContentChars`
- `aasBridge.session.logWorkspaceChanges`
- `aasBridge.session.logFileOpens`
- `aasBridge.session.logFileRenames`
- `aasBridge.session.logFileCreates`
- `aasBridge.session.logFileDeletes`
- `aasBridge.session.logEditorFocus`

## Status bar
The status bar shows the active session ID. Click it to open the session menu.

## Commands
- `AAS: Session Menu`
- `AAS: Start Session Logging`
- `AAS: Stop Session Logging`
- `AAS: Toggle Session Logging`
- `AAS: New Session`
- `AAS: Set Session ID`
- `AAS: Copy Session ID`
- `AAS: Open Session Log`
- `AAS: Open Logs Folder`
- `AAS: Log Note`
- `AAS: Self Test`
- `AAS: Run Tool Command`
- `AAS: Chat`
- `AAS: Chat With Selection`
- `AAS: Read File`
- `AAS: Write File`


## Extension API (for other extensions)
Other VS Code extensions can call into AAS Bridge by activating the extension and using its API.

Type definitions live in `extensions/aas-bridge/api.d.ts` (import via a relative path in your monorepo).

Example (TypeScript/JS):
```ts
import type { AasBridgeApi } from "../extensions/aas-bridge/api";

const ext = vscode.extensions.getExtension<AasBridgeApi>("local.aas-bridge");
if (!ext) {
  throw new Error("AAS Bridge not installed");
}
const api = await ext.activate();
const result = await api.tool("dir", { timeoutSec: 30 });
const data = await api.fs.read("C:\\path\\to\\file.txt");
```

You can also use commands programmatically (kept out of the command palette):
```ts
await vscode.commands.executeCommand("aasBridge.request", {
  path: "/tool",
  method: "POST",
  body: { command: "dir", timeout_sec: 30 }
});
```

API surface (high level):
- `aasBridge.api.enabled` controls whether the API is available.
- `api.request({ path, method, body, headers, sessionId })`
- `api.tool(command, options)`
- `api.fs.read|write|list|stat|delete|mkdir(...)`
- `api.chat.send(payloadOrMessage, options)`
- `api.session.getId|setId|start|stop|new|logEvent(...)`
- `api.config.get|getSession|getApi()`

## Notes
- This extension is a thin bridge; it does not run VS Code extensions inside AAS.
- Use `/v1` compatibility on the local agent host for OpenAI-compatible extensions.
