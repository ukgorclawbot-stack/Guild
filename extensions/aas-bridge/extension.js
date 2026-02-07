const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const os = require("os");
const crypto = require("crypto");

let outputChannel;
let statusBarItem;

const sessionState = {
  enabled: false,
  id: null,
  logPath: null,
  startedAt: null,
  fileStats: new Map()
};

function getConfig() {
  const cfg = vscode.workspace.getConfiguration("aasBridge");
  const baseUrl = (cfg.get("baseUrl", "http://127.0.0.1:8031") || "").replace(/\/+$/, "");
  return {
    baseUrl,
    token: cfg.get("token", ""),
    timeoutSec: cfg.get("timeoutSec", 120),
    defaultModel: cfg.get("defaultModel", "")
  };
}

function getSessionConfig() {
  const cfg = vscode.workspace.getConfiguration("aasBridge");
  return {
    enabled: cfg.get("session.enabled", true),
    logDir: cfg.get("session.logDir", "artifacts/merlin/events"),
    captureFileContents: cfg.get("session.captureFileContents", false),
    captureCommandInputs: cfg.get("session.captureCommandInputs", true),
    maxContentChars: cfg.get("session.maxContentChars", 4000),
    redactPatterns: cfg.get("session.redactPatterns", []),
    logWorkspaceEvents: cfg.get("session.logWorkspaceEvents", true),
    logWorkspaceChanges: cfg.get("session.logWorkspaceChanges", true),
    logFileSaves: cfg.get("session.logFileSaves", true),
    logFileOpens: cfg.get("session.logFileOpens", true),
    logFileRenames: cfg.get("session.logFileRenames", true),
    logFileCreates: cfg.get("session.logFileCreates", true),
    logFileDeletes: cfg.get("session.logFileDeletes", true),
    logEditorFocus: cfg.get("session.logEditorFocus", true),
    logDebugSessions: cfg.get("session.logDebugSessions", true),
    logTasks: cfg.get("session.logTasks", true),
    logTerminals: cfg.get("session.logTerminals", false)
  };
}


function getApiConfig() {
  const cfg = vscode.workspace.getConfiguration("aasBridge");
  return {
    enabled: cfg.get("api.enabled", true)
  };
}

function assertApiEnabled() {
  if (!getApiConfig().enabled) {
    throw new Error("AAS Bridge API is disabled in settings");
  }
}

function getOutputChannel() {
  if (!outputChannel) {
    outputChannel = vscode.window.createOutputChannel("AAS Bridge");
  }
  return outputChannel;
}

function ensureStatusBar() {
  if (!statusBarItem) {
    statusBarItem = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      100
    );
    statusBarItem.command = "aasBridge.showSessionMenu";
  }
  updateStatusBar();
  return statusBarItem;
}

function updateStatusBar() {
  if (!statusBarItem) {
    return;
  }
  const idLabel = sessionState.id ? sessionState.id.slice(0, 8) : "session";
  statusBarItem.text = sessionState.enabled ? `AAS ${idLabel}` : "AAS off";
  statusBarItem.tooltip = sessionState.enabled
    ? `AAS session ${sessionState.id || ""}`
    : "AAS session logging is off";
  statusBarItem.show();
}

function buildHeaders(token) {
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (sessionState.id) {
    headers["X-Merlin-Session-Id"] = sessionState.id;
  }
  return headers;
}

function resolveLogDir(logDir) {
  if (!logDir) {
    return null;
  }
  const folders = vscode.workspace.workspaceFolders || [];
  const base = folders.length ? folders[0].uri.fsPath : os.homedir();
  return path.isAbsolute(logDir) ? logDir : path.join(base, logDir);
}

function hashText(text) {
  return crypto.createHash("sha256").update(text, "utf8").digest("hex");
}

function truncateText(text, maxChars) {
  if (typeof text !== "string") {
    return text;
  }
  if (text.length <= maxChars) {
    return text;
  }
  return `${text.slice(0, maxChars)}\n...<truncated>`;
}

function redactText(text, patterns, maxChars) {
  if (typeof text !== "string") {
    return text;
  }
  let result = text;
  for (const pattern of patterns || []) {
    try {
      const regex = new RegExp(pattern, "gi");
      result = result.replace(regex, "<redacted>");
    } catch {
      // ignore invalid regex
    }
  }
  return truncateText(result, maxChars);
}

