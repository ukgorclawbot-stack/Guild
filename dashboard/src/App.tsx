import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { invoke } from '@tauri-apps/api/core';
import {
  LayoutDashboard,
  ListTodo,
  Activity,
  Terminal,
  Settings,
  Shield,
  Zap,
  CheckCircle2,
  Clock,
  AlertCircle,
  User,
  ChevronDown,
  ChevronRight,
  Github,
  Server
} from 'lucide-react';

interface Task {
  id: string;
  title: string;
  priority: string;
  status: string;
  assignee: string;
  updated: string;
}

interface Agent {
  session_id: string;
  agent_name: string;
  agent_version: string;
  capabilities: {
    strengths?: string[];
    languages?: string[];
    context_window?: string;
    best_for?: string[];
  };
  current_task: string | null;
  active_tasks: number;
  last_activity: string;
}

interface OllamaModel {
  name: string;
  size: number;
  details: {
    parameter_size: string;
    quantization_level: string;
  };
}

interface Event {
  timestamp: string;
  type: string;
  message: string;
  color: string;
  traceId?: string;
}

interface HealthMetrics {
  cpu_usage: string;
  cpu_progress: number;
  memory_usage: string;
  memory_progress: number;
  network_latency: string;
  network_progress: number;
  database_load: string;
  database_progress: number;
}

interface HealthSummary {
  status: string;
  health_score: string;
  uptime: string;
  metrics: HealthMetrics;
}

interface FullConfig {
  openai_model: string;
  debug_mode: boolean;
  policy_mode: string;
  autonomy_level: string;
  require_consent: boolean;
  allow_screenshots: boolean;
  ollama_url: string;
  lm_studio_url: string;
  batch_auto_monitor: boolean;
  batch_monitor_enabled: boolean;
  batch_monitor_scan_interval: number;
  batch_monitor_check_interval: number;
  batch_monitor_min_tasks: number;
  batch_monitor_max_tasks: number;
  batch_monitor_max_concurrent: number;
  batch_monitor_max_tasks_per_batch: number;
  batch_monitor_dry_run: boolean;
  encryption_enabled: boolean;
  responses_api_enabled: boolean;
  enable_web_search: boolean;
  enable_file_search: boolean;
  enable_code_interpreter: boolean;
  ngrok_enabled: boolean;
  ngrok_region: string;
  ngrok_port: number;
  ngrok_configured: boolean;
}

interface Batch {
  id: string;
  status: string;
  metadata: Record<string, unknown>;
  request_counts?: {
    total: number;
    completed: number;
    failed: number;
  };
}

interface GitJob {
  id: string;
  sha?: string;
  delivery?: string;
  status?: string;
  openai_status?: string;
  updated?: string;
  created?: string;
}

interface MerlinStatus {
  status?: string;
  state?: string;
  [key: string]: unknown;
}

interface MerlinSeedStatus {
  status?: string;
  target?: number;
  increment?: number;
  current_total?: number;
  batch_index?: number;
  elapsed_seconds?: number;
  eta_seconds?: number | null;
  throughput_per_min?: number;
  eta_seconds_rolling?: number | null;
  throughput_per_min_rolling?: number;
  updated_at?: string;
  prompt_set?: string;
  [key: string]: unknown;
}

interface MaelstromStatus {
  success?: boolean;
  sync?: string;
  sync_state?: string;
  zone?: string;
  zone_world?: string | null;
  guards?: string;
  guards_state?: string;
  warnings?: string[];
  warning_count?: number;
  stale?: boolean;
  age_seconds?: number | null;
  updated?: string;
  schema_valid?: boolean | null;
  source?: string;
}

interface MaelstromScript {
  name?: string;
  description?: string;
  run_state?: string;
  run_state_code?: string;
  kind?: string;
  validation_errors?: string[];
}

interface MaelstromScriptsResponse {
  success?: boolean;
  scripts?: MaelstromScript[];
  current_session?: {
    script_name?: string;
    running?: boolean;
  } | null;
  dry_run?: boolean;
  player_preview_mode?: boolean;
}

interface MaelstromMacrosResponse {
  success?: boolean;
  macros?: Array<{
    name: string;
    updated_at?: string | null;
  }>;
}

interface MaelstromSettingsResponse {
  success?: boolean;
  settings?: {
    client_id?: string;
    profile?: string;
    policy_mode?: string;
    policy_loaded_utc?: string | null;
    allow_live_automation?: boolean;
    resolution?: string;
  } | null;
}

interface MaelstromTelemetryResponse {
  success?: boolean;
  metrics?: {
    health?: number;
    mana?: number;
    energy?: number;
    gold?: number;
  } | null;
}

interface MaelstromBotsResponse {
  success?: boolean;
  bots?: Array<{
    bot_id?: string;
    name?: string;
    status?: string;
  }>;
}

interface MaelstromOverlayResponse {
  success?: boolean;
  snapshot?: Record<string, unknown>;
  widgets?: Array<{
    plugin_id?: string;
    name?: string;
    version?: string;
    required_profile?: string;
  }>;
}

interface DesktopConfig {
  api_base_url?: string | null;
  workspace_root?: string | null;
}

interface HubStatus {
  workspace_root?: string | null;
  pid?: number | null;
  pid_file?: string | null;
  running?: boolean;
  error?: string;
}

interface MyFortressHealth {
  status?: string;
  home_assistant?: string;
  frigate?: string;
}

interface MyFortressSystemInfo {
  platform?: string;
  platform_release?: string;
  python_version?: string;
  app_version?: string;
  start_time?: number;
}

const LOCAL_API_BASE = 'http://localhost:8000';
const REMOTE_API_BASE = 'http://hub.aaroneous.me';
const API_BASE_STORAGE_KEY = 'aas_api_base_url';
const HOMEGATEWAY_BASE = (import.meta.env.VITE_HOMEGATEWAY_URL || 'http://127.0.0.1:8100').replace(/\/$/, '');

const resolveApiBase = (): string => {
  const envBase = import.meta.env.VITE_API_BASE_URL;
  if (envBase) return envBase;
  if (typeof window !== 'undefined') {
    try {
      const stored = window.localStorage.getItem(API_BASE_STORAGE_KEY);
      if (stored) return stored;
    } catch {
      // ignore storage errors
    }
  }
  if (typeof window === 'undefined') return REMOTE_API_BASE;
  const origin = window.location.origin;
  if (!origin || origin === 'null') return REMOTE_API_BASE;
  if (origin.startsWith('http://localhost') || origin.startsWith('http://127.0.0.1')) {
    return LOCAL_API_BASE;
  }
  try {
    if (new URL(origin).hostname === 'hub.aaroneous.me') return origin;
  } catch {
    return REMOTE_API_BASE;
  }
  return REMOTE_API_BASE;
};

const API_BASE = resolveApiBase().replace(/\/$/, '');
const WS_BASE = API_BASE.replace(/^http/, 'ws');
const API_TIMEOUT_MS = 8000;

const normalizeStatus = (status: string): string => {
  const key = status.trim().toLowerCase();
  if (key === 'in progress' || key === 'in_progress') return 'In Progress';
  if (key === 'done' || key === 'completed') return 'Done';
  if (key === 'queued' || key === 'queue') return 'Queued';
  if (key === 'blocked') return 'Blocked';
  if (key === 'error' || key === 'failed') return 'Error';
  return status;
};

const getErrorMessage = (err: unknown): string => {
  if (err instanceof Error && err.message) return err.message;
  if (typeof err === 'string') return err;
  return 'Unknown error';
};

