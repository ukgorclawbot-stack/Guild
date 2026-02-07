export interface AasRequestOptions {
  path: string;
  method?: string;
  body?: any;
  headers?: Record<string, string>;
  sessionId?: string;
}

export interface ToolOptions {
  timeoutSec?: number;
  sessionId?: string;
}

export interface FsReadOptions {
  encoding?: string;
  sessionId?: string;
}

export interface FsWriteOptions {
  encoding?: string;
  overwrite?: boolean;
  sessionId?: string;
}

export interface FsListOptions {
  recursive?: boolean;
  sessionId?: string;
}

export interface FsStatOptions {
  sessionId?: string;
}

export interface FsDeleteOptions {
  sessionId?: string;
}

export interface FsMkdirOptions {
  parents?: boolean;
  sessionId?: string;
}

export interface ChatOptions {
  model?: string;
  sessionId?: string;
}

export interface SessionApi {
  getId(): string | null;
  setId(value: string | null): void;
  start(): void;
  stop(): void;
  new(): void;
  logEvent(eventType: string, data?: any): void;
}

export interface SessionConfig {
  enabled: boolean;
  logDir: string;
  captureFileContents: boolean;
  captureCommandInputs: boolean;
  maxContentChars: number;
  redactPatterns: string[];
  logWorkspaceEvents: boolean;
  logWorkspaceChanges: boolean;
  logFileSaves: boolean;
  logFileOpens: boolean;
  logFileRenames: boolean;
  logFileCreates: boolean;
  logFileDeletes: boolean;
  logEditorFocus: boolean;
  logDebugSessions: boolean;
  logTasks: boolean;
  logTerminals: boolean;
}

export interface AasBridgeConfig {
  baseUrl: string;
  token: string;
  timeoutSec: number;
  defaultModel: string;
}

export interface ApiConfig {
  enabled: boolean;
}

export interface AasBridgeApi {
  request(options: AasRequestOptions): Promise<any>;
  tool(command: string, options?: ToolOptions): Promise<any>;
  fs: {
    read(pathname: string, options?: FsReadOptions): Promise<any>;
    write(pathname: string, content: string, options?: FsWriteOptions): Promise<any>;
    list(pathname: string, options?: FsListOptions): Promise<any>;
    stat(pathname: string, options?: FsStatOptions): Promise<any>;
    delete(pathname: string, options?: FsDeleteOptions): Promise<any>;
    mkdir(pathname: string, options?: FsMkdirOptions): Promise<any>;
  };
  chat: {
    send(payloadOrMessage: any, options?: ChatOptions): Promise<any>;
  };
  session: SessionApi;
  config: {
    get(): AasBridgeConfig;
    getSession(): SessionConfig;
    getApi(): ApiConfig;
  };
}