function sanitizeData(value, cfg) {
  if (Array.isArray(value)) {
    return value.map((item) => sanitizeData(item, cfg));
  }
  if (value && typeof value === "object") {
    const output = {};
    for (const [key, item] of Object.entries(value)) {
      output[key] = sanitizeData(item, cfg);
    }
    return output;
  }
  if (typeof value === "string") {
    return redactText(value, cfg.redactPatterns, cfg.maxContentChars);
  }
  return value;
}

function appendEvent(eventType, data) {
  const cfg = getSessionConfig();
  if (!cfg.enabled || !sessionState.enabled || !sessionState.logPath) {
    return;
  }
  const event = {
    schema: "MerlinSessionEvent",
    version: "1.0.0",
    timestamp: new Date().toISOString(),
    session_id: sessionState.id,
    source: { service: "vscode", component: "aas-bridge" },
    event_type: eventType,
    data: sanitizeData(data || {}, cfg)
  };
  try {
    fs.mkdirSync(path.dirname(sessionState.logPath), { recursive: true });
    fs.appendFileSync(sessionState.logPath, JSON.stringify(event) + os.EOL, "utf8");
  } catch (err) {
    const output = getOutputChannel();
    output.appendLine(`AAS Bridge log error: ${err.message}`);
  }
}

function startSession(reason) {
  const cfg = getSessionConfig();
  if (!cfg.enabled) {
    sessionState.enabled = false;
    updateStatusBar();
    return;
  }
  if (!sessionState.id) {
    sessionState.id = `${Date.now().toString(36)}-${Math.random()
      .toString(36)
      .slice(2, 8)}`;
  }
  if (sessionState.enabled) {
    updateStatusBar();
    return;
  }
  const logDir = resolveLogDir(cfg.logDir);
  if (!logDir) {
    sessionState.enabled = false;
    updateStatusBar();
    return;
  }
  sessionState.enabled = true;
  sessionState.startedAt = new Date().toISOString();
  sessionState.logPath = path.join(logDir, `vscode-${sessionState.id}.jsonl`);
  sessionState.fileStats.clear();
  appendEvent("session_start", { reason, log_path: sessionState.logPath });
  updateStatusBar();
}

function stopSession(reason) {
  if (!sessionState.enabled) {
    return;
  }
  appendEvent("session_stop", { reason });
  sessionState.enabled = false;
  updateStatusBar();
}

function newSession(reason) {
  if (sessionState.enabled) {
    stopSession("rotate");
  }
  sessionState.id = null;
  startSession(reason);
}

function logWorkspaceOpened() {
  const cfg = getSessionConfig();
  if (!cfg.logWorkspaceEvents) {
    return;
  }
  const folders = (vscode.workspace.workspaceFolders || []).map((folder) => ({
    name: folder.name,
    path: folder.uri.fsPath
  }));
  appendEvent("workspace_opened", { folders });
}

function logWorkspaceChanged(event) {
  const cfg = getSessionConfig();
  if (!cfg.logWorkspaceChanges) {
    return;
  }
  appendEvent("workspace_changed", {
    added: event.added.map((folder) => folder.uri.fsPath),
    removed: event.removed.map((folder) => folder.uri.fsPath)
  });
}

function logFileSaved(document) {
  const cfg = getSessionConfig();
  if (!cfg.logFileSaves) {
    return;
  }
  const text = document.getText();
  const stats = {
    path: document.uri.fsPath,
    language_id: document.languageId,
    line_count: document.lineCount,
    char_count: text.length,
    is_dirty: document.isDirty,
    is_untitled: document.isUntitled
  };
  const hash = hashText(text);
  const prior = sessionState.fileStats.get(document.uri.fsPath);
  if (prior) {
    stats.previous_hash = prior.hash;
    stats.line_delta = document.lineCount - prior.lineCount;
  }
  stats.hash = hash;
  sessionState.fileStats.set(document.uri.fsPath, {
    hash,
    lineCount: document.lineCount
  });
  if (cfg.captureFileContents) {
    stats.content = redactText(text, cfg.redactPatterns, cfg.maxContentChars);
  }
  appendEvent("file_saved", stats);
}