function App() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [activeTab, setActiveTab] = useState('overview');
  const [showCompletedTasks, setShowCompletedTasks] = useState(false);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchStats, setBatchStats] = useState({ total: 0, configured: false, cost_savings: '0%' });
  const [autoMonitorEnabled, setAutoMonitorEnabled] = useState(false);
  const [batchMinTasks, setBatchMinTasks] = useState(3);
  const [batchMaxTasks, setBatchMaxTasks] = useState(50);
  const [batchScanInterval, setBatchScanInterval] = useState(60);
  const [batchCheckInterval, setBatchCheckInterval] = useState(60);
  const [batchMaxConcurrent, setBatchMaxConcurrent] = useState(5);
  const [batchTasksPerBatch, setBatchTasksPerBatch] = useState(20);
  const [batchMonitorEnabled, setBatchMonitorEnabled] = useState(true);
  const [batchMonitorDryRun, setBatchMonitorDryRun] = useState(false);
  const [ollamaModels, setOllamaModels] = useState<OllamaModel[]>([]);
  const [ollamaStatus, setOllamaStatus] = useState<'online' | 'offline'>('offline');
  const [lmStudioStatus, setLmStudioStatus] = useState<'online' | 'offline'>('offline');
  const [lmStudioUrl, setLmStudioUrl] = useState('http://localhost:1234');
  const [ngrokRegion, setNgrokRegion] = useState('us');
  const [ngrokPort, setNgrokPort] = useState(8000);
  const [health, setHealth] = useState<HealthSummary | null>(null);
  const [config, setConfig] = useState<FullConfig | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [toast, setToast] = useState<{ message: string; color: string } | null>(null);
  const [gitStatus, setGitStatus] = useState<{ branch?: string; status?: string[]; error?: string }>({});
  const [batchSummary, setBatchSummary] = useState<{ batches_submitted?: number; batches_completed?: number; tasks_processed?: number; total_cost_saved?: number }>({});
  const [githubJobs, setGithubJobs] = useState<GitJob[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [dataErrors, setDataErrors] = useState<Record<string, string>>({});
  const [merlinStatus, setMerlinStatus] = useState<MerlinStatus | null>(null);
  const [merlinSeedStatus, setMerlinSeedStatus] = useState<MerlinSeedStatus | null>(null);
  const [maelstromStatus, setMaelstromStatus] = useState<MaelstromStatus | null>(null);
  const [maelstromScripts, setMaelstromScripts] = useState<MaelstromScriptsResponse | null>(null);
  const [maelstromMacros, setMaelstromMacros] = useState<MaelstromMacrosResponse | null>(null);
  const [maelstromSettings, setMaelstromSettings] = useState<MaelstromSettingsResponse | null>(null);
  const [maelstromTelemetry, setMaelstromTelemetry] = useState<MaelstromTelemetryResponse | null>(null);
  const [maelstromBots, setMaelstromBots] = useState<MaelstromBotsResponse | null>(null);
  const [maelstromOverlay, setMaelstromOverlay] = useState<MaelstromOverlayResponse | null>(null);
  const [systemsLoading, setSystemsLoading] = useState(false);
  const [systemsError, setSystemsError] = useState<string | null>(null);
  const [remoteDomain, setRemoteDomain] = useState('');
  const [remoteGithubQuery, setRemoteGithubQuery] = useState('');
  const [remoteIncludeGithub, setRemoteIncludeGithub] = useState(false);
  const [remoteRunMimic, setRemoteRunMimic] = useState(true);
  const [remoteAudit, setRemoteAudit] = useState<Record<string, unknown> | null>(null);
  const [remotePlan, setRemotePlan] = useState<Record<string, unknown> | null>(null);
  const [remoteLoading, setRemoteLoading] = useState(false);
  const [remoteError, setRemoteError] = useState<string | null>(null);
  const [patchPayload, setPatchPayload] = useState('{\n  "type": "note",\n  "target": "dashboard",\n  "message": "hello from AAS"\n}');
  const [patchResult, setPatchResult] = useState<Record<string, unknown> | null>(null);
  const [patchStatus, setPatchStatus] = useState<Record<string, unknown> | null>(null);
  const [patchError, setPatchError] = useState<string | null>(null);
  const isDesktop = useMemo(
    () => typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window,
    []
  );
  const hasLoadedRef = useRef(false);
  const [desktopConfig, setDesktopConfig] = useState<DesktopConfig | null>(null);
  const [desktopApiBase, setDesktopApiBase] = useState('');
  const [desktopWorkspaceRoot, setDesktopWorkspaceRoot] = useState('');
  const [desktopConfigError, setDesktopConfigError] = useState<string | null>(null);
  const [desktopSaving, setDesktopSaving] = useState(false);
  const [hubStatus, setHubStatus] = useState<HubStatus | null>(null);
  const [hubError, setHubError] = useState<string | null>(null);
  const [trayDndEnabled, setTrayDndEnabled] = useState<boolean | null>(null);
  const [trayDndSaving, setTrayDndSaving] = useState(false);
  const [trayError, setTrayError] = useState<string | null>(null);
  const [homeGatewayHealth, setHomeGatewayHealth] = useState<MyFortressHealth | null>(null);
  const [homeGatewayInfo, setHomeGatewayInfo] = useState<MyFortressSystemInfo | null>(null);
  const [homeGatewayLatency, setHomeGatewayLatency] = useState<number | null>(null);
  const [homeGatewayError, setHomeGatewayError] = useState<string | null>(null);
  const upsertBatch = useCallback((incoming: Batch) => {
    setBatches(prev => {
      const idx = prev.findIndex(b => b.id === incoming.id);
      if (idx === -1) {
        return [incoming, ...prev].slice(0, 50);
      }
      const updated = [...prev];
      updated[idx] = { ...updated[idx], ...incoming };
      return updated;
    });
  }, []);
  const upsertTask = useCallback((incoming: Partial<Task> & { id: string }) => {
    setTasks(prev => {
      const idx = prev.findIndex(t => t.id === incoming.id);
      if (idx === -1) {
        return [{
          id: incoming.id,
          title: incoming.title || incoming.id,
          priority: incoming.priority || 'Medium',
          status: incoming.status || 'Queued',
          assignee: incoming.assignee || '-',
          updated: new Date().toISOString()
        }, ...prev].slice(0, 200);
      }
      const updated = [...prev];
      updated[idx] = { ...updated[idx], ...incoming, updated: new Date().toISOString() };
      return updated;
    });
  }, []);

  const normalizedTasks = tasks.map(task => ({
    ...task,
    status: normalizeStatus(task.status),
  }));
  const activeTasks = normalizedTasks.filter(task => task.status !== 'Done');
  const completedTasks = normalizedTasks.filter(task => task.status === 'Done');
  const healthTrend =
    health?.status === 'healthy'
      ? 'Stable'
      : health?.status === 'warning'
        ? 'Warning'
        : health?.status === 'critical'
          ? 'Alert'
          : '---';

  const formatMaybe = (value: unknown): string => {
    if (value === null || value === undefined || value === '') return '—';
    return String(value);
  };

  const formatBool = (value: boolean | null | undefined): string => {
    if (value === null || value === undefined) return '—';
    return value ? 'Yes' : 'No';
  };

  const formatDuration = (seconds?: number | null): string => {
    if (seconds === null || seconds === undefined) return '—';
    if (seconds < 60) return `${Math.round(seconds)}s`;
    const mins = Math.floor(seconds / 60);
    const hrs = Math.floor(mins / 60);
    const remMins = mins % 60;
    return hrs > 0 ? `${hrs}h ${remMins}m` : `${mins}m`;
  };

  const formatRate = (value?: number | null): string => {
    if (value === null || value === undefined) return '—';
    return `${value.toFixed(1)}/min`;
  };

  const fetchJson = async <T,>(url: string, signal: AbortSignal): Promise<T | null> => {
    try {
      const res = await fetch(url, { signal });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  };

  const fetchSystems = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    setSystemsLoading(true);
    setSystemsError(null);
    try {
      const [
        merlinData,
        merlinSeedData,
        maelstromStatusData,
        maelstromScriptsData,
        maelstromMacrosData,
        maelstromSettingsData,
        maelstromTelemetryData,
        maelstromBotsData,
        maelstromOverlayData
      ] = await Promise.all([
        fetchJson<MerlinStatus>(`${API_BASE}/merlin/status`, controller.signal),
        fetchJson<MerlinSeedStatus>(`${API_BASE}/merlin/seed/status`, controller.signal),
        fetchJson<MaelstromStatus>(`${API_BASE}/maelstrom/status`, controller.signal),
        fetchJson<MaelstromScriptsResponse>(`${API_BASE}/maelstrom/scripts`, controller.signal),
        fetchJson<MaelstromMacrosResponse>(`${API_BASE}/maelstrom/macros`, controller.signal),
        fetchJson<MaelstromSettingsResponse>(`${API_BASE}/maelstrom/settings`, controller.signal),
        fetchJson<MaelstromTelemetryResponse>(`${API_BASE}/maelstrom/telemetry`, controller.signal),
        fetchJson<MaelstromBotsResponse>(`${API_BASE}/maelstrom/bots`, controller.signal),
        fetchJson<MaelstromOverlayResponse>(`${API_BASE}/maelstrom/overlay`, controller.signal)
      ]);
      setMerlinStatus(merlinData);
      setMerlinSeedStatus(merlinSeedData);
      setMaelstromStatus(maelstromStatusData);
      setMaelstromScripts(maelstromScriptsData);
      setMaelstromMacros(maelstromMacrosData);
      setMaelstromSettings(maelstromSettingsData);
      setMaelstromTelemetry(maelstromTelemetryData);
      setMaelstromBots(maelstromBotsData);
      setMaelstromOverlay(maelstromOverlayData);
      const hasAnyData = [
        merlinData,
        merlinSeedData,
        maelstromStatusData,
        maelstromScriptsData,
        maelstromMacrosData,
        maelstromSettingsData,
        maelstromTelemetryData,
        maelstromBotsData,
        maelstromOverlayData
      ].some(value => value !== null);
      setSystemsError(hasAnyData ? null : 'Systems endpoints unavailable');
    } finally {
      clearTimeout(timeout);
      setSystemsLoading(false);
    }
  }, []);

  const loadDesktopConfig = useCallback(async () => {
    if (!isDesktop) return;
    setDesktopConfigError(null);
    try {
      const config = await invoke<DesktopConfig>('get_app_config');
      setDesktopConfig(config);
      setDesktopApiBase(config.api_base_url ?? '');
      setDesktopWorkspaceRoot(config.workspace_root ?? '');
      if (config.api_base_url) {
        try {
          window.localStorage.setItem(API_BASE_STORAGE_KEY, config.api_base_url);
        } catch {
          /* ignore storage errors */
        }
      }
    } catch (err) {
      setDesktopConfigError(getErrorMessage(err));
    }
  }, [isDesktop]);

  const saveDesktopConfig = useCallback(async () => {
    if (!isDesktop) return;
    setDesktopSaving(true);
    setDesktopConfigError(null);
    const payload: DesktopConfig = {
      api_base_url: desktopApiBase.trim() || null,
      workspace_root: desktopWorkspaceRoot.trim() || null
    };
    try {
      const saved = await invoke<DesktopConfig>('set_app_config', { config: payload });
      setDesktopConfig(saved);
      if (saved.api_base_url) {
        window.localStorage.setItem(API_BASE_STORAGE_KEY, saved.api_base_url);
      } else {
        window.localStorage.removeItem(API_BASE_STORAGE_KEY);
      }
      window.location.reload();
    } catch (err) {
      setDesktopConfigError(getErrorMessage(err));
    } finally {
      setDesktopSaving(false);
    }
  }, [desktopApiBase, desktopWorkspaceRoot, isDesktop]);

  const refreshHubStatus = useCallback(async () => {
    if (!isDesktop) return;
    setHubError(null);
    try {
      const status = await invoke<HubStatus>('hub_status');
      setHubStatus(status);
    } catch (err) {
      setHubError(getErrorMessage(err));
    }
  }, [isDesktop]);

  const refreshTrayDnd = useCallback(async () => {
    if (!isDesktop) return;
    setTrayError(null);
    try {
      const enabled = await invoke<boolean>('tray_get_dnd');
      setTrayDndEnabled(enabled);
    } catch (err) {
      setTrayError(getErrorMessage(err));
    }
  }, [isDesktop]);

  const runHubAction = useCallback(async (action: 'hub_start' | 'hub_stop' | 'hub_restart') => {
    if (!isDesktop) return;
    setHubError(null);
    try {
      await invoke(action);
      await refreshHubStatus();
    } catch (err) {
      setHubError(getErrorMessage(err));
    }
  }, [isDesktop, refreshHubStatus]);

  const toggleTrayDnd = useCallback(async () => {
    if (!isDesktop || trayDndEnabled === null) return;
    setTrayDndSaving(true);
    setTrayError(null);
    try {
      const enabled = await invoke<boolean>('tray_set_dnd', { enabled: !trayDndEnabled });
      setTrayDndEnabled(enabled);
    } catch (err) {
      setTrayError(getErrorMessage(err));
    } finally {
      setTrayDndSaving(false);
    }
  }, [isDesktop, trayDndEnabled]);

  const openLogsDir = useCallback(async () => {
    if (!isDesktop) return;
    try {
      await invoke('open_logs_dir');
    } catch (err) {
      setDesktopConfigError(getErrorMessage(err));
    }
  }, [isDesktop]);

  const openWorkspaceDir = useCallback(async () => {
    if (!isDesktop) return;
    try {
      await invoke('open_workspace_dir');
    } catch (err) {
      setDesktopConfigError(getErrorMessage(err));
    }
  }, [isDesktop]);

  const fetchHomeGateway = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    setHomeGatewayError(null);
    try {
      const started = performance.now();
      const healthRes = await fetch(`${HOMEGATEWAY_BASE}/health`, { signal: controller.signal });
      if (healthRes.ok) {
        const healthData = await healthRes.json();
        setHomeGatewayHealth(healthData);
        setHomeGatewayLatency(Math.round(performance.now() - started));
      } else {
        setHomeGatewayHealth(null);
        setHomeGatewayLatency(null);
      }
      const infoRes = await fetch(`${HOMEGATEWAY_BASE}/system/info`, { signal: controller.signal });
      if (infoRes.ok) {
        setHomeGatewayInfo(await infoRes.json());
      } else {
        setHomeGatewayInfo(null);
      }
    } catch (err) {
      setHomeGatewayError(getErrorMessage(err));
      setHomeGatewayHealth(null);
      setHomeGatewayInfo(null);
      setHomeGatewayLatency(null);
    } finally {
      clearTimeout(timeout);
    }
  }, []);

  const fetchData = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    const errors: Record<string, string> = {};
    let coreReachable = false;
    const isInitialLoad = !hasLoadedRef.current;

    if (isInitialLoad) {
      setIsLoading(true);
    } else {
      setIsRefreshing(true);
    }
    setApiError(null);

    const recordError = (key: string, err: unknown) => {
      errors[key] = getErrorMessage(err);
    };

    try {
      try {
        const healthRes = await fetch(`${API_BASE}/health`, { signal: controller.signal });
        if (!healthRes.ok) throw new Error(`Health ${healthRes.status}`);
        const healthData = await healthRes.json();
        setHealth(healthData);
        coreReachable = true;
      } catch (err) {
        recordError('health', err);
      }

      try {
        const configRes = await fetch(`${API_BASE}/config/all`, { signal: controller.signal });
        if (!configRes.ok) throw new Error(`Config ${configRes.status}`);
        const configData = await configRes.json();
        setConfig(configData);
        setLmStudioUrl(configData.lm_studio_url);
        setAutoMonitorEnabled(configData.batch_auto_monitor);
        setBatchMonitorEnabled(configData.batch_monitor_enabled ?? true);
        setBatchMinTasks(configData.batch_monitor_min_tasks ?? 3);
        setBatchMaxTasks(configData.batch_monitor_max_tasks ?? 50);
        setBatchMaxConcurrent(configData.batch_monitor_max_concurrent ?? 5);
        setBatchTasksPerBatch(configData.batch_monitor_max_tasks_per_batch ?? 20);
        setBatchMonitorDryRun(configData.batch_monitor_dry_run ?? false);
        setBatchScanInterval(configData.batch_monitor_scan_interval ?? 60);
        setBatchCheckInterval(configData.batch_monitor_check_interval ?? 60);
        setNgrokRegion(configData.ngrok_region || 'us');
        setNgrokPort(typeof configData.ngrok_port === 'number' ? configData.ngrok_port : 8000);
        coreReachable = true;
      } catch (err) {
        recordError('config', err);
      }

      try {
        const tasksRes = await fetch(`${API_BASE}/tasks`, { signal: controller.signal });
        if (!tasksRes.ok) throw new Error(`Tasks ${tasksRes.status}`);
        const tasksData = await tasksRes.json();
        setTasks(tasksData.tasks || []);
        coreReachable = true;
      } catch (err) {
        recordError('tasks', err);
      }

      try {
        const agentsRes = await fetch(`${API_BASE}/agents`, { signal: controller.signal });
        if (!agentsRes.ok) throw new Error(`Agents ${agentsRes.status}`);
        const agentsData = await agentsRes.json();
        setAgents(agentsData || []);
        coreReachable = true;
      } catch (err) {
        recordError('agents', err);
      }

      try {
        const gitRes = await fetch(`${API_BASE}/git/status`, { signal: controller.signal });
        if (!gitRes.ok) throw new Error(`Git ${gitRes.status}`);
        setGitStatus(await gitRes.json());
      } catch (err) {
        recordError('git', err);
      }

      try {
        const jobsRes = await fetch(`${API_BASE}/github/jobs?limit=50`, { signal: controller.signal });
        if (!jobsRes.ok) throw new Error(`GitHub jobs ${jobsRes.status}`);
        const data = await jobsRes.json();
        setGithubJobs(data.jobs || []);
      } catch (err) {
        recordError('github', err);
      }

      try {
        const batchRes = await fetch(`${API_BASE}/batch/status`, { signal: controller.signal });
        if (!batchRes.ok) throw new Error(`Batch status ${batchRes.status}`);
        const batchData = await batchRes.json();
        setBatches(batchData.active_batches || []);
        setBatchStats({
          total: (batchData.active_batches || []).length,
          configured: batchData.configured || false,
          cost_savings: batchData.cost_savings || '0%'
        });
        if (batchData.auto_monitor_enabled !== undefined) {
          setAutoMonitorEnabled(batchData.auto_monitor_enabled);
        }
      } catch (err) {
        recordError('batch', err);
      }

      try {
        const summaryRes = await fetch(`${API_BASE}/batch/summary`, { signal: controller.signal });
        if (!summaryRes.ok) throw new Error(`Batch summary ${summaryRes.status}`);
        setBatchSummary(await summaryRes.json());
      } catch (err) {
        recordError('batchSummary', err);
      }

      try {
        const ollamaRes = await fetch('http://localhost:11434/api/tags', { signal: controller.signal });
        if (!ollamaRes.ok) throw new Error(`Ollama ${ollamaRes.status}`);
        const data = await ollamaRes.json();
        setOllamaModels(data.models || []);
        setOllamaStatus('online');
      } catch (err) {
        recordError('ollama', err);
        setOllamaStatus('offline');
      }
    } finally {
      clearTimeout(timeout);
      hasLoadedRef.current = true;
      setIsLoading(false);
      setIsRefreshing(false);
      setDataErrors(errors);

      if (!coreReachable) {
        const coreError = errors.health || errors.config || errors.tasks || errors.agents;
        setApiError(coreError ? `API unreachable: ${coreError}` : 'API unreachable');
      }
    }
  }, []);

  const runMerlinAction = async (action: 'start' | 'stop' | 'restart') => {
    try {
      const res = await fetch(`${API_BASE}/merlin/${action}`, { method: 'POST' });
      if (!res.ok) {
        throw new Error(`${action} failed`);
      }
      setToast({ message: `Merlin ${action} requested`, color: 'bg-emerald-600' });
      await fetchSystems();
    } catch (err) {
      setToast({ message: `Merlin ${action} failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
    }
  };

  const buildRemoteParams = () => {
    const params = new URLSearchParams();
    if (remoteDomain.trim()) params.set('domain', remoteDomain.trim());
    if (remoteIncludeGithub) params.set('include_github', 'true');
    if (remoteGithubQuery.trim()) params.set('github_query', remoteGithubQuery.trim());
    if (!remoteRunMimic) params.set('run_mimic', 'false');
    return params.toString();
  };

  const runRemoteAudit = async () => {
    setRemoteLoading(true);
    setRemoteError(null);
    setRemotePlan(null);
    try {
      const qs = buildRemoteParams();
      const url = qs ? `${API_BASE}/remote/access/audit?${qs}` : `${API_BASE}/remote/access/audit`;
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error('Remote access audit failed');
      }
      setRemoteAudit(await res.json());
    } catch (err) {
      setRemoteError(getErrorMessage(err));
    } finally {
      setRemoteLoading(false);
    }
  };

  const runRemotePlan = async () => {
    setRemoteLoading(true);
    setRemoteError(null);
    try {
      const qs = buildRemoteParams();
      const url = qs ? `${API_BASE}/remote/access/plan?${qs}` : `${API_BASE}/remote/access/plan`;
      const res = await fetch(url, { method: 'POST' });
      if (!res.ok) {
        throw new Error('Remote access plan failed');
      }
      setRemotePlan(await res.json());
    } catch (err) {
      setRemoteError(getErrorMessage(err));
    } finally {
      setRemoteLoading(false);
    }
  };

  const refreshPatchStatus = useCallback(async () => {
    setPatchError(null);
    try {
      const res = await fetch(`${API_BASE}/patch/status`);
      if (!res.ok) {
        throw new Error('Patch status unavailable');
      }
      setPatchStatus(await res.json());
    } catch (err) {
      setPatchError(getErrorMessage(err));
    }
  }, []);

  const applyLivePatch = async () => {
    setPatchError(null);
    let payload: Record<string, unknown>;
    try {
      payload = JSON.parse(patchPayload) as Record<string, unknown>;
    } catch {
      setPatchError('Invalid JSON payload');
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/patch/apply`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        throw new Error('Patch apply failed');
      }
      setPatchResult(await res.json());
      await refreshPatchStatus();
    } catch (err) {
      setPatchError(getErrorMessage(err));
    }
  };

  // Separate effect for LM Studio status to avoid dependency loops
  useEffect(() => {
    const checkLmStudio = async () => {
      try {
        const lmStudioRes = await fetch(`${lmStudioUrl}/v1/models`);
        if (lmStudioRes.ok) {
          setLmStudioStatus('online');
        } else {
          setLmStudioStatus('offline');
        }
      } catch {
        setLmStudioStatus('offline');
      }
    };
    checkLmStudio();
  }, [lmStudioUrl]);

  useEffect(() => {
    if (!isDesktop) return;
    loadDesktopConfig();
    refreshHubStatus();
    refreshTrayDnd();
  }, [isDesktop, loadDesktopConfig, refreshHubStatus, refreshTrayDnd]);

  useEffect(() => {
    let isMounted = true;

    const tick = () => {
      if (isMounted) fetchData();
    };

    tick();
    const interval = setInterval(tick, 60000); // lightweight fallback; primary updates via WebSocket

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [fetchData]);

  useEffect(() => {
    if (activeTab !== 'systems') return;
    fetchSystems();
    refreshHubStatus();
    refreshPatchStatus();
    fetchHomeGateway();
    refreshTrayDnd();
  }, [activeTab, fetchSystems, fetchHomeGateway, refreshHubStatus, refreshPatchStatus, refreshTrayDnd]);

  useEffect(() => {
    const socket = new WebSocket(`${WS_BASE}/ws/events`);

    socket.onopen = () => {
      console.log("Connected to AAS WebSocket");
      setWsConnected(true);
      setEvents(prev => [{
        timestamp: new Date().toLocaleTimeString(),
        type: 'SYSTEM',
        message: 'WebSocket connection established',
        color: 'text-emerald-400'
      }, ...prev]);
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        const traceId = data.trace_id ?? data.traceId;
        if (data.event_type === 'CONFIG_UPDATED') {
          if (data.key === 'lm_studio_url') setLmStudioUrl(data.value);
          if (data.key === 'batch_auto_monitor') setAutoMonitorEnabled(data.value);
          if (data.key === 'batch_monitor_enabled') setBatchMonitorEnabled(Boolean(data.value));
          if (data.key === 'batch_monitor_min_tasks') setBatchMinTasks(Number(data.value));
          if (data.key === 'batch_monitor_max_tasks') setBatchMaxTasks(Number(data.value));
          if (data.key === 'batch_monitor_max_concurrent') setBatchMaxConcurrent(Number(data.value));
          if (data.key === 'batch_monitor_max_tasks_per_batch') setBatchTasksPerBatch(Number(data.value));
          if (data.key === 'batch_monitor_dry_run') setBatchMonitorDryRun(Boolean(data.value));
          if (data.key === 'batch_monitor_scan_interval') setBatchScanInterval(Number(data.value));
          if (data.key === 'batch_monitor_check_interval') setBatchCheckInterval(Number(data.value));
          if (data.key === 'ngrok_region') setNgrokRegion(data.value);
          if (data.key === 'ngrok_port') setNgrokPort(Number(data.value));
          setConfig(prev => prev ? { ...prev, [data.key]: data.value } : null);
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: 'SYSTEM',
            message: `Config updated: ${data.key} = ${data.value}`,
            color: 'text-amber-400',
            traceId
          }, ...prev].slice(0, 50));
        } else if (data.event_type && data.event_type.startsWith('BATCH_')) {
          const status = data.status || (data.event_type === 'BATCH_COMPLETED' ? 'completed' :
                          data.event_type === 'BATCH_FAILED' ? 'failed' : 'submitted');
          if (data.batch_id) {
            upsertBatch({
              id: data.batch_id,
              status,
              metadata: data.metadata || {},
              request_counts: data.request_counts
            });
          }
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: data.message || `${data.batch_id || 'Batch'} ${status}`,
            color: status === 'failed' ? 'text-rose-400' : 'text-emerald-400',
            traceId
          }, ...prev].slice(0, 50));
          setToast({ message: data.message || `${data.batch_id || 'Batch'} ${status}`, color: status === 'failed' ? 'bg-rose-600' : 'bg-emerald-600' });
        } else if (data.event_type && (data.event_type === 'CREATED' || data.event_type === 'CLAIMED' || data.event_type === 'COMPLETED')) {
          // Task events pushed from TaskManager
          const statusMap: Record<string, string> = {
            CREATED: 'Queued',
            CLAIMED: 'In Progress',
            COMPLETED: 'Done'
          };
          const status = statusMap[data.event_type] || data.status || 'Queued';
          if (data.task_id) {
            upsertTask({
              id: data.task_id,
              title: data.title || data.task_id,
              status,
              assignee: data.assignee || '-'
            });
          }
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: `${data.task_id || 'Task'} ${status.toLowerCase()}`,
            color: status === 'Done' ? 'text-emerald-400' : 'text-indigo-400',
            traceId
          }, ...prev].slice(0, 50));
          setToast({ message: `${data.task_id || 'Task'} ${status.toLowerCase()}`, color: status === 'Done' ? 'bg-emerald-600' : 'bg-indigo-600' });
        } else if (data.event_type === 'HEALTH_UPDATE') {
          // Optional: server could push health; merge quickly
          if (data.payload) setHealth(data.payload as HealthSummary);
        } else if (data.event_type === 'AGENT_UPDATE') {
          if (data.payload && Array.isArray(data.payload)) setAgents(data.payload as Agent[]);
        } else if (data.event_type === 'GIT_SYNC') {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: `Git sync: ${data.stage} (${data.branch || ''})`,
            color: 'text-indigo-400',
            traceId
          }, ...prev].slice(0, 50));
        } else if (data.event_type === 'GIT_SYNC_DONE') {
          setToast({ message: `Git sync complete${data.push ? ' (push)' : ''}`, color: 'bg-emerald-600' });
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: `Git sync complete${data.push ? ' (push)' : ''}`,
            color: 'text-emerald-400',
            traceId
          }, ...prev].slice(0, 50));
          fetchData();
        } else if (data.event_type === 'GIT_SYNC_FAILED') {
          const msg = data.error || 'Git sync failed';
          setToast({ message: msg, color: 'bg-rose-600' });
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: msg,
            color: 'text-rose-400',
            traceId
          }, ...prev].slice(0, 50));
        } else if (data.event_type === 'GITHUB_EVENT' || data.event_type === 'GITHUB_OPENAI_SUBMITTED' || data.event_type === 'GITHUB_OPENAI_COMPLETED') {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: data.message || `${data.event_type} ${data.sha || data.job_id || ''}`,
            color: 'text-sky-400',
            traceId
          }, ...prev].slice(0, 50));
          // Refresh jobs list on GH events
          fetchData();
        } else if (data.event_type) {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: data.message || data.event_type,
            color: 'text-indigo-400',
            traceId
          }, ...prev].slice(0, 50));
        }
      } catch (err) {
        console.error("WS Message Error:", err);
      }
    };

    socket.onclose = () => {
      console.log("Disconnected from AAS WebSocket");
      setWsConnected(false);
    };

    return () => socket.close();
  }, [fetchData, upsertBatch, upsertTask]);

  const updateConfig = async (key: string, value: unknown) => {
    try {
      const res = await fetch(`${API_BASE}/config/update`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key, value })
      });
      if (!res.ok) alert(`❌ Failed to update ${key}`);
    } catch {
      alert(`❌ Failed to update ${key}`);
    }
  };

  const toggleAutoMonitor = () => {
    setAutoMonitorEnabled(!autoMonitorEnabled);
    updateConfig('batch_auto_monitor', !autoMonitorEnabled);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200 font-sans">
      {toast && (
        <div className="fixed top-4 right-4 z-50">
          <div className={`px-4 py-3 rounded-lg shadow-lg text-white ${toast.color}`}>
            <div className="flex items-center gap-2">
              <span className="font-semibold">Update</span>
              <button className="text-white/70 text-xs" onClick={() => setToast(null)}>Dismiss</button>
            </div>
            <p className="text-sm">{toast.message}</p>
          </div>
        </div>
      )}
      {/* Sidebar */}
      <aside className="fixed left-0 top-0 h-full w-64 bg-slate-900 border-r border-slate-800 p-4">
        <div className="flex items-center gap-3 mb-8 px-2">
          <div className="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <h1 className="text-xl font-bold tracking-tight text-white">AAS Hub</h1>
        </div>

        <nav className="space-y-1">
          <NavItem icon={<LayoutDashboard size={20} />} label="Overview" active={activeTab === 'overview'} onClick={() => setActiveTab('overview')} />
          <NavItem icon={<ListTodo size={20} />} label="Task Board" active={activeTab === 'tasks'} onClick={() => setActiveTab('tasks')} />
          <NavItem icon={<Activity size={20} />} label="Fleet Health" active={activeTab === 'health'} onClick={() => setActiveTab('health')} />
          <NavItem icon={<Terminal size={20} />} label="Live Console" active={activeTab === 'console'} onClick={() => setActiveTab('console')} />
          <NavItem icon={<Zap size={20} />} label="Batch Operations" active={activeTab === 'batch'} onClick={() => setActiveTab('batch')} />
          <NavItem icon={<Server size={20} />} label="Systems" active={activeTab === 'systems'} onClick={() => setActiveTab('systems')} />
          <NavItem icon={<Github size={20} />} label="GitHub Jobs" active={activeTab === 'github'} onClick={() => setActiveTab('github')} />
          <div className="pt-4 mt-4 border-t border-slate-800">
            <NavItem icon={<Shield size={20} />} label="Security" active={activeTab === 'security'} onClick={() => setActiveTab('security')} />
            <NavItem icon={<Settings size={20} />} label="Settings" active={activeTab === 'settings'} onClick={() => setActiveTab('settings')} />
          </div>
        </nav>

        <div className="absolute bottom-4 left-4 right-4 p-3 bg-slate-800/50 rounded-xl border border-slate-700/50">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-indigo-500/20 flex items-center justify-center border border-indigo-500/30">
              <User className="w-6 h-6 text-indigo-400" />
            </div>
            <div>
              <p className="text-sm font-medium text-white">Sixth</p>
              <p className="text-xs text-slate-400">Lead Engineer</p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="ml-64 p-8">
        <header className="flex justify-between items-center mb-8">
          <div>
            <h2 className="text-3xl font-bold text-white">Mission Control</h2>
            <p className="text-slate-400">Real-time fleet orchestration and monitoring</p>
          </div>
          <div className="flex gap-3">
            <div className={`px-4 py-2 border rounded-lg flex items-center gap-2 ${wsConnected ? 'bg-emerald-500/10 border-emerald-500/20' : 'bg-rose-500/10 border-rose-500/20'}`}>
              <div className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`} />
              <span className={`text-sm font-medium ${wsConnected ? 'text-emerald-400' : 'text-rose-400'}`}>{wsConnected ? 'Live Updates' : 'Reconnecting...'}</span>
            </div>
            {(isLoading || isRefreshing) && (
              <div className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg animate-pulse">
                <p className="text-xs text-slate-400">{isRefreshing ? 'Refreshing' : 'Loading'}</p>
                <p className="text-sm text-white font-mono">{isRefreshing ? 'Updating...' : 'Fetching...'}</p>
              </div>
            )}
            <div className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg">
              <p className="text-xs text-slate-400">Git Branch</p>
              <p className="text-sm text-white font-mono">
                {isLoading ? '...' : dataErrors.git ? '---' : gitStatus.branch || '---'}
              </p>
            </div>
            <div className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg">
              <p className="text-xs text-slate-400">Batches</p>
              <p className="text-sm text-white font-mono">
                {isLoading
                  ? '...'
                  : dataErrors.batchSummary
                    ? '--/--'
                    : `${batchSummary.batches_completed ?? 0}/${batchSummary.batches_submitted ?? 0}`}
              </p>
            </div>
          </div>
        </header>

        {apiError && (
          <div className="mb-6 p-3 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-100 flex items-center justify-between">
            <span className="text-sm font-medium">{apiError} (Base URL: {API_BASE})</span>
            <button
              onClick={() => fetchData()}
              className="px-3 py-1 text-xs font-semibold bg-amber-500/20 border border-amber-500/50 rounded hover:bg-amber-500/30 transition"
            >
              Retry
            </button>
          </div>
        )}

        {activeTab === 'overview' && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
              <StatCard
                label="Active Tasks"
                value={dataErrors.tasks ? '---' : activeTasks.length.toString()}
                icon={<ListTodo className="text-indigo-400" />}
                trend={dataErrors.tasks ? 'Error' : 'Live'}
                loading={isLoading}
                error={Boolean(dataErrors.tasks)}
              />
              <StatCard
                label="Fleet Health"
                value={dataErrors.health ? '---' : health?.health_score || '---'}
                icon={<Activity className="text-emerald-400" />}
                trend={dataErrors.health ? 'Error' : healthTrend}
                loading={isLoading}
                error={Boolean(dataErrors.health)}
              />
              <StatCard
                label="Agents Online"
                value={dataErrors.agents ? '---' : agents.length.toString()}
                icon={<User className="text-amber-400" />}
                trend={dataErrors.agents ? 'Error' : 'Active'}
                loading={isLoading}
                error={Boolean(dataErrors.agents)}
              />
              <StatCard
                label="Uptime"
                value={dataErrors.health ? '---' : health?.uptime || '---'}
                icon={<Clock className="text-sky-400" />}
                trend={dataErrors.health ? 'Error' : 'Stable'}
                loading={isLoading}
                error={Boolean(dataErrors.health)}
              />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              <section className="lg:col-span-2 bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
                <div className="p-6 border-b border-slate-800 flex justify-between items-center">
                  <h3 className="text-lg font-semibold text-white">Active Task Board</h3>
                  <button onClick={() => setActiveTab('tasks')} className="text-sm text-indigo-400 hover:text-indigo-300 font-medium">View All</button>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="bg-slate-800/30">
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">ID</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Task</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Status</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Assignee</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {isLoading && normalizedTasks.length === 0 && (
                        <tr>
                          <td colSpan={4} className="px-6 py-6 text-sm text-slate-500 italic">
                            Loading tasks...
                          </td>
                        </tr>
                      )}
                      {!isLoading && dataErrors.tasks && normalizedTasks.length === 0 && (
                        <tr>
                          <td colSpan={4} className="px-6 py-6 text-sm text-rose-400">
                            Unable to load tasks: {dataErrors.tasks}
                          </td>
                        </tr>
                      )}
                      {!isLoading && !dataErrors.tasks && normalizedTasks.length === 0 && (
                        <tr>
                          <td colSpan={4} className="px-6 py-6 text-sm text-slate-500 italic">
                            No tasks available.
                          </td>
                        </tr>
                      )}
                      {normalizedTasks.slice(0, 5).map(task => (
                        <tr key={task.id} className="hover:bg-slate-800/20 transition-colors">
                          <td className="px-6 py-4 text-sm font-mono text-slate-400">{task.id}</td>
                          <td className="px-6 py-4">
                            <p className="text-sm font-medium text-white">{task.title}</p>
                            <p className="text-xs text-slate-500">{task.priority} Priority</p>
                          </td>
                          <td className="px-6 py-4">
                            <StatusBadge status={task.status} />
                          </td>
                          <td className="px-6 py-4 text-sm text-slate-400">{task.assignee}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="bg-slate-900 rounded-2xl border border-slate-800 flex flex-col">
                <div className="p-6 border-b border-slate-800">
                  <h3 className="text-lg font-semibold text-white">Live Event Stream</h3>
                </div>
                <div className="flex-1 p-4 space-y-4 overflow-y-auto max-h-[500px] font-mono text-xs">
                  {events.length === 0 && (
                    <div className="p-3 bg-slate-950 rounded border border-slate-800 text-slate-400 italic">
                      Waiting for live events...
                    </div>
                  )}
                  {events.map((event, i) => (
                    <div key={i} className={`p-3 bg-slate-950 rounded border border-slate-800 ${event.color}`}>
                      <span className="text-slate-600">[{event.timestamp}]</span> {event.type}: {event.message}
                      {event.traceId && (
                        <span className="text-slate-500 text-xs ml-2">#{event.traceId.slice(0, 8)}</span>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            </div>
          </>
        )}

        {activeTab === 'github' && (
          <div className="space-y-6">
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Recent GitHub Jobs ({githubJobs.length})</h3>
                  <p className="text-sm text-slate-400">Webhook/poller events processed through GitHub App pipeline</p>
                </div>
              </div>
              {dataErrors.github && (
                <div className="mb-4 p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                  GitHub jobs unavailable: {dataErrors.github}
                </div>
              )}
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-800/30">
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">ID</th>
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">SHA</th>
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">Delivery</th>
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">Status</th>
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">OpenAI</th>
                      <th className="px-3 py-2 text-xs font-bold uppercase tracking-wider text-slate-500">Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {isLoading && githubJobs.length === 0 && (
                      <tr>
                        <td colSpan={6} className="px-3 py-4 text-center text-slate-500">Loading jobs...</td>
                      </tr>
                    )}
                    {!isLoading && dataErrors.github && githubJobs.length === 0 && (
                      <tr>
                        <td colSpan={6} className="px-3 py-4 text-center text-rose-400">
                          Unable to load jobs: {dataErrors.github}
                        </td>
                      </tr>
                    )}
                    {!isLoading && !dataErrors.github && githubJobs.length === 0 && (
                      <tr>
                        <td colSpan={6} className="px-3 py-4 text-center text-slate-500">No jobs yet</td>
                      </tr>
                    )}
                    {githubJobs.map(job => (
                      <tr key={job.id} className="border-b border-slate-800/60">
                        <td className="px-3 py-2 font-mono text-sm text-indigo-300">{job.id}</td>
                        <td className="px-3 py-2 font-mono text-xs text-slate-300">{job.sha || '—'}</td>
                        <td className="px-3 py-2 text-slate-300">{job.delivery}</td>
                        <td className="px-3 py-2">
                          <span className={`px-2 py-1 rounded text-xs font-bold ${
                            job.status === 'completed' ? 'bg-emerald-500/10 text-emerald-400' :
                            job.status === 'failed' ? 'bg-rose-500/10 text-rose-400' :
                            'bg-slate-500/10 text-slate-300'
                          }`}>
                            {job.status || 'queued'}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-slate-300">{job.openai_status || '—'}</td>
                        <td className="px-3 py-2 text-slate-400 text-xs">{job.updated || job.created}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        )}

        {activeTab === 'tasks' && (
          <div className="space-y-6">
            {dataErrors.tasks && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Task feed unavailable: {dataErrors.tasks}
              </div>
            )}
            <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
              <div className="p-6 border-b border-slate-800">
                <h3 className="text-lg font-semibold text-white">Active Tasks ({activeTasks.length})</h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-800/30">
                      <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">ID</th>
                      <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Task</th>
                      <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Status</th>
                      <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Assignee</th>
                      <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Updated</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {isLoading && activeTasks.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-6 py-6 text-sm text-slate-500 italic">
                          Loading tasks...
                        </td>
                      </tr>
                    )}
                    {!isLoading && dataErrors.tasks && activeTasks.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-6 py-6 text-sm text-rose-400">
                          Unable to load tasks: {dataErrors.tasks}
                        </td>
                      </tr>
                    )}
                    {!isLoading && !dataErrors.tasks && activeTasks.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-6 py-6 text-sm text-slate-500 italic">
                          No active tasks.
                        </td>
                      </tr>
                    )}
                    {activeTasks.map(task => (
                      <tr key={task.id} className="hover:bg-slate-800/20 transition-colors">
                        <td className="px-6 py-4 text-sm font-mono text-slate-400">{task.id}</td>
                        <td className="px-6 py-4">
                          <p className="text-sm font-medium text-white">{task.title}</p>
                          <p className="text-xs text-slate-500">{task.priority} Priority</p>
                        </td>
                        <td className="px-6 py-4">
                          <StatusBadge status={task.status} />
                        </td>
                        <td className="px-6 py-4 text-sm text-slate-400">{task.assignee}</td>
                        <td className="px-6 py-4 text-sm text-slate-500">{task.updated}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
              <button
                onClick={() => setShowCompletedTasks(!showCompletedTasks)}
                className="w-full p-6 flex items-center justify-between hover:bg-slate-800/30 transition-colors"
              >
                <div className="flex items-center gap-3">
                  {showCompletedTasks ? <ChevronDown size={20} className="text-slate-400" /> : <ChevronRight size={20} className="text-slate-400" />}
                  <h3 className="text-lg font-semibold text-white">Completed Tasks ({completedTasks.length})</h3>
                </div>
                <div className="flex items-center gap-2 text-sm text-emerald-400">
                  <CheckCircle2 size={16} />
                  <span>{completedTasks.length} Done</span>
                </div>
              </button>

              {showCompletedTasks && (
                <div className="border-t border-slate-800 overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="bg-slate-800/30">
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">ID</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Task</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Status</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Assignee</th>
                        <th className="px-6 py-4 text-xs font-bold uppercase tracking-wider text-slate-500">Updated</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {isLoading && completedTasks.length === 0 && (
                        <tr>
                          <td colSpan={5} className="px-6 py-6 text-sm text-slate-500 italic">
                            Loading completed tasks...
                          </td>
                        </tr>
                      )}
                      {!isLoading && dataErrors.tasks && completedTasks.length === 0 && (
                        <tr>
                          <td colSpan={5} className="px-6 py-6 text-sm text-rose-400">
                            Unable to load completed tasks: {dataErrors.tasks}
                          </td>
                        </tr>
                      )}
                      {!isLoading && !dataErrors.tasks && completedTasks.length === 0 && (
                        <tr>
                          <td colSpan={5} className="px-6 py-6 text-sm text-slate-500 italic">
                            No completed tasks yet.
                          </td>
                        </tr>
                      )}
                      {completedTasks.map(task => (
                        <tr key={task.id} className="hover:bg-slate-800/20 transition-colors opacity-60">
                          <td className="px-6 py-4 text-sm font-mono text-slate-400">{task.id}</td>
                          <td className="px-6 py-4">
                            <p className="text-sm font-medium text-white">{task.title}</p>
                            <p className="text-xs text-slate-500">{task.priority} Priority</p>
                          </td>
                          <td className="px-6 py-4">
                            <StatusBadge status={task.status} />
                          </td>
                          <td className="px-6 py-4 text-sm text-slate-400">{task.assignee}</td>
                          <td className="px-6 py-4 text-sm text-slate-500">{task.updated}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}

        {activeTab === 'console' && (
          <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
            <div className="p-6 border-b border-slate-800">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <Terminal className="text-sky-400" size={24} />
                  <h3 className="text-lg font-semibold text-white">Live Console Stream</h3>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse"></div>
                  <span className="text-xs text-emerald-400 font-bold">LIVE</span>
                </div>
              </div>
            </div>
            <div className="p-6 bg-slate-950 overflow-auto" style={{ maxHeight: '70vh' }}>
              {events.length === 0 ? (
                <div className="text-center py-12">
                  <Terminal className="mx-auto text-slate-600 mb-4" size={48} />
                  <p className="text-slate-500 italic">Waiting for events...</p>
                  <p className="text-xs text-slate-600 mt-2">WebSocket connected to {`${WS_BASE}/ws/events`}</p>
                </div>
              ) : (
                <div className="space-y-2 font-mono text-sm">
                  {events.map((event, idx) => (
                    <div key={idx} className="flex items-start gap-3 p-2 hover:bg-slate-900/50 rounded transition-colors">
                      <span className="text-slate-600 text-xs shrink-0">{event.timestamp}</span>
                      <span className={`text-xs font-bold shrink-0 ${
                        event.type === 'SYSTEM' ? 'text-cyan-400' :
                        event.type === 'TASK' ? 'text-indigo-400' :
                        event.type === 'AGENT' ? 'text-purple-400' :
                        'text-slate-400'
                      }`}>[{event.type}]</span>
                      <span className={`${event.color} flex-1`}>{event.message}</span>
                      {event.traceId && (
                        <span className="text-slate-500 text-xs">#{event.traceId.slice(0, 8)}</span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        )}

        {activeTab === 'batch' && (
          <div className="space-y-6">
            {dataErrors.batch && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Batch status unavailable: {dataErrors.batch}
              </div>
            )}
            {dataErrors.batchSummary && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Batch summary unavailable: {dataErrors.batchSummary}
              </div>
            )}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800">
                <div className="flex items-center gap-3 mb-2">
                  <Zap className="text-amber-400" size={24} />
                  <h3 className="text-sm font-medium text-slate-400">Active Batches</h3>
                </div>
                <p className="text-3xl font-bold text-white">
                  {isLoading ? '...' : dataErrors.batch ? '---' : batchStats.total}
                </p>
              </div>

              <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800">
                <div className="flex items-center gap-3 mb-2">
                  {batchStats.configured ? (
                    <CheckCircle2 className="text-emerald-400" size={24} />
                  ) : (
                    <AlertCircle className="text-amber-400" size={24} />
                  )}
                  <h3 className="text-sm font-medium text-slate-400">API Status</h3>
                </div>
                <p className={`text-2xl font-bold ${
                  isLoading
                    ? 'text-slate-400'
                    : dataErrors.batch
                      ? 'text-rose-400'
                      : batchStats.configured
                        ? 'text-emerald-400'
                        : 'text-amber-400'
                }`}>
                  {isLoading ? 'Loading...' : dataErrors.batch ? 'Unavailable' : batchStats.configured ? 'Configured' : 'Not Configured'}
                </p>
              </div>

              <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800">
                <div className="flex items-center gap-3 mb-2">
                  <Activity className="text-indigo-400" size={24} />
                  <h3 className="text-sm font-medium text-slate-400">Cost Savings</h3>
                </div>
                <p className={`text-3xl font-bold ${
                  isLoading ? 'text-slate-400' : dataErrors.batch ? 'text-rose-400' : 'text-emerald-400'
                }`}>
                  {isLoading ? '...' : dataErrors.batch ? '---' : batchStats.cost_savings}
                </p>
                <p className="text-xs text-slate-500 mt-1">≤24h completion</p>
              </div>
            </div>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h3 className="text-lg font-semibold text-white">Submit New Batch</h3>
                  <p className="text-sm text-slate-400 mt-1">✨ Completes within 24 hours • 50% cost savings</p>
                </div>
                <button
                  onClick={async () => {
                    try {
                    const res = await fetch(`${API_BASE}/batch/submit`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ max_tasks: 50 })
                      });
                      const data = await res.json();
                      alert(data.batch_id ? `✅ Batch submitted: ${data.batch_id}` : data.message || 'No tasks eligible');
                    } catch {
                      alert('❌ Failed to submit batch');
                    }
                  }}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors flex items-center gap-2"
                >
                  <Zap size={18} />
                  Submit Batch
                </button>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-white">Hub Auto-Batch (lightweight)</h3>
                  <p className="text-sm text-slate-400 mt-1">Hub-driven batching when enough eligible tasks are present</p>
                </div>
                <button
                  onClick={toggleAutoMonitor}
                  title={autoMonitorEnabled ? "Disable auto-batch" : "Enable auto-batch"}
                  aria-label={autoMonitorEnabled ? "Disable auto-batch" : "Enable auto-batch"}
                  className={`relative w-14 h-7 rounded-full transition-colors ${
                    autoMonitorEnabled ? 'bg-indigo-600' : 'bg-slate-700'
                  }`}
                >
                  <div className={`absolute top-1 w-5 h-5 bg-white rounded-full transition-transform ${
                    autoMonitorEnabled ? 'right-1' : 'left-1'
                  }`} />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mt-6">
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Min Tasks to Trigger</p>
                  <input
                    type="number"
                    min={1}
                    value={batchMinTasks}
                    onChange={(e) => setBatchMinTasks(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_min_tasks', Math.max(1, Number(e.target.value) || 1))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Max Tasks per Batch</p>
                  <input
                    type="number"
                    min={1}
                    value={batchMaxTasks}
                    onChange={(e) => setBatchMaxTasks(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_max_tasks', Math.max(1, Number(e.target.value) || 1))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-white">Batch Monitor Daemon</h3>
                  <p className="text-sm text-slate-400 mt-1">Settings for scripts/batch_monitor.py (event-driven watcher)</p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-sm text-slate-400">Dry Run</div>
                  <button
                    onClick={() => {
                      setBatchMonitorDryRun(!batchMonitorDryRun);
                      updateConfig('batch_monitor_dry_run', !batchMonitorDryRun);
                    }}
                    title={batchMonitorDryRun ? "Disable dry run" : "Enable dry run"}
                    aria-label={batchMonitorDryRun ? "Disable dry run" : "Enable dry run"}
                    className={`relative w-12 h-6 rounded-full transition-colors ${batchMonitorDryRun ? 'bg-amber-500' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${batchMonitorDryRun ? 'right-1' : 'left-1'}`} />
                  </button>
                  <div className="text-sm text-slate-400 ml-4">Enable</div>
                  <button
                    onClick={() => {
                      setBatchMonitorEnabled(!batchMonitorEnabled);
                      updateConfig('batch_monitor_enabled', !batchMonitorEnabled);
                    }}
                    title={batchMonitorEnabled ? "Disable batch monitor" : "Enable batch monitor"}
                    aria-label={batchMonitorEnabled ? "Disable batch monitor" : "Enable batch monitor"}
                    className={`relative w-14 h-7 rounded-full transition-colors ${batchMonitorEnabled ? 'bg-indigo-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-5 h-5 bg-white rounded-full transition-transform ${batchMonitorEnabled ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-5 gap-4 mt-6">
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Max Tasks per Batch</p>
                  <input
                    type="number"
                    min={1}
                    value={batchTasksPerBatch}
                    onChange={(e) => setBatchTasksPerBatch(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_max_tasks_per_batch', Math.max(1, Number(e.target.value) || 1))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Max Concurrent Batches</p>
                  <input
                    type="number"
                    min={1}
                    value={batchMaxConcurrent}
                    onChange={(e) => setBatchMaxConcurrent(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_max_concurrent', Math.max(1, Number(e.target.value) || 1))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Idle Scan Interval (s)</p>
                  <input
                    type="number"
                    min={5}
                    value={batchScanInterval}
                    onChange={(e) => setBatchScanInterval(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_scan_interval', Math.max(5, Number(e.target.value) || 5))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Batch Check Interval (s)</p>
                  <input
                    type="number"
                    min={10}
                    value={batchCheckInterval}
                    onChange={(e) => setBatchCheckInterval(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_check_interval', Math.max(10, Number(e.target.value) || 10))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Min Tasks to Trigger</p>
                  <input
                    type="number"
                    min={1}
                    value={batchMinTasks}
                    onChange={(e) => setBatchMinTasks(Number(e.target.value))}
                    onBlur={(e) => updateConfig('batch_monitor_min_tasks', Math.max(1, Number(e.target.value) || 1))}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-emerald-400 font-mono"
                  />
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
              <div className="p-6 border-b border-slate-800">
                <h3 className="text-lg font-semibold text-white">Active Batches ({batches.length})</h3>
              </div>
              <div className="p-6">
                {isLoading && batches.length === 0 ? (
                  <div className="text-center py-12">
                    <Zap className="mx-auto text-slate-600 mb-4" size={48} />
                    <p className="text-slate-500 italic">Loading batches...</p>
                  </div>
                ) : dataErrors.batch && batches.length === 0 ? (
                  <div className="text-center py-12">
                    <Zap className="mx-auto text-rose-500 mb-4" size={48} />
                    <p className="text-rose-400">Unable to load batches: {dataErrors.batch}</p>
                  </div>
                ) : batches.length === 0 ? (
                  <div className="text-center py-12">
                    <Zap className="mx-auto text-slate-600 mb-4" size={48} />
                    <p className="text-slate-500 italic">No active batches</p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {batches.map(batch => (
                      <div key={batch.id} className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                        <div className="flex items-center justify-between mb-3">
                          <div className="flex items-center gap-3">
                            <Activity className="text-indigo-400" size={20} />
                            <div>
                              <h4 className="font-bold text-white font-mono text-sm">{batch.id}</h4>
                              <p className="text-xs text-slate-400">Status: {batch.status}</p>
                            </div>
                          </div>
                          <span className={`px-3 py-1 rounded-full text-xs font-bold border ${
                            batch.status === 'completed' ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' :
                            batch.status === 'in_progress' ? 'bg-indigo-500/10 text-indigo-500 border-indigo-500/20' :
                            'bg-amber-500/10 text-amber-500 border-amber-500/20'
                          }`}>
                            {batch.status.toUpperCase()}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Git Sync</h3>
                  <p className="text-sm text-slate-400">Manual sync via GitHub App</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={async () => {
                      try {
                        const res = await fetch(`${API_BASE}/git/sync`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ push: false })});
                        const data = await res.json();
                        if (!data.ok) throw new Error(data.error || 'Sync failed');
                        setToast({ message: 'Git pull complete', color: 'bg-emerald-600' });
                        fetchData();
                      } catch (err: unknown) {
                        setToast({ message: getErrorMessage(err) || 'Git sync failed', color: 'bg-rose-600' });
                      }
                    }}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors"
                  >Pull</button>
                  <button
                    onClick={async () => {
                      try {
                        const res = await fetch(`${API_BASE}/git/sync`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ push: true })});
                        const data = await res.json();
                        if (!data.ok) throw new Error(data.error || 'Sync failed');
                        setToast({ message: 'Git pull+push complete', color: 'bg-emerald-600' });
                        fetchData();
                      } catch (err: unknown) {
                        setToast({ message: getErrorMessage(err) || 'Git sync failed', color: 'bg-rose-600' });
                      }
                    }}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg font-medium transition-colors"
                  >Pull & Push</button>
                </div>
              </div>
              <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4">
                {dataErrors.git && (
                  <p className="text-rose-400 text-sm mb-2">Git status unavailable: {dataErrors.git}</p>
                )}
                <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Branch</p>
                <p className="font-mono text-white text-sm mb-4">{gitStatus.branch || '---'}</p>
                <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Working Tree</p>
                <pre className="bg-slate-900 border border-slate-800 rounded p-3 text-xs text-emerald-300 max-h-32 overflow-auto">
                  {(gitStatus.status || []).join('\n') || 'Clean'}
                </pre>
                {gitStatus.error && <p className="text-rose-400 text-sm mt-2">{gitStatus.error}</p>}
              </div>
            </section>
          </div>
        )}

        {activeTab === 'systems' && (
          <div className="space-y-8">
            {systemsLoading && (
              <div className="p-3 rounded-lg border border-slate-800 bg-slate-900/60 text-slate-400 text-sm animate-pulse">
                Loading system telemetry...
              </div>
            )}
            {systemsError && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Systems data unavailable: {systemsError}
              </div>
            )}
            {isDesktop && (
              <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h3 className="text-lg font-semibold text-white">Desktop Shell</h3>
                    <p className="text-sm text-slate-400">Local hub control + desktop configuration</p>
                  </div>
                  <button
                    onClick={() => {
                      refreshHubStatus();
                      refreshTrayDnd();
                    }}
                    className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg text-sm text-slate-200 hover:bg-slate-700 transition-colors"
                  >
                    Refresh Hub
                  </button>
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="space-y-4">
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">API Base URL</label>
                      <input
                        type="text"
                        value={desktopApiBase}
                        onChange={(e) => setDesktopApiBase(e.target.value)}
                        placeholder={API_BASE}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Workspace Root</label>
                      <input
                        type="text"
                        value={desktopWorkspaceRoot}
                        onChange={(e) => setDesktopWorkspaceRoot(e.target.value)}
                        placeholder={desktopConfig?.workspace_root || 'D:\\Dev library\\AaroneousAutomationSuite'}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={saveDesktopConfig}
                        disabled={desktopSaving}
                        className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                      >
                        Save Settings
                      </button>
                      <button
                        onClick={openWorkspaceDir}
                        className="px-4 py-2 bg-slate-800 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                      >
                        Open Workspace
                      </button>
                      <button
                        onClick={openLogsDir}
                        className="px-4 py-2 bg-slate-800 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                      >
                        Open Logs
                      </button>
                    </div>
                    {desktopConfigError && (
                      <p className="text-sm text-rose-400">Desktop config error: {desktopConfigError}</p>
                    )}
                  </div>

                  <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                    <div className="flex items-center justify-between mb-4">
                      <h4 className="font-bold text-white">Hub Status</h4>
                      <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                        hubStatus?.running ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                      }`}>
                        {hubStatus?.running ? 'RUNNING' : 'STOPPED'}
                      </span>
                    </div>
                    <div className="space-y-2 text-sm text-slate-300">
                      <p>PID: <span className="text-white">{formatMaybe(hubStatus?.pid)}</span></p>
                      <p>PID File: <span className="text-white break-all">{formatMaybe(hubStatus?.pid_file)}</span></p>
                      <p>Workspace: <span className="text-white break-all">{formatMaybe(hubStatus?.workspace_root)}</span></p>
                    </div>
                    <div className="flex flex-wrap gap-2 mt-4">
                      <button
                        onClick={() => runHubAction('hub_start')}
                        className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold"
                      >
                        Start Hub
                      </button>
                      <button
                        onClick={() => runHubAction('hub_stop')}
                        className="px-3 py-1 bg-amber-500 hover:bg-amber-600 text-white rounded text-xs font-semibold"
                      >
                        Stop Hub
                      </button>
                      <button
                        onClick={() => runHubAction('hub_restart')}
                        className="px-3 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold"
                      >
                        Restart Hub
                      </button>
                    </div>
                    <div className="flex items-center justify-between bg-slate-900/60 border border-slate-700 rounded-lg px-3 py-2 mt-4">
                      <span className="text-sm text-slate-300">Tray DND</span>
                      <button
                        onClick={toggleTrayDnd}
                        disabled={trayDndSaving || trayDndEnabled === null}
                        className={`relative w-12 h-6 rounded-full transition-colors ${trayDndEnabled ? 'bg-rose-500' : 'bg-slate-700'} disabled:opacity-60`}
                      >
                        <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${trayDndEnabled ? 'right-1' : 'left-1'}`} />
                      </button>
                    </div>
                    {hubError && (
                      <p className="text-sm text-rose-400 mt-3">Hub action error: {hubError}</p>
                    )}
                    {hubStatus?.error && (
                      <p className="text-sm text-rose-400 mt-3">Hub status error: {hubStatus.error}</p>
                    )}
                    {trayError && (
                      <p className="text-sm text-rose-400 mt-3">Tray error: {trayError}</p>
                    )}
                  </div>
                </div>
              </section>
            )}
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h3 className="text-lg font-semibold text-white">Runtime Systems</h3>
                  <p className="text-sm text-slate-400">Merlin, Maelstrom, and orchestration controls</p>
                </div>
                <button
                  onClick={() => {
                    fetchSystems();
                    fetchHomeGateway();
                  }}
                  className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg text-sm text-slate-200 hover:bg-slate-700 transition-colors"
                >
                  Refresh
                </button>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">Merlin Runtime</h4>
                    <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                      merlinStatus ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-slate-700 text-slate-400 border-slate-600'
                    }`}>
                      {merlinStatus ? 'ONLINE' : 'UNKNOWN'}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400 mb-4">Status: {formatMaybe(merlinStatus?.status ?? merlinStatus?.state)}</p>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => runMerlinAction('start')}
                      className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold"
                    >
                      Start
                    </button>
                    <button
                      onClick={() => runMerlinAction('stop')}
                      className="px-3 py-1 bg-amber-500 hover:bg-amber-600 text-white rounded text-xs font-semibold"
                    >
                      Stop
                    </button>
                    <button
                      onClick={() => runMerlinAction('restart')}
                      className="px-3 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold"
                    >
                      Restart
                    </button>
                  </div>
                </div>

                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">Merlin Seed</h4>
                    <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                      merlinSeedStatus?.status === 'complete'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : merlinSeedStatus?.status === 'running'
                          ? 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                          : 'bg-slate-700 text-slate-400 border-slate-600'
                    }`}>
                      {formatMaybe(merlinSeedStatus?.status)}
                    </span>
                  </div>
                  <div className="space-y-2 text-sm text-slate-300">
                    <p>Progress: <span className="text-white">{formatMaybe(merlinSeedStatus?.current_total)}</span> / <span className="text-white">{formatMaybe(merlinSeedStatus?.target)}</span></p>
                    <p>Batch: <span className="text-white">{formatMaybe(merlinSeedStatus?.batch_index)}</span></p>
                    <p>Increment: <span className="text-white">{formatMaybe(merlinSeedStatus?.increment)}</span></p>
                    <p>Elapsed: <span className="text-white">{formatDuration(merlinSeedStatus?.elapsed_seconds)}</span></p>
                    <p>ETA: <span className="text-white">{formatDuration(merlinSeedStatus?.eta_seconds_rolling ?? merlinSeedStatus?.eta_seconds)}</span></p>
                    <p>Throughput: <span className="text-white">{formatRate(merlinSeedStatus?.throughput_per_min_rolling ?? merlinSeedStatus?.throughput_per_min)}</span></p>
                    <p className="text-xs text-slate-500 break-all">{formatMaybe(merlinSeedStatus?.prompt_set)}</p>
                  </div>
                </div>

                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">Maelstrom Sync</h4>
                    <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                      maelstromStatus?.sync_state === 'in_sync'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                    }`}>
                      {formatMaybe(maelstromStatus?.sync)}
                    </span>
                  </div>
                  <div className="space-y-2 text-sm text-slate-300">
                    <p>Zone: <span className="text-white">{formatMaybe(maelstromStatus?.zone)}</span></p>
                    <p>World: <span className="text-white">{formatMaybe(maelstromStatus?.zone_world)}</span></p>
                    <p>Guards: <span className="text-white">{formatMaybe(maelstromStatus?.guards)}</span></p>
                    <p>Warnings: <span className="text-white">{formatMaybe(maelstromStatus?.warning_count)}</span></p>
                    <p>Stale: <span className="text-white">{formatBool(maelstromStatus?.stale)}</span></p>
                  </div>
                </div>

                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">Maelstrom Telemetry</h4>
                    <span className="text-xs text-slate-500">{formatMaybe(maelstromTelemetry?.success)}</span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-sm text-slate-300">
                    <div>
                      <p className="text-xs text-slate-500">Health</p>
                      <p className="text-white font-mono">{formatMaybe(maelstromTelemetry?.metrics?.health)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Mana</p>
                      <p className="text-white font-mono">{formatMaybe(maelstromTelemetry?.metrics?.mana)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Energy</p>
                      <p className="text-white font-mono">{formatMaybe(maelstromTelemetry?.metrics?.energy)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Gold</p>
                      <p className="text-white font-mono">{formatMaybe(maelstromTelemetry?.metrics?.gold)}</p>
                    </div>
                  </div>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">MyFortress Gateway</h4>
                    <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                      homeGatewayHealth?.status === 'ok'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : homeGatewayHealth?.status
                          ? 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                          : 'bg-slate-700 text-slate-400 border-slate-600'
                    }`}>
                      {homeGatewayHealth?.status === 'ok' ? 'ONLINE' : homeGatewayHealth?.status ? 'DEGRADED' : 'UNKNOWN'}
                    </span>
                  </div>
                  <div className="space-y-2 text-sm text-slate-300">
                    <p>Base: <span className="text-white break-all">{HOMEGATEWAY_BASE}</span></p>
                    <p>Latency: <span className="text-white">{homeGatewayLatency !== null ? `${homeGatewayLatency} ms` : '—'}</span></p>
                    <p>Home Assistant: <span className="text-white">{formatMaybe(homeGatewayHealth?.home_assistant)}</span></p>
                    <p>Frigate: <span className="text-white">{formatMaybe(homeGatewayHealth?.frigate)}</span></p>
                    <p>Platform: <span className="text-white">{formatMaybe(homeGatewayInfo?.platform)}</span></p>
                    <p>Version: <span className="text-white">{formatMaybe(homeGatewayInfo?.app_version)}</span></p>
                  </div>
                  {homeGatewayError && (
                    <p className="text-sm text-rose-400 mt-2">MyFortress error: {homeGatewayError}</p>
                  )}
                </div>
              </div>
            </section>

            <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-white">Maelstrom Scripts</h3>
                  <span className="text-xs text-slate-500">{formatMaybe(maelstromScripts?.scripts?.length)} total</span>
                </div>
                <div className="space-y-3">
                  {(maelstromScripts?.scripts || []).length === 0 && (
                    <p className="text-sm text-slate-500 italic">No scripts detected.</p>
                  )}
                  {(maelstromScripts?.scripts || []).slice(0, 8).map((script, idx) => (
                    <div key={`${script.name ?? 'script'}-${idx}`} className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-sm font-semibold text-white">{formatMaybe(script.name)}</p>
                          <p className="text-xs text-slate-400">{formatMaybe(script.description)}</p>
                        </div>
                        <span className="text-xs font-semibold text-indigo-300">{formatMaybe(script.run_state)}</span>
                      </div>
                      {(script.validation_errors || []).length > 0 && (
                        <p className="text-xs text-rose-400 mt-2">Needs setup: {(script.validation_errors || []).join('; ')}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-white">Macros + Bots</h3>
                  <span className="text-xs text-slate-500">{formatMaybe(maelstromMacros?.macros?.length)} macros</span>
                </div>
                <div className="space-y-4">
                  <div>
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Macros</p>
                    {(maelstromMacros?.macros || []).length === 0 && (
                      <p className="text-sm text-slate-500 italic">No macros found.</p>
                    )}
                    <div className="space-y-2">
                      {(maelstromMacros?.macros || []).slice(0, 6).map((macro) => (
                        <div key={macro.name} className="flex items-center justify-between text-sm text-slate-300">
                          <span className="text-white">{macro.name}</span>
                          <span className="text-xs text-slate-500">{formatMaybe(macro.updated_at)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Bots</p>
                    {(maelstromBots?.bots || []).length === 0 && (
                      <p className="text-sm text-slate-500 italic">No bots detected.</p>
                    )}
                    <div className="space-y-2">
                      {(maelstromBots?.bots || []).map((bot, idx) => (
                        <div key={`${bot.bot_id ?? 'bot'}-${idx}`} className="flex items-center justify-between text-sm text-slate-300">
                          <span className="text-white">{formatMaybe(bot.name)}</span>
                          <span className="text-xs text-slate-500">{formatMaybe(bot.status)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </section>

            <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <h3 className="text-lg font-semibold text-white mb-4">Maelstrom Settings</h3>
                <div className="space-y-2 text-sm text-slate-300">
                  <p>Profile: <span className="text-white">{formatMaybe(maelstromSettings?.settings?.profile)}</span></p>
                  <p>Policy Mode: <span className="text-white">{formatMaybe(maelstromSettings?.settings?.policy_mode)}</span></p>
                  <p>Resolution: <span className="text-white">{formatMaybe(maelstromSettings?.settings?.resolution)}</span></p>
                  <p>Allow Live Automation: <span className="text-white">{formatBool(maelstromSettings?.settings?.allow_live_automation)}</span></p>
                  <p>Policy Loaded: <span className="text-white">{formatMaybe(maelstromSettings?.settings?.policy_loaded_utc)}</span></p>
                </div>
              </div>
              <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <h3 className="text-lg font-semibold text-white mb-4">Overlay Widgets</h3>
                {(maelstromOverlay?.widgets || []).length === 0 && (
                  <p className="text-sm text-slate-500 italic">No overlay widgets registered.</p>
                )}
                <div className="space-y-3">
                  {(maelstromOverlay?.widgets || []).map((widget, idx) => (
                    <div key={`${widget.plugin_id ?? 'widget'}-${idx}`} className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                      <p className="text-sm font-semibold text-white">{formatMaybe(widget.name)}</p>
                      <p className="text-xs text-slate-400">Profile: {formatMaybe(widget.required_profile)}</p>
                    </div>
                  ))}
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Remote Access Planner</h3>
                  <p className="text-sm text-slate-400">Audit and plan secure access tasks from the hub.</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={runRemoteAudit}
                    disabled={remoteLoading}
                    className="px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                  >
                    Run Audit
                  </button>
                  <button
                    onClick={runRemotePlan}
                    disabled={remoteLoading}
                    className="px-3 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                  >
                    Build Plan
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Target Domain</label>
                    <input
                      type="text"
                      value={remoteDomain}
                      onChange={(e) => setRemoteDomain(e.target.value)}
                      placeholder="hub.aaroneous.me"
                      className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">GitHub Query</label>
                    <input
                      type="text"
                      value={remoteGithubQuery}
                      onChange={(e) => setRemoteGithubQuery(e.target.value)}
                      placeholder="remote access oauth reverse proxy"
                      className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                    />
                  </div>
                  <div className="flex items-center justify-between bg-slate-800/50 border border-slate-700 rounded-lg px-3 py-2">
                    <span className="text-sm text-slate-300">Include GitHub research</span>
                    <button
                      onClick={() => setRemoteIncludeGithub(!remoteIncludeGithub)}
                      className={`relative w-12 h-6 rounded-full transition-colors ${remoteIncludeGithub ? 'bg-indigo-600' : 'bg-slate-700'}`}
                    >
                      <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${remoteIncludeGithub ? 'right-1' : 'left-1'}`} />
                    </button>
                  </div>
                  <div className="flex items-center justify-between bg-slate-800/50 border border-slate-700 rounded-lg px-3 py-2">
                    <span className="text-sm text-slate-300">Run Mimic Discovery</span>
                    <button
                      onClick={() => setRemoteRunMimic(!remoteRunMimic)}
                      className={`relative w-12 h-6 rounded-full transition-colors ${remoteRunMimic ? 'bg-emerald-600' : 'bg-slate-700'}`}
                    >
                      <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${remoteRunMimic ? 'right-1' : 'left-1'}`} />
                    </button>
                  </div>
                  {remoteError && (
                    <p className="text-sm text-rose-400">Error: {remoteError}</p>
                  )}
                </div>
                <div className="space-y-4">
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Audit Result</p>
                    <pre className="text-xs text-slate-200 whitespace-pre-wrap max-h-40 overflow-auto">{remoteAudit ? JSON.stringify(remoteAudit, null, 2) : 'No audit run yet.'}</pre>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Plan Output</p>
                    <pre className="text-xs text-slate-200 whitespace-pre-wrap max-h-40 overflow-auto">{remotePlan ? JSON.stringify(remotePlan, null, 2) : 'No plan generated yet.'}</pre>
                  </div>
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Live Patch</h3>
                  <p className="text-sm text-slate-400">Apply runtime patches or inspect patch subsystem status.</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={refreshPatchStatus}
                    className="px-3 py-2 bg-slate-800 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                  >
                    Refresh Status
                  </button>
                  <button
                    onClick={applyLivePatch}
                    className="px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold"
                  >
                    Apply Patch
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div>
                  <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Patch Payload (JSON)</label>
                  <textarea
                    value={patchPayload}
                    onChange={(e) => setPatchPayload(e.target.value)}
                    rows={10}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                  />
                  {patchError && <p className="text-sm text-rose-400 mt-2">{patchError}</p>}
                </div>
                <div className="space-y-4">
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Patch Status</p>
                    <pre className="text-xs text-slate-200 whitespace-pre-wrap max-h-40 overflow-auto">
                      {patchStatus ? JSON.stringify(patchStatus, null, 2) : 'No status loaded.'}
                    </pre>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Last Apply Result</p>
                    <pre className="text-xs text-slate-200 whitespace-pre-wrap max-h-40 overflow-auto">
                      {patchResult ? JSON.stringify(patchResult, null, 2) : 'No patch applied yet.'}
                    </pre>
                  </div>
                </div>
              </div>
            </section>
          </div>
        )}

        {activeTab === 'health' && (
          <div className="space-y-4">
            {(dataErrors.agents || dataErrors.health) && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm space-y-1">
                {dataErrors.agents && <p>Agents unavailable: {dataErrors.agents}</p>}
                {dataErrors.health && <p>Health metrics unavailable: {dataErrors.health}</p>}
              </div>
            )}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <h3 className="text-lg font-semibold text-white mb-6">Active Agent Fleet</h3>
                <div className="space-y-6">
                  {isLoading && agents.length === 0 && (
                    <p className="text-slate-500 italic">Loading agents...</p>
                  )}
                  {!isLoading && dataErrors.agents && agents.length === 0 && (
                    <p className="text-rose-400">Unable to load agents: {dataErrors.agents}</p>
                  )}
                  {!isLoading && !dataErrors.agents && agents.length === 0 && (
                    <p className="text-slate-500 italic">No agents currently online</p>
                  )}
                  {agents.map(agent => (
                    <div key={agent.session_id} className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                      <div className="flex justify-between items-start mb-3">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-full bg-indigo-500/20 flex items-center justify-center border border-indigo-500/30">
                            <User className="w-6 h-6 text-indigo-400" />
                          </div>
                          <div>
                            <h4 className="font-bold text-white">{agent.agent_name}</h4>
                            <p className="text-xs text-slate-400">{agent.session_id}</p>
                          </div>
                        </div>
                        <span className="px-2 py-1 bg-emerald-500/10 text-emerald-500 text-[10px] font-bold rounded uppercase tracking-wider border border-emerald-500/20">Active</span>
                      </div>
                      <div className="grid grid-cols-2 gap-4 text-sm mb-4">
                        <div>
                          <p className="text-slate-500 text-xs mb-1">Current Task</p>
                          <p className="text-slate-200 font-mono">{agent.current_task || 'Idle'}</p>
                        </div>
                        <div>
                          <p className="text-slate-500 text-xs mb-1">Active Tasks</p>
                          <p className="text-slate-200">{agent.active_tasks}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <h3 className="text-lg font-semibold text-white mb-6">System Health Metrics</h3>
                {isLoading && !health && (
                  <p className="text-slate-500 italic">Loading health metrics...</p>
                )}
                {!isLoading && dataErrors.health && !health && (
                  <p className="text-rose-400">Unable to load health metrics: {dataErrors.health}</p>
                )}
                {!isLoading && !dataErrors.health && !health && (
                  <p className="text-slate-500 italic">No health data available</p>
                )}
                {health && (
                  <div className="space-y-4">
                    <HealthMetric label="CPU Usage" value={health?.metrics.cpu_usage || '0%'} progress={health?.metrics.cpu_progress || 0} color="bg-indigo-500" />
                    <HealthMetric label="Memory Usage" value={health?.metrics.memory_usage || '0%'} progress={health?.metrics.memory_progress || 0} color="bg-sky-500" />
                    <HealthMetric label="Network Latency" value={health?.metrics.network_latency || '0ms'} progress={health?.metrics.network_progress || 0} color={health?.metrics.network_latency === 'timeout' ? 'bg-rose-500' : 'bg-emerald-500'} />
                    <HealthMetric label="Database Load" value={health?.metrics.database_load || '0%'} progress={health?.metrics.database_progress || 0} color={health?.metrics.database_load === 'healthy' ? 'bg-amber-500' : 'bg-rose-500'} />
                  </div>
                )}
              </section>
            </div>
          </div>
        )}

        {activeTab === 'security' && (
          <div className="space-y-8">
            {dataErrors.config && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Config data unavailable: {dataErrors.config}
              </div>
            )}
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <h3 className="text-lg font-semibold text-white mb-6">Security Overview</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center gap-3 mb-2">
                    <Shield className="text-emerald-400" size={20} />
                    <h4 className="font-bold text-white">Policy Mode</h4>
                  </div>
                  <select
                    value={config?.policy_mode || 'live_advisory'}
                    onChange={(e) => updateConfig('policy_mode', e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-emerald-400"
                  >
                    <option value="live_advisory">Live Advisory</option>
                    <option value="strict">Strict</option>
                    <option value="permissive">Permissive</option>
                  </select>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center gap-3 mb-2">
                    <Shield className="text-indigo-400" size={20} />
                    <h4 className="font-bold text-white">Autonomy</h4>
                  </div>
                  <select
                    value={config?.autonomy_level || 'advisory'}
                    onChange={(e) => updateConfig('autonomy_level', e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                  >
                    <option value="advisory">Advisory</option>
                    <option value="semi_autonomous">Semi-Autonomous</option>
                    <option value="fully_autonomous">Fully Autonomous</option>
                  </select>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center gap-3 mb-2">
                    <Shield className={config?.encryption_enabled ? "text-emerald-400" : "text-amber-400"} size={20} />
                    <h4 className="font-bold text-white">Encryption</h4>
                  </div>
                  <p className="text-sm text-slate-400">
                    {config?.encryption_enabled
                      ? "AES-256 encryption is active and protecting your secrets."
                      : "Encryption key not found. Secrets are stored in plaintext!"}
                  </p>
                </div>
              </div>
            </section>
          </div>
        )}

        {activeTab === 'settings' && (
          <div className="space-y-8">
            {dataErrors.config && (
              <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
                Config data unavailable: {dataErrors.config}
              </div>
            )}
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <h3 className="text-lg font-semibold text-white mb-6">System Settings</h3>
              <div className="space-y-6 max-w-2xl">
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Debug Mode</h4>
                    <p className="text-sm text-slate-400">Enable verbose logging for troubleshooting.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('debug_mode', !config?.debug_mode)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.debug_mode ? 'bg-indigo-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.debug_mode ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Require Consent</h4>
                    <p className="text-sm text-slate-400">Require user approval for critical operations.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('require_consent', !config?.require_consent)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.require_consent ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.require_consent ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Allow Screenshots</h4>
                    <p className="text-sm text-slate-400">Allow AI agents to capture screen for visual tasks.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('allow_screenshots', !config?.allow_screenshots)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.allow_screenshots ? 'bg-indigo-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.allow_screenshots ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Responses API</h4>
                    <p className="text-sm text-slate-400">Enable OpenAI Responses API endpoints.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('responses_api_enabled', !config?.responses_api_enabled)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.responses_api_enabled ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.responses_api_enabled ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Web Search</h4>
                    <p className="text-sm text-slate-400">Allow agents to call the web search tool.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('enable_web_search', !config?.enable_web_search)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.enable_web_search ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.enable_web_search ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">File Search</h4>
                    <p className="text-sm text-slate-400">Enable file search/indexing tools for agents.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('enable_file_search', !config?.enable_file_search)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.enable_file_search ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.enable_file_search ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Code Interpreter</h4>
                    <p className="text-sm text-slate-400">Permit the code interpreter tool for tasks.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('enable_code_interpreter', !config?.enable_code_interpreter)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.enable_code_interpreter ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.enable_code_interpreter ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-2">OpenAI Model</h4>
                  <select
                    value={config?.openai_model || 'gpt-4o'}
                    onChange={(e) => updateConfig('openai_model', e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                  >
                    <option value="gpt-4o">gpt-4o</option>
                    <option value="gpt-4o-mini">gpt-4o-mini</option>
                    <option value="gpt-4-turbo">gpt-4-turbo</option>
                    <option value="o1-preview">o1-preview</option>
                    <option value="o1-mini">o1-mini</option>
                  </select>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-2">API Endpoint</h4>
                  <input
                    type="text"
                    readOnly
                    value={API_BASE}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                  />
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-lg font-semibold text-white">Local LM Server (Ollama)</h3>
                <div className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  ollamaStatus === 'online'
                    ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20'
                    : 'bg-rose-500/10 text-rose-500 border-rose-500/20'
                }`}>
                  {ollamaStatus.toUpperCase()}
                </div>
              </div>
              {dataErrors.ollama && (
                <p className="text-sm text-rose-400 mb-4">Ollama status unavailable: {dataErrors.ollama}</p>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {ollamaModels.length === 0 && <p className="text-slate-500 italic col-span-full">No local models found.</p>}
                {ollamaModels.map(model => (
                  <div key={model.name} className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                    <div className="flex items-center gap-3 mb-2">
                      <Zap className="text-indigo-400" size={18} />
                      <h4 className="font-bold text-white truncate">{model.name}</h4>
                    </div>
                    <div className="text-xs text-slate-400 space-y-1">
                      <p>Size: {(model.size / 1024 / 1024 / 1024).toFixed(2)} GB</p>
                      <p>Params: {model.details.parameter_size}</p>
                      <p>Quant: {model.details.quantization_level}</p>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-lg font-semibold text-white">LM Studio Server</h3>
                <div className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  lmStudioStatus === 'online'
                    ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20'
                    : 'bg-rose-500/10 text-rose-500 border-rose-500/20'
                }`}>
                  {lmStudioStatus.toUpperCase()}
                </div>
              </div>
              <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                <div className="flex items-center gap-3 mb-2">
                  <Terminal className="text-sky-400" size={18} />
                  <h4 className="font-bold text-white">Endpoint</h4>
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={lmStudioUrl}
                    onChange={(e) => setLmStudioUrl(e.target.value)}
                    className="flex-1 bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                  />
                  <button
                    onClick={() => updateConfig('lm_studio_url', lmStudioUrl)}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition-colors"
                  >
                    Update
                  </button>
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-lg font-semibold text-white">ngrok Tunnel</h3>
                <div className={`px-3 py-1 rounded-full text-xs font-bold border ${
                  config?.ngrok_enabled
                    ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20'
                    : 'bg-slate-500/10 text-slate-400 border-slate-700/60'
                }`}>
                  {config?.ngrok_enabled ? 'ENABLED' : 'DISABLED'}
                </div>
              </div>
              <div className="space-y-4">
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Enable ngrok</h4>
                    <p className="text-sm text-slate-400">
                      {config?.ngrok_configured ? 'Auth token configured.' : 'Auth token missing in .env.'}
                    </p>
                  </div>
                  <button
                    onClick={() => updateConfig('ngrok_enabled', !config?.ngrok_enabled)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.ngrok_enabled ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.ngrok_enabled ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-2">Region</h4>
                  <select
                    value={ngrokRegion}
                    onChange={(e) => {
                      setNgrokRegion(e.target.value);
                      updateConfig('ngrok_region', e.target.value);
                    }}
                    className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                  >
                    <option value="us">us</option>
                    <option value="eu">eu</option>
                    <option value="ap">ap</option>
                    <option value="au">au</option>
                    <option value="sa">sa</option>
                    <option value="jp">jp</option>
                    <option value="in">in</option>
                  </select>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-2">Local Port</h4>
                  <div className="flex gap-2">
                    <input
                      type="number"
                      min={1024}
                      max={65535}
                      value={ngrokPort}
                      onChange={(e) => setNgrokPort(Number(e.target.value))}
                      className="flex-1 bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                    />
                    <button
                      onClick={() => updateConfig('ngrok_port', ngrokPort)}
                      className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition-colors"
                    >
                      Update
                    </button>
                  </div>
                </div>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

function NavItem({ icon, label, active, onClick }: { icon: React.ReactNode, label: string, active?: boolean, onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all ${
        active
          ? 'bg-indigo-600/10 text-indigo-400 border border-indigo-600/20'
          : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
      }`}
    >
      {icon}
      <span className="text-sm font-medium">{label}</span>
    </button>
  );
}

function StatCard({
  label,
  value,
  icon,
  trend,
  loading = false,
  error = false
}: {
  label: string,
  value: string,
  icon: React.ReactNode,
  trend: string,
  loading?: boolean,
  error?: boolean
}) {
  const badgeStyle = error
    ? 'bg-rose-500/10 text-rose-500'
    : trend.startsWith('+') || trend === 'Stable' || trend === '100%' || trend === 'Max'
      ? 'bg-emerald-500/10 text-emerald-500'
      : 'bg-amber-500/10 text-amber-500';
  return (
    <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800">
      <div className="flex justify-between items-start mb-4">
        <div className="p-2 bg-slate-800 rounded-lg">
          {icon}
        </div>
        {loading ? (
          <div className="h-5 w-16 rounded-full bg-slate-800 animate-pulse" />
        ) : (
          <span className={`text-xs font-bold px-2 py-1 rounded-full ${badgeStyle}`}>
            {trend}
          </span>
        )}
      </div>
      <p className="text-slate-400 text-sm font-medium mb-1">{label}</p>
      {loading ? (
        <div className="h-7 w-20 rounded bg-slate-800 animate-pulse" />
      ) : (
        <p className="text-2xl font-bold text-white">{value}</p>
      )}
    </div>
  );
}

function HealthMetric({ label, value, progress, color }: { label: string, value: string, progress: number, color: string }) {
  return (
    <div>
      <div className="flex justify-between text-sm mb-2">
        <span className="text-slate-400">{label}</span>
        <span className="text-white font-medium">{value}</span>
      </div>
      <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
        <div className={`h-full ${color} transition-all duration-500`} style={{ width: `${progress}%` }} />
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const normalized = normalizeStatus(status);
  const styles = {
    'Done': 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20',
    'In Progress': 'bg-indigo-500/10 text-indigo-500 border-indigo-500/20',
    'Queued': 'bg-slate-500/10 text-slate-500 border-slate-800',
    'Blocked': 'bg-amber-500/10 text-amber-500 border-amber-500/20',
    'Error': 'bg-rose-500/10 text-rose-500 border-rose-500/20',
  }[normalized] || 'bg-slate-500/10 text-slate-500 border-slate-800';

  const Icon = {
    'Done': CheckCircle2,
    'In Progress': Activity,
    'Queued': Clock,
    'Blocked': AlertCircle,
    'Error': AlertCircle,
  }[normalized] || Clock;

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${styles}`}>
      <Icon size={12} />
      {normalized}
    </span>
  );
}

export default App;