function logFileOpened(document) {
  const cfg = getSessionConfig();
  if (!cfg.logFileOpens) {
    return;
  }
  appendEvent("file_opened", {
    path: document.uri.fsPath,
    language_id: document.languageId,
    is_untitled: document.isUntitled
  });
}

function logFileClosed(document) {
  const cfg = getSessionConfig();
  if (!cfg.logFileOpens) {
    return;
  }
  appendEvent("file_closed", {
    path: document.uri.fsPath,
    language_id: document.languageId
  });
}

function logEditorFocus(editor) {
  const cfg = getSessionConfig();
  if (!cfg.logEditorFocus) {
    return;
  }
  if (!editor || !editor.document) {
    appendEvent("editor_focus", { path: null });
    return;
  }
  appendEvent("editor_focus", {
    path: editor.document.uri.fsPath,
    language_id: editor.document.languageId
  });
}

function logFileCreates(event) {
  const cfg = getSessionConfig();
  if (!cfg.logFileCreates) {
    return;
  }
  appendEvent("file_created", {
    paths: event.files.map((file) => file.fsPath)
  });
}

function logFileDeletes(event) {
  const cfg = getSessionConfig();
  if (!cfg.logFileDeletes) {
    return;
  }
  appendEvent("file_deleted", {
    paths: event.files.map((file) => file.fsPath)
  });
}

function logFileRenames(event) {
  const cfg = getSessionConfig();
  if (!cfg.logFileRenames) {
    return;
  }
  appendEvent("file_renamed", {
    files: event.files.map((file) => ({
      old: file.oldUri.fsPath,
      new: file.newUri.fsPath
    }))
  });
}

async function requestJson(pathname, method, body, extraHeaders, sessionId) {
  const { baseUrl, token, timeoutSec } = getConfig();
  const url = `${baseUrl}${pathname}`;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutSec * 1000);
  const headers = buildHeaders(token);
  if (sessionId) {
    headers["X-Merlin-Session-Id"] = sessionId;
  }
  if (extraHeaders) {
    Object.assign(headers, extraHeaders);
  }
  const options = {
    method,
    headers,
    signal: controller.signal
  };
  if (body !== undefined) {
    options.body = JSON.stringify(body);
  }
  let resp;
  try {
    resp = await fetch(url, options);
  } finally {
    clearTimeout(timeout);
  }
  const text = await resp.text();
  if (!resp.ok) {
    throw new Error(`${resp.status} ${resp.statusText} ${text}`.trim());
  }
  if (!text) {
    return {};
  }
  try {
    return JSON.parse(text);
  } catch {
    return { text };
  }
}


async function requestAas(options) {
  assertApiEnabled();
  if (!options || !options.path) {
    throw new Error("requestAas requires a path");
  }
  const method = options.method || "POST";
  return requestJson(
    options.path,
    method,
    options.body,
    options.headers,
    options.sessionId
  );
}

async function toolCall(command, options) {
  assertApiEnabled();
  const payload = {
    command,
    timeout_sec: options && options.timeoutSec ? options.timeoutSec : getConfig().timeoutSec
  };
  return requestAas({
    path: "/tool",
    method: "POST",
    body: payload,
    sessionId: options && options.sessionId
  });
}

async function fsReadCall(pathname, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/read",
    method: "POST",
    body: {
      path: pathname,
      encoding: (options && options.encoding) || "utf-8"
    },
    sessionId: options && options.sessionId
  });
}

async function fsWriteCall(pathname, content, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/write",
    method: "POST",
    body: {
      path: pathname,
      content: content || "",
      encoding: (options && options.encoding) || "utf-8",
      overwrite: options && options.overwrite !== undefined ? options.overwrite : true
    },
    sessionId: options && options.sessionId
  });
}

async function fsListCall(pathname, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/list",
    method: "POST",
    body: {
      path: pathname,
      recursive: options && options.recursive ? true : false
    },
    sessionId: options && options.sessionId
  });
}

async function fsStatCall(pathname, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/stat",
    method: "POST",
    body: {
      path: pathname
    },
    sessionId: options && options.sessionId
  });
}

async function fsDeleteCall(pathname, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/delete",
    method: "POST",
    body: {
      path: pathname
    },
    sessionId: options && options.sessionId
  });
}

async function fsMkdirCall(pathname, options) {
  assertApiEnabled();
  return requestAas({
    path: "/fs/mkdir",
    method: "POST",
    body: {
      path: pathname,
      parents: options && options.parents ? true : false
    },
    sessionId: options && options.sessionId
  });
}

async function chatRaw(payload, options) {
  assertApiEnabled();
  let body = payload;
  if (typeof payload === "string") {
    body = { message: payload };
  }
  if (options && options.model) {
    body = { ...(body || {}), model: options.model };
  }
  return requestAas({
    path: "/chat",
    method: "POST",
    body,
    sessionId: options && options.sessionId
  });
}

function renderResult(result) {
  if (result && result.choices && result.choices.length) {
    const choice = result.choices[0] || {};
    const message = choice.message || {};
    return message.content || choice.text || JSON.stringify(result, null, 2);
  }
  return JSON.stringify(result, null, 2);
}

async function runToolCommand() {
  const command = await vscode.window.showInputBox({
    prompt: "Command to run via AAS /tool"
  });
  if (!command) {
    return;
  }
  const cfg = getSessionConfig();
  const { timeoutSec } = getConfig();
  const start = Date.now();
  try {
    const result = await requestJson("/tool", "POST", {
      command,
      timeout_sec: timeoutSec
    });
    const durationMs = Date.now() - start;
    appendEvent("tool_command", {
      command: cfg.captureCommandInputs ? command : "<redacted>",
      duration_ms: durationMs,
      exit_code: result.exit_code,
      stdout: cfg.captureCommandInputs
        ? truncateText(result.stdout || "", cfg.maxContentChars)
        : undefined,
      stderr: cfg.captureCommandInputs
        ? truncateText(result.stderr || "", cfg.maxContentChars)
        : undefined
    });
    const output = getOutputChannel();
    output.clear();
    if (result.stdout) {
      output.appendLine(result.stdout);
    }
    if (result.stderr) {
      output.appendLine(result.stderr);
    }
    if (!result.stdout && !result.stderr) {
      output.appendLine(renderResult(result));
    }
    output.show(true);
  } catch (err) {
    appendEvent("tool_error", {
      command: cfg.captureCommandInputs ? command : "<redacted>",
      error: err.message
    });
    throw err;
  }
}

async function chat() {
  const message = await vscode.window.showInputBox({
    prompt: "Message to send via AAS /chat"
  });
  if (!message) {
    return;
  }
  const cfg = getSessionConfig();
  const { defaultModel } = getConfig();
  const payload = { message };
  if (defaultModel) {
    payload.model = defaultModel;
  }
  const start = Date.now();
  try {
    const result = await requestJson("/chat", "POST", payload);
    const durationMs = Date.now() - start;
    appendEvent("chat", {
      message: cfg.captureCommandInputs ? message : "<redacted>",
      model: defaultModel || null,
      duration_ms: durationMs,
      response: cfg.captureCommandInputs
        ? truncateText(renderResult(result), cfg.maxContentChars)
        : undefined
    });
    const output = getOutputChannel();
    output.clear();
    output.appendLine(renderResult(result));
    output.show(true);
  } catch (err) {
    appendEvent("chat_error", {
      message: cfg.captureCommandInputs ? message : "<redacted>",
      error: err.message
    });
    throw err;
  }
}

async function chatWithSelection() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) {
    vscode.window.showErrorMessage("No active editor for selection.");
    return;
  }
  const cfg = getSessionConfig();
  const selection = editor.selection;
  let snippet = editor.document.getText(selection);
  let location = "";
  if (!snippet) {
    const line = editor.document.lineAt(selection.active.line);
    snippet = line.text;
    location = `line ${selection.active.line + 1}`;
  } else {
    location = `lines ${selection.start.line + 1}-${selection.end.line + 1}`;
  }
  snippet = truncateText(snippet, cfg.maxContentChars);
  const question = await vscode.window.showInputBox({
    prompt: "Question about the selection"
  });
  if (question === undefined) {
    return;
  }
  const filePath = editor.document.uri.fsPath;
  const message = `Question: ${question || "Review this selection."}\n\nFile: ${filePath}\n${location}\n\n${snippet}`;
  const { defaultModel } = getConfig();
  const payload = { message };
  if (defaultModel) {
    payload.model = defaultModel;
  }
  const start = Date.now();
  try {
    const result = await requestJson("/chat", "POST", payload);
    const durationMs = Date.now() - start;
    appendEvent("chat_with_selection", {
      path: filePath,
      location,
      selection_chars: snippet.length,
      question: cfg.captureCommandInputs ? question : "<redacted>",
      duration_ms: durationMs
    });
    const output = getOutputChannel();
    output.clear();
    output.appendLine(renderResult(result));
    output.show(true);
  } catch (err) {
    appendEvent("chat_error", {
      message: cfg.captureCommandInputs ? message : "<redacted>",
      error: err.message
    });
    throw err;
  }
}

async function readFile() {
  const editor = vscode.window.activeTextEditor;
  const defaultPath = editor && editor.document && editor.document.uri && editor.document.uri.fsPath;
  const filePath = await vscode.window.showInputBox({
    prompt: "Path to read via AAS /fs/read",
    value: defaultPath || ""
  });
  if (!filePath) {
    return;
  }
  const start = Date.now();
  const result = await requestJson("/fs/read", "POST", {
    path: filePath,
    encoding: "utf-8"
  });
  const durationMs = Date.now() - start;
  appendEvent("fs_read", {
    path: filePath,
    duration_ms: durationMs,
    bytes: (result.content || "").length
  });
  const content = result && result.content !== undefined ? result.content : "";
  const doc = await vscode.workspace.openTextDocument({
    content,
    language: "plaintext"
  });
  await vscode.window.showTextDocument(doc, { preview: false });
}

async function writeFile() {
  const editor = vscode.window.activeTextEditor;
  const defaultPath = editor && editor.document && editor.document.uri && editor.document.uri.fsPath;
  const filePath = await vscode.window.showInputBox({
    prompt: "Path to write via AAS /fs/write",
    value: defaultPath || ""
  });
  if (!filePath) {
    return;
  }
  let content;
  if (editor) {
    content = editor.document.getText();
  } else {
    content = await vscode.window.showInputBox({
      prompt: "Content to write"
    });
  }
  if (content === undefined) {
    return;
  }
  const start = Date.now();
  await requestJson("/fs/write", "POST", {
    path: filePath,
    content,
    encoding: "utf-8",
    overwrite: true
  });
  const durationMs = Date.now() - start;
  appendEvent("fs_write", {
    path: filePath,
    duration_ms: durationMs,
    bytes: content.length
  });
  vscode.window.showInformationMessage("AAS write complete");
}

async function openSessionLog() {
  if (!sessionState.logPath) {
    vscode.window.showInformationMessage("No session log available yet.");
    return;
  }
  const doc = await vscode.workspace.openTextDocument(sessionState.logPath);
  await vscode.window.showTextDocument(doc, { preview: false });
}

async function openLogsFolder() {
  const cfg = getSessionConfig();
  const logDir = resolveLogDir(cfg.logDir);
  if (!logDir) {
    vscode.window.showErrorMessage("Unable to resolve log directory.");
    return;
  }
  await vscode.commands.executeCommand("revealFileInOS", vscode.Uri.file(logDir));
}

async function copySessionId() {
  if (!sessionState.id) {
    vscode.window.showInformationMessage("No session ID available.");
    return;
  }
  await vscode.env.clipboard.writeText(sessionState.id);
  vscode.window.showInformationMessage("Session ID copied to clipboard.");
}


function setSessionIdValue(value) {
  sessionState.id = value || null;
  updateStatusBar();
  if (!sessionState.enabled) {
    startSession("set_session_id");
  }
}

async function setSessionId() {
  const input = await vscode.window.showInputBox({
    prompt: "Set a session ID (leave empty to auto-generate)"
  });
  if (input === undefined) {
    return;
  }
  sessionState.id = input.trim() || null;
  updateStatusBar();
  if (!sessionState.enabled) {
    startSession("set_session_id");
  }
}

async function logNote() {
  const note = await vscode.window.showInputBox({
    prompt: "Add a note to the session log"
  });
  if (note === undefined) {
    return;
  }
  appendEvent("note", { text: note });
}


async function selfTest() {
  const cfg = getSessionConfig();
  const filePath = "self-test";
  appendEvent("self_test", {
    note: "self-test event",
    max_content_chars: cfg.maxContentChars,
    log_dir: cfg.logDir,
    session_id: sessionState.id
  });
  const payload = {
    message: "Self-test ping from AAS Bridge"
  };
  const { defaultModel } = getConfig();
  if (defaultModel) {
    payload.model = defaultModel;
  }
  try {
    const result = await requestJson("/chat", "POST", payload);
    const output = getOutputChannel();
    output.clear();
    output.appendLine("AAS Bridge self-test complete");
    output.appendLine(renderResult(result));
    output.show(true);
  } catch (err) {
    const output = getOutputChannel();
    output.clear();
    output.appendLine("AAS Bridge self-test failed");
    output.appendLine(err.message);
    output.show(true);
    throw err;
  }
}

async function showSessionMenu() {
  const isEnabled = sessionState.enabled;
  const items = [
    {
      label: isEnabled ? "Stop session logging" : "Start session logging",
      value: "toggle"
    },
    {
      label: "New session",
      value: "new"
    },
    {
      label: "Set session ID",
      value: "set"
    },
    {
      label: "Copy session ID",
      value: "copy"
    },
    {
      label: "Open session log",
      value: "openLog"
    },
    {
      label: "Open logs folder",
      value: "openFolder"
    },
    {
      label: "Add note",
      value: "note"
    }
  ];
  const pick = await vscode.window.showQuickPick(items, {
    placeHolder: "AAS session actions"
  });
  if (!pick) {
    return;
  }
  switch (pick.value) {
    case "toggle":
      if (isEnabled) {
        stopSession("menu");
      } else {
        startSession("menu");
      }
      break;
    case "new":
      newSession("menu");
      break;
    case "set":
      await setSessionId();
      break;
    case "copy":
      await copySessionId();
      break;
    case "openLog":
      await openSessionLog();
      break;
    case "openFolder":
      await openLogsFolder();
      break;
    case "note":
      await logNote();
      break;
    default:
      break;
  }
}


function buildApi() {
  return {
    request: requestAas,
    tool: toolCall,
    fs: {
      read: fsReadCall,
      write: fsWriteCall,
      list: fsListCall,
      stat: fsStatCall,
      delete: fsDeleteCall,
      mkdir: fsMkdirCall
    },
    chat: {
      send: chatRaw
    },
    session: {
      getId: () => sessionState.id,
      setId: setSessionIdValue,
      start: () => startSession("api"),
      stop: () => stopSession("api"),
      new: () => newSession("api"),
      logEvent: appendEvent
    },
    config: {
      get: getConfig,
      getSession: getSessionConfig,
      getApi: getApiConfig
    }
  };
}

function activate(context) {
  ensureStatusBar();
  startSession("activate");
  logWorkspaceOpened();

  context.subscriptions.push(statusBarItem);

  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.startSession", () => {
      startSession("command");
      vscode.window.showInformationMessage("AAS session logging started");
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.stopSession", () => {
      stopSession("command");
      vscode.window.showInformationMessage("AAS session logging stopped");
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.toggleSession", () => {
      if (sessionState.enabled) {
        stopSession("toggle");
        vscode.window.showInformationMessage("AAS session logging stopped");
      } else {
        startSession("toggle");
        vscode.window.showInformationMessage("AAS session logging started");
      }
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.newSession", () => {
      newSession("command");
      vscode.window.showInformationMessage("AAS session reset");
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.setSessionId", () => setSessionId())
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.copySessionId", () => copySessionId())
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.openSessionLog", () => openSessionLog())
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.openLogsFolder", () => openLogsFolder())
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.logNote", () => logNote())
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.selfTest", () => selfTest().catch((err) => {
      vscode.window.showErrorMessage(`AAS self-test error: ${err.message}`);
    }))
  );


  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.request", (options) => requestAas(options || {}))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.tool", (options) => {
      const opts = options || {};
      return toolCall(opts.command, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsRead", (options) => {
      const opts = options || {};
      return fsReadCall(opts.path, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsWrite", (options) => {
      const opts = options || {};
      return fsWriteCall(opts.path, opts.content, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsList", (options) => {
      const opts = options || {};
      return fsListCall(opts.path, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsStat", (options) => {
      const opts = options || {};
      return fsStatCall(opts.path, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsDelete", (options) => {
      const opts = options || {};
      return fsDeleteCall(opts.path, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.fsMkdir", (options) => {
      const opts = options || {};
      return fsMkdirCall(opts.path, opts);
    })
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.chatRaw", (options) => {
      const opts = options || {};
      return chatRaw(opts.payload, opts);
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.showSessionMenu", () => showSessionMenu())
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.runTool", () => runToolCommand().catch((err) => {
      vscode.window.showErrorMessage(`AAS tool error: ${err.message}`);
    }))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.chat", () => chat().catch((err) => {
      vscode.window.showErrorMessage(`AAS chat error: ${err.message}`);
    }))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.chatWithSelection", () => chatWithSelection().catch((err) => {
      vscode.window.showErrorMessage(`AAS chat error: ${err.message}`);
    }))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.readFile", () => readFile().catch((err) => {
      vscode.window.showErrorMessage(`AAS read error: ${err.message}`);
    }))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridge.writeFile", () => writeFile().catch((err) => {
      vscode.window.showErrorMessage(`AAS write error: ${err.message}`);
    }))
  );

  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument((document) => {
      logFileOpened(document);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidCloseTextDocument((document) => {
      logFileClosed(document);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidSaveTextDocument((document) => {
      logFileSaved(document);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidChangeWorkspaceFolders((event) => {
      logWorkspaceChanged(event);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidCreateFiles((event) => {
      logFileCreates(event);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidDeleteFiles((event) => {
      logFileDeletes(event);
    })
  );
  context.subscriptions.push(
    vscode.workspace.onDidRenameFiles((event) => {
      logFileRenames(event);
    })
  );
  context.subscriptions.push(
    vscode.window.onDidChangeActiveTextEditor((editor) => {
      logEditorFocus(editor);
    })
  );

  context.subscriptions.push(
    vscode.debug.onDidStartDebugSession((session) => {
      const cfg = getSessionConfig();
      if (cfg.logDebugSessions) {
        appendEvent("debug_start", { name: session.name, type: session.type });
      }
    })
  );

  context.subscriptions.push(
    vscode.debug.onDidTerminateDebugSession((session) => {
      const cfg = getSessionConfig();
      if (cfg.logDebugSessions) {
        appendEvent("debug_stop", { name: session.name, type: session.type });
      }
    })
  );

  context.subscriptions.push(
    vscode.tasks.onDidStartTask((event) => {
      const cfg = getSessionConfig();
      if (cfg.logTasks) {
        appendEvent("task_start", {
          name: event.execution.task.name,
          source: event.execution.task.source,
          definition: event.execution.task.definition
        });
      }
    })
  );

  context.subscriptions.push(
    vscode.tasks.onDidEndTaskProcess((event) => {
      const cfg = getSessionConfig();
      if (cfg.logTasks) {
        appendEvent("task_end", {
          name: event.execution.task.name,
          exit_code: event.exitCode
        });
      }
    })
  );

  context.subscriptions.push(
    vscode.window.onDidOpenTerminal((terminal) => {
      const cfg = getSessionConfig();
      if (cfg.logTerminals) {
        appendEvent("terminal_open", { name: terminal.name });
      }
    })
  );

  context.subscriptions.push(
    vscode.window.onDidCloseTerminal((terminal) => {
      const cfg = getSessionConfig();
      if (cfg.logTerminals) {
        appendEvent("terminal_close", { name: terminal.name });
      }
    })
  );

  context.subscriptions.push(
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration("aasBridge.session.enabled")) {
        const cfg = getSessionConfig();
        if (!cfg.enabled && sessionState.enabled) {
          stopSession("config_disable");
        } else if (cfg.enabled && !sessionState.enabled) {
          startSession("config_enable");
        }
      }
      if (event.affectsConfiguration("aasBridge.session.logDir")) {
        if (sessionState.enabled) {
          newSession("log_dir_changed");
        }
      }
      updateStatusBar();
    })
  );
  return buildApi();
}

function deactivate() {
  stopSession("deactivate");
}

module.exports = {
  activate,
  deactivate
};
