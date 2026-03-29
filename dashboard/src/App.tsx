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
  Gamepad2,
  Loader2,
  CheckCircle2,
  Clock,
  AlertCircle,
  Github,
  Server,
  Compass
} from 'lucide-react';
import OptimizationPanel from './components/OptimizationPanel';
import ControlCenterTab from './tabs/ControlCenterTab';
import OverviewTab from './tabs/OverviewTab';
import TasksTab from './tabs/TasksTab';
import HealthTab from './tabs/HealthTab';
import StabilityTab from './tabs/StabilityTab';
import { fetchWithTimeout, fetchJson } from './data/api';
import { useRegistry } from './hooks/useRegistry';
import useHealth from './hooks/useHealth';
import type { AgentSummary, EventPreset, GuildStatusResponse, SwarmNodeStatus } from './types/missionControl';

interface Task {
  id: string;
  title: string;
  priority: string;
  status: string;
  assignee: string;
  updated: string;
  depends_on?: string;
  execution_mode?: string;
  approvals?: string;
  preferred_role?: string;
  domain?: string;
}

interface ApprovalRecord {
  approval_id: string;
  task_id: string;
  gate: string;
  status: string;
  requested_by?: string;
  created_at?: string;
}

interface OllamaModel {
  name: string;
  size: number;
  details: {
    parameter_size: string;
    quantization_level: string;
  };
}

interface LmStudioModel {
  id: string;
  owned_by?: string;
}

interface Event {
  timestamp: string;
  type: string;
  message: string;
  color: string;
  traceId?: string;
  timeMs?: number;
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
  hives?: HiveStatusSummary;
}

interface HealthSummary {
  status?: string;
  overall_status?: string;
  health_score?: string;
  uptime?: string;
  components?: {
    hives?: string;
  };
  metrics: HealthMetrics;
}

interface HiveModuleStatus {
  module_id?: string;
  display_name?: string;
  health?: Record<string, unknown> | null;
  capabilities?: string[];
  capability_count?: number;
  verification?: {
    ok?: boolean | null;
    issues?: string[];
    details?: Record<string, unknown>;
  };
  last_repair?: Record<string, unknown> | null;
  pending_acks?: number;
}

interface HiveStatusSummary {
  modules?: HiveModuleStatus[];
  count?: number;
}

interface FullConfig {
  openai_model: string;
  debug_mode: boolean;
  policy_mode: string;
  autonomy_level: string;
  require_consent: boolean;
  allow_screenshots: boolean;
  self_review_enabled: boolean;
  ollama_url: string;
  lm_studio_url: string;
  merlin_chat_provider?: string;
  merlin_chat_model?: string | null;
  ollama_model_pool?: string[];
  lm_studio_model_pool?: string[];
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
  endpoint?: string;
  teachers?: string[] | string;
  prompt_count?: number;
  category?: string | null;
  max_prompts?: number | null;
  repeat?: number;
  sleep?: number;
  delay?: number;
  resource_aware?: boolean;
  cpu_max?: number | null;
  mem_max?: number | null;
  resource_wait?: number | null;
  merged_jsonl?: string;
  merged_parquet?: string;
  merged_inputs?: string[];
  last_batch?: {
    index?: number;
    return_code?: number;
    seconds?: number;
    current_total_before?: number;
    current_total_after?: number;
  };
  last_merge?: {
    return_code?: number;
    seconds?: number;
  };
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
  setup_notes?: string[];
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

interface Phase2TelemetryItem {
  events_total?: number;
  errors_total?: number;
  success_rate?: number;
  last_event_at?: string | null;
  custom_metrics?: Record<string, number>;
}

interface Phase2TelemetryResponse {
  telemetry?: Record<string, Phase2TelemetryItem>;
}

interface Phase2ComponentsResponse {
  components?: string[];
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

interface ImitationCaptureStatus {
  recording?: boolean;
  session_dir?: string;
  frame_count?: number;
  input_count?: number;
  event_count?: number;
  interval_ms?: number;
  profile?: string;
  config_path?: string;
  started_utc?: string;
  ended_utc?: string | null;
}

interface ImitationStatusResponse extends ImitationCaptureStatus {
  success?: boolean;
  message?: string;
  error?: string;
  data?: ImitationCaptureStatus | null;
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

interface UiImageEntry {
  name: string;
  path: string;
  size_bytes?: number;
  updated_at?: string;
}

interface AuthUserProfile {
  login?: string;
  name?: string;
  avatar_url?: string;
  email?: string;
}

interface PanelRefreshConfig {
  tasks: number;
  agents: number;
  batch: number;
  github: number;
}

interface DiagnosticsResult {
  healthStatus: number | null;
  configStatus: number | null;
  healthMs: number | null;
  configMs: number | null;
  wsMs: number | null;
  wsStatus: 'ok' | 'error' | 'timeout';
  errors: string[];
  updatedAt: string | null;
}

interface SelfReviewResult {
  run_id?: string;
  output_dir?: string;
  zip_path?: string;
  captures?: unknown[];
}

const LOCAL_API_BASE = 'http://127.0.0.1:8000';
const LOCAL_API_CANDIDATES = [
  'http://127.0.0.1:8000',
  'http://127.0.0.1:8001',
  'http://127.0.0.1:8002',
  'http://127.0.0.1:8003',
  'http://localhost:8000',
  'http://localhost:8001',
];
const REMOTE_API_BASE = 'http://hub.aaroneous.me';
const API_BASE_STORAGE_KEY = 'aas_api_base_url';
const REFRESH_INTERVAL_STORAGE_KEY = 'aas_refresh_interval_sec';
const PANEL_REFRESH_STORAGE_KEY = 'aas_panel_refresh_intervals';
const ONBOARDING_STORAGE_KEY = 'aas_onboarding_complete';
const EVENT_FILTER_STORAGE_KEY = 'aas_event_filter';
const EVENT_PRESET_STORAGE_KEY = 'aas_event_presets';
const FOCUS_MODE_STORAGE_KEY = 'aas_focus_mode';
const TASK_VIEW_STORAGE_KEY = 'aas_task_view';
const CONFIRM_SKIP_STORAGE_KEY = 'aas_skip_destructive_confirm';
const ACTIVE_TAB_STORAGE_KEY = 'aas_active_tab';
const TASK_PIN_STORAGE_KEY = 'aas_task_pins';
const TASK_STATUS_FILTER_STORAGE_KEY = 'aas_task_status_filter';
const TASK_DENSITY_STORAGE_KEY = 'aas_task_density';
const TASK_SORT_STORAGE_KEY = 'aas_task_sort';
const NOTIFY_PREFS_STORAGE_KEY = 'aas_notify_prefs';
const PAUSE_ON_HIDDEN_STORAGE_KEY = 'aas_pause_on_hidden';
const SWARM_NODE_STORAGE_KEY = 'aas_swarm_node_id';
const AUTH_TOKEN_STORAGE_KEY = 'aas_auth_token';
const AUTH_USER_STORAGE_KEY = 'aas_auth_user';
const AUTH_STATE_STORAGE_KEY = 'aas_auth_state';
const HOMEGATEWAY_BASE = (import.meta.env.VITE_HOMEGATEWAY_URL || 'http://127.0.0.1:8100').replace(/\/$/, '');
const ACTIVE_TABS = [
  'overview',
  'control-center',
  'tasks',
  'health',
  'console',
  'batch',
  'optimization',
  'game-automation',
  'systems',
  'github',
  'stability',
  'security',
  'settings',
] as const;

const normalizeTabValue = (value: string): string => value.trim().toLowerCase().replace(/_/g, '-');

const resolveUrlTab = (): string | null => {
  if (typeof window === 'undefined') return null;
  try {
    const url = new URL(window.location.href);
    const queryTab = url.searchParams.get('tab');
    if (queryTab) return normalizeTabValue(queryTab);
  } catch {
    // ignore URL parse errors
  }
  try {
    const rawHash = window.location.hash.replace('#', '');
    if (!rawHash) return null;
    if (rawHash.includes('tab=')) {
      const match = rawHash.match(/tab=([^&]+)/);
      if (match && match[1]) return normalizeTabValue(decodeURIComponent(match[1]));
      return null;
    }
    return normalizeTabValue(rawHash);
  } catch {
    return null;
  }
};

const resolveInitialTab = (): string => {
  if (typeof window === 'undefined') return 'overview';
  const urlTab = resolveUrlTab();
  if (urlTab && ACTIVE_TABS.includes(urlTab as (typeof ACTIVE_TABS)[number])) return urlTab;
  try {
    const stored = window.localStorage.getItem(ACTIVE_TAB_STORAGE_KEY);
    if (stored && ACTIVE_TABS.includes(stored as (typeof ACTIVE_TABS)[number])) return stored;
  } catch {
    // ignore storage errors
  }
  return 'overview';
};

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
  if (typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window) {
    return LOCAL_API_BASE;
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

const normalizeApiBase = (value: string): string => value.replace(/\/$/, '');

const probeApiBase = async (base: string, timeoutMs = 1200): Promise<boolean> => {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${base}/health`, { signal: controller.signal });
    if (!res.ok) return false;
    const data = await res.json();
    return Boolean(
      data?.status === 'healthy'
      || data?.overall_status === 'healthy'
      || data?.components
    );
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
};

const discoverApiBase = async (currentBase: string): Promise<string | null> => {
  const normalized = normalizeApiBase(currentBase);
  const candidates = Array.from(new Set([normalized, ...LOCAL_API_CANDIDATES.map(normalizeApiBase)]))
    .filter(Boolean);
  for (const candidate of candidates) {
    if (await probeApiBase(candidate)) return candidate;
  }
  return null;
};

const API_BASE = resolveApiBase().replace(/\/$/, '');
const MERLIN_UI_URL = import.meta.env.VITE_MERLIN_UI_URL as string | undefined;
const FORTRESS_URL = import.meta.env.VITE_FORTRESS_URL as string | undefined;
const HIVE_URL = import.meta.env.VITE_HIVE_URL as string | undefined;
const SWARM_URL = import.meta.env.VITE_SWARM_URL as string | undefined;
const PLUGIN_UI_URL = import.meta.env.VITE_PLUGIN_UI_URL as string | undefined;

const resolveControlUrl = (override: string | undefined, path: string) => {
  if (override && override.trim().length > 0) {
    return override.replace(/\/$/, '');
  }
  return `${API_BASE}${path}`;
};
const API_TIMEOUT_MS = 8000;
const DEFAULT_REFRESH_INTERVAL_SEC = 60;
const MAX_REFRESH_INTERVAL_SEC = 3600;
const MAX_PANEL_REFRESH_SEC = 3600;
const TASK_SLA_HOURS = 4;
const HEATLINE_BUCKETS = 12;
const CURRENT_USER = 'Sixth';
const WHATS_NEW_ITEMS = [
  { title: 'Connectivity tools', detail: 'New diagnostics drawer + retry scheduling.', date: 'Feb 3' },
  { title: 'Focus Mode', detail: 'Hide non-critical panels for ops-only workflows.', date: 'Feb 3' },
  { title: 'Panel refresh controls', detail: 'Per-panel polling intervals and inline retries.', date: 'Feb 3' },
];
const DEFAULT_PANEL_REFRESH: PanelRefreshConfig = {
  tasks: 30,
  agents: 30,
  batch: 60,
  github: 120,
};
const TASK_STATUS_OPTIONS = ['Queued', 'In Progress', 'Blocked', 'Error', 'Done'] as const;
const TASK_PRIORITY_OPTIONS = ['Urgent', 'High', 'Medium', 'Low'] as const;
const DEFAULT_TASK_STATUS_FILTER = TASK_STATUS_OPTIONS.reduce<Record<string, boolean>>((acc, status) => {
  acc[status] = true;
  return acc;
}, {});

const clampRefreshInterval = (value: number): number => {
  if (!Number.isFinite(value)) return DEFAULT_REFRESH_INTERVAL_SEC;
  if (value <= 0) return 0;
  return Math.min(Math.round(value), MAX_REFRESH_INTERVAL_SEC);
};

const clampPanelRefresh = (value: number): number => {
  if (!Number.isFinite(value)) return 0;
  if (value <= 0) return 0;
  return Math.min(Math.round(value), MAX_PANEL_REFRESH_SEC);
};

const loadRefreshInterval = (): number => {
  if (typeof window === 'undefined') return DEFAULT_REFRESH_INTERVAL_SEC;
  try {
    const stored = window.localStorage.getItem(REFRESH_INTERVAL_STORAGE_KEY);
    if (stored === null) return DEFAULT_REFRESH_INTERVAL_SEC;
    return clampRefreshInterval(Number(stored));
  } catch {
    return DEFAULT_REFRESH_INTERVAL_SEC;
  }
};

const loadPanelRefresh = (): PanelRefreshConfig => {
  if (typeof window === 'undefined') return DEFAULT_PANEL_REFRESH;
  try {
    const stored = window.localStorage.getItem(PANEL_REFRESH_STORAGE_KEY);
    if (!stored) return DEFAULT_PANEL_REFRESH;
    const parsed = JSON.parse(stored) as Partial<PanelRefreshConfig>;
    return {
      tasks: clampPanelRefresh(parsed.tasks ?? DEFAULT_PANEL_REFRESH.tasks),
      agents: clampPanelRefresh(parsed.agents ?? DEFAULT_PANEL_REFRESH.agents),
      batch: clampPanelRefresh(parsed.batch ?? DEFAULT_PANEL_REFRESH.batch),
      github: clampPanelRefresh(parsed.github ?? DEFAULT_PANEL_REFRESH.github),
    };
  } catch {
    return DEFAULT_PANEL_REFRESH;
  }
};

const notifyDesktopRefresh = async ({
  isDesktop,
  allowDesktop,
  allowHaptic,
}: {
  isDesktop: boolean;
  allowDesktop: boolean;
  allowHaptic: boolean;
}): Promise<void> => {
  if (!isDesktop) return;
  if (allowDesktop) {
    try {
      const { sendNotification, isPermissionGranted, requestPermission } = await import('@tauri-apps/plugin-notification');
      let granted = await isPermissionGranted();
      if (!granted) {
        const permission = await requestPermission();
        granted = permission === 'granted';
      }
      if (granted) {
        await sendNotification({ title: 'AAS Dashboard', body: 'Refresh complete' });
      }
    } catch {
      // ignore notification failures
    }
  }
  if (allowHaptic) {
    try {
      if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
        navigator.vibrate(15);
      }
    } catch {
      // ignore haptic failures
    }
  }
};

const normalizeStatus = (status: string): string => {
  const key = status.trim().toLowerCase();
  if (key === 'in progress' || key === 'in_progress') return 'In Progress';
  if (key === 'done' || key === 'completed') return 'Done';
  if (key === 'queued' || key === 'queue') return 'Queued';
  if (key === 'blocked') return 'Blocked';
  if (key === 'error' || key === 'failed') return 'Error';
  return status;
};

const formatExecutionMode = (mode?: string): string => {
  if (!mode || mode === '-') return 'auto';
  return mode.replace(/_/g, ' ').replace(/-/g, ' ').trim();
};

const parseApprovals = (value?: string): { gate: string; status: string }[] => {
  if (!value) return [];
  const trimmed = value.trim();
  if (!trimmed || trimmed === '-') return [];
  return trimmed
    .split(',')
    .map((entry) => {
      const [gate, status] = entry.split(':');
      return { gate: (gate || '').trim(), status: (status || '').trim() };
    })
    .filter((entry) => entry.gate.length > 0);
};

const formatApprovalSummary = (approvals?: string): string => {
  const entries = parseApprovals(approvals);
  if (!entries.length) return 'none';
  return entries.map((entry) => `${entry.gate}:${entry.status}`).join(', ');
};

const hasPendingApproval = (approvals?: string, gate?: string): boolean => {
  const entries = parseApprovals(approvals);
  return entries.some((entry) => {
    if (gate && entry.gate !== gate) return false;
    return entry.status.toLowerCase() === 'pending';
  });
};

const priorityRank = (priority: string): number => {
  const key = (priority || '').toLowerCase();
  if (key.includes('critical')) return 4;
  if (key.includes('high')) return 3;
  if (key.includes('medium')) return 2;
  if (key.includes('low')) return 1;
  return 0;
};

const statusSortRank = (status: string): number => {
  const order: Record<string, number> = {
    'In Progress': 1,
    'Queued': 2,
    'Blocked': 3,
    'Error': 4,
    'Done': 5,
  };
  return order[status] ?? 99;
};

const getErrorMessage = (err: unknown): string => {
  if (err instanceof Error && err.message) {
    const message = err.message;
    if (message.toLowerCase().includes('signal is aborted')) {
      return 'Request timed out';
    }
    if (message.toLowerCase().includes('aborterror')) {
      return 'Request timed out';
    }
    return message;
  }
  if (typeof err === 'string') return err;
  return 'Unknown error';
};

const normalizeImitationStatus = (
  payload: ImitationStatusResponse | null
): ImitationCaptureStatus | null => {
  if (!payload) return null;
  if (payload.data && typeof payload.data === 'object') {
    return payload.data as ImitationCaptureStatus;
  }
  if (typeof payload.message === 'string' && payload.message.trim()) {
    try {
      const parsed = JSON.parse(payload.message) as ImitationCaptureStatus;
      if (parsed && typeof parsed === 'object') {
        return parsed;
      }
    } catch {
      // ignore parse errors
    }
  }
  const fields: Array<keyof ImitationCaptureStatus> = [
    'recording',
    'session_dir',
    'frame_count',
    'input_count',
    'event_count',
    'interval_ms',
    'profile',
    'config_path',
    'started_utc',
    'ended_utc',
  ];
  const hasTopLevel = fields.some((key) => payload[key] !== undefined);
  if (!hasTopLevel) return null;
  const normalized: ImitationCaptureStatus = {};
  fields.forEach((key) => {
    const value = payload[key];
    if (value !== undefined) {
      (normalized as Record<string, unknown>)[key] = value;
    }
  });
  return normalized;
};

const statusBadge = (status: number | null) => {
  if (status === null) return { label: 'OFFLINE', className: 'bg-rose-500/10 text-rose-300 border-rose-500/20' };
  if (status >= 200 && status < 300) return { label: 'OK', className: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' };
  return { label: `ERR ${status}`, className: 'bg-amber-500/10 text-amber-300 border-amber-500/20' };
};

const parseDateValue = (value?: string | null): number | null => {
  if (!value) return null;
  const parsed = Date.parse(value);
  if (Number.isNaN(parsed)) return null;
  return parsed;
};

const minutesSince = (value?: string | null): number | null => {
  const parsed = parseDateValue(value);
  if (parsed === null) return null;
  return Math.floor((Date.now() - parsed) / 60000);
};

const formatAgeFromMs = (value?: number | null): string => {
  if (!value) return '—';
  const delta = Math.max(0, Date.now() - value);
  if (delta < 60000) return 'just now';
  const minutes = Math.floor(delta / 60000);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
};

const resolveEventTimeMs = (event: Event): number => {
  if (typeof event.timeMs === 'number') return event.timeMs;
  const parsed = parseDateValue(event.timestamp);
  return parsed ?? Date.now();
};

const categorizeEvent = (event: Event): 'system' | 'task' | 'batch' | 'github' | 'plugin' | 'other' => {
  const type = (event.type || '').toUpperCase();
  if (type === 'SYSTEM' || type === 'HEALTH_UPDATE' || type.includes('CONFIG')) return 'system';
  if (type.startsWith('BATCH_')) return 'batch';
  if (type === 'CREATED' || type === 'CLAIMED' || type === 'COMPLETED') return 'task';
  if (type.startsWith('GITHUB')) return 'github';
  if (type.includes('PLUGIN')) return 'plugin';
  return 'other';
};

function App() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [activeTab, setActiveTab] = useState(() => resolveInitialTab());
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
  const [lmStudioModels, setLmStudioModels] = useState<LmStudioModel[]>([]);
  const [lmStudioUrl, setLmStudioUrl] = useState('http://localhost:1234');
  const [merlinChatMessages, setMerlinChatMessages] = useState<Array<{
    role: 'user' | 'assistant' | 'system';
    content: string;
    at: number;
    provider?: string;
    model?: string | null;
    error?: boolean;
  }>>([]);
  const [merlinChatInput, setMerlinChatInput] = useState('');
  const [merlinChatBusy, setMerlinChatBusy] = useState(false);
  const [merlinChatProvider, setMerlinChatProvider] = useState<'auto' | 'merlin' | 'lm_studio' | 'ollama'>('auto');
  const [merlinChatModel, setMerlinChatModel] = useState('');
  const [ollamaModelPool, setOllamaModelPool] = useState<string[]>([]);
  const [lmStudioModelPool, setLmStudioModelPool] = useState<string[]>([]);
  const [llmWarmBusy, setLlmWarmBusy] = useState(false);
  const [llmWarmResult, setLlmWarmResult] = useState<string | null>(null);
  const [ngrokRegion, setNgrokRegion] = useState('us');
  const [ngrokPort, setNgrokPort] = useState(8000);
  const [health, setHealth] = useState<HealthSummary | null>(null);
  const [config, setConfig] = useState<FullConfig | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [toast, setToast] = useState<{ message: string; color: string } | null>(null);
  const [githubLoginBusy, setGithubLoginBusy] = useState(false);
  const [authToken, setAuthToken] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUserProfile | null>(null);
  const [authState, setAuthState] = useState<string | null>(null);
  const [gitStatus, setGitStatus] = useState<{ branch?: string; status?: string[]; error?: string }>({});
  const [batchSummary, setBatchSummary] = useState<{ batches_submitted?: number; batches_completed?: number; tasks_processed?: number; total_cost_saved?: number }>({});
  const [githubJobs, setGithubJobs] = useState<GitJob[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [dataErrors, setDataErrors] = useState<Record<string, string>>({});
  const [hivesStatus, setHivesStatus] = useState<HiveStatusSummary | null>(null);
  const [swarmNodes, setSwarmNodes] = useState<SwarmNodeStatus[]>([]);
  const [stabilityData, setStabilityData] = useState<any>(null);
  const [swarmActionBusyId, setSwarmActionBusyId] = useState<string | null>(null);
  const [guildStatus, setGuildStatus] = useState<GuildStatusResponse | null>(null);
  const [merlinStatus, setMerlinStatus] = useState<MerlinStatus | null>(null);
  const [merlinSeedStatus, setMerlinSeedStatus] = useState<MerlinSeedStatus | null>(null);
  const [maelstromStatus, setMaelstromStatus] = useState<MaelstromStatus | null>(null);
  const [maelstromScripts, setMaelstromScripts] = useState<MaelstromScriptsResponse | null>(null);
  const [maelstromMacros, setMaelstromMacros] = useState<MaelstromMacrosResponse | null>(null);
  const [maelstromSettings, setMaelstromSettings] = useState<MaelstromSettingsResponse | null>(null);
  const [maelstromTelemetry, setMaelstromTelemetry] = useState<MaelstromTelemetryResponse | null>(null);
  const [maelstromBots, setMaelstromBots] = useState<MaelstromBotsResponse | null>(null);
  const [maelstromOverlay, setMaelstromOverlay] = useState<MaelstromOverlayResponse | null>(null);
  const [imitationStatus, setImitationStatus] = useState<ImitationCaptureStatus | null>(null);
  const [imitationError, setImitationError] = useState<string | null>(null);
  const [imitationLoading, setImitationLoading] = useState(false);
  const [imitationBusy, setImitationBusy] = useState(false);
  const [imitationIntervalMs, setImitationIntervalMs] = useState('100');
  const [imitationFps, setImitationFps] = useState('');
  const [imitationSessionName, setImitationSessionName] = useState('');
  const [imitationProfile, setImitationProfile] = useState('dueling_diego');
  const [imitationConfigPath, setImitationConfigPath] = useState('');
  const [imitationUpdatedAt, setImitationUpdatedAt] = useState<number | null>(null);
  const [phase2Telemetry, setPhase2Telemetry] = useState<Record<string, Phase2TelemetryItem> | null>(null);
  const [phase2Components, setPhase2Components] = useState<string[]>([]);
  const [phase2Error, setPhase2Error] = useState<string | null>(null);
  const [phase2Selected, setPhase2Selected] = useState('');
  const [phase2Payload, setPhase2Payload] = useState('{\n  "sample": true\n}');
  const [phase2RecordResult, setPhase2RecordResult] = useState<Record<string, unknown> | null>(null);
  const [phase2Latest, setPhase2Latest] = useState<Record<string, unknown> | null>(null);
  const [phase2Recording, setPhase2Recording] = useState(false);
  const [systemsLoading, setSystemsLoading] = useState(false);
  const [systemsError, setSystemsError] = useState<string | null>(null);
  const [selfReviewBusy, setSelfReviewBusy] = useState(false);
  const [selfReviewResult, setSelfReviewResult] = useState<SelfReviewResult | null>(null);
  const [selfReviewError, setSelfReviewError] = useState<string | null>(null);
  const [selfReviewTarget, setSelfReviewTarget] = useState<'mission_control' | 'custom'>('mission_control');
  const [selfReviewAppPath, setSelfReviewAppPath] = useState('');
  const [selfReviewWindowTitle, setSelfReviewWindowTitle] = useState('AAS Mission Control');
  const [selfReviewPanels, setSelfReviewPanels] = useState('');
  const [selfReviewScreens, setSelfReviewScreens] = useState('');
  const [selfReviewCloseOnFinish, setSelfReviewCloseOnFinish] = useState(true);
  const [selfReviewOutputTag, setSelfReviewOutputTag] = useState('');
  const [selfReviewDpiScales, setSelfReviewDpiScales] = useState('100');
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
  const [hubHealthStatus, setHubHealthStatus] = useState<number | null>(null);
  const [hubConfigStatus, setHubConfigStatus] = useState<number | null>(null);
  const [copyNotice, setCopyNotice] = useState<string | null>(null);
  const [hubActionBusy, setHubActionBusy] = useState(false);
  const [hubActionLabel, setHubActionLabel] = useState<string | null>(null);
  const [skipDestructiveConfirm, setSkipDestructiveConfirm] = useState(() => {
    if (typeof window === 'undefined') return false;
    try {
      return window.localStorage.getItem(CONFIRM_SKIP_STORAGE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const [confirmAction, setConfirmAction] = useState<{
    action: 'hub_stop' | 'hub_restart';
    title: string;
    body: string;
    label: string;
  } | null>(null);
  const [apiBaseOverride, setApiBaseOverride] = useState<string | null>(null);
  const confirmModalRef = useRef<HTMLDivElement | null>(null);
  const consoleContainerRef = useRef<HTMLDivElement | null>(null);
  const [reconnectBusy, setReconnectBusy] = useState(false);
  const [, setRefreshToastPending] = useState(false);
  const refreshToastPendingRef = useRef(false);
  const [lastRefreshAt, setLastRefreshAt] = useState<string | null>(null);
  const [lastRefreshFull, setLastRefreshFull] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);
  const [apiPulse, setApiPulse] = useState<'ok' | 'warn' | 'error' | null>(null);
  const [lastRefreshTimestamp, setLastRefreshTimestamp] = useState<number | null>(null);
  const [lastRefreshText, setLastRefreshText] = useState<string | null>(null);
  const [showLastRefresh, setShowLastRefresh] = useState(false);
  const [refreshCheckPulse, setRefreshCheckPulse] = useState(false);
  const [refreshIntervalSec, setRefreshIntervalSec] = useState(() => loadRefreshInterval());
  const [panelRefresh, setPanelRefresh] = useState<PanelRefreshConfig>(() => loadPanelRefresh());
  const [focusMode, setFocusMode] = useState(() => {
    if (typeof window === 'undefined') return false;
    try {
      return window.localStorage.getItem(FOCUS_MODE_STORAGE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const [taskView, setTaskView] = useState(() => {
    if (typeof window === 'undefined') return 'all';
    try {
      return window.localStorage.getItem(TASK_VIEW_STORAGE_KEY) || 'all';
    } catch {
      return 'all';
    }
  });
  const [taskSearch, setTaskSearch] = useState('');
  const [taskSort, setTaskSort] = useState(() => {
    if (typeof window === 'undefined') return 'updated_desc';
    try {
      return window.localStorage.getItem(TASK_SORT_STORAGE_KEY) || 'updated_desc';
    } catch {
      return 'updated_desc';
    }
  });
  const [taskStatusFilter, setTaskStatusFilter] = useState<Record<string, boolean>>(() => {
    if (typeof window === 'undefined') return DEFAULT_TASK_STATUS_FILTER;
    try {
      const stored = window.localStorage.getItem(TASK_STATUS_FILTER_STORAGE_KEY);
      if (stored) {
        return { ...DEFAULT_TASK_STATUS_FILTER, ...(JSON.parse(stored) as Record<string, boolean>) };
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_TASK_STATUS_FILTER;
  });
  const [taskDensity, setTaskDensity] = useState<'comfortable' | 'compact'>(() => {
    if (typeof window === 'undefined') return 'comfortable';
    try {
      const stored = window.localStorage.getItem(TASK_DENSITY_STORAGE_KEY);
      if (stored === 'compact') return 'compact';
    } catch {
      // ignore storage errors
    }
    return 'comfortable';
  });
  const [pinnedTaskIds, setPinnedTaskIds] = useState<string[]>(() => {
    if (typeof window === 'undefined') return [];
    try {
      const stored = window.localStorage.getItem(TASK_PIN_STORAGE_KEY);
      if (stored) return JSON.parse(stored) as string[];
    } catch {
      // ignore storage errors
    }
    return [];
  });
  const [selectedTaskIds, setSelectedTaskIds] = useState<Record<string, boolean>>({});
  const [eventFilter, setEventFilter] = useState<Record<string, boolean>>(() => {
    if (typeof window === 'undefined') return { system: true, task: true, batch: true, github: true, plugin: true, other: true };
    try {
      const stored = window.localStorage.getItem(EVENT_FILTER_STORAGE_KEY);
      if (stored) return JSON.parse(stored) as Record<string, boolean>;
    } catch {
      // ignore storage errors
    }
    return { system: true, task: true, batch: true, github: true, plugin: true, other: true };
  });
  const [eventPresets, setEventPresets] = useState<EventPreset[]>(() => {
    if (typeof window === 'undefined') {
      return [
        { name: 'All', categories: { system: true, task: true, batch: true, github: true, plugin: true, other: true } },
        { name: 'Ops', categories: { system: true, task: true, batch: true, github: false, plugin: false, other: false } },
      ];
    }
    try {
      const stored = window.localStorage.getItem(EVENT_PRESET_STORAGE_KEY);
      if (stored) return JSON.parse(stored) as EventPreset[];
    } catch {
      // ignore storage errors
    }
    return [
      { name: 'All', categories: { system: true, task: true, batch: true, github: true, plugin: true, other: true } },
      { name: 'Ops', categories: { system: true, task: true, batch: true, github: false, plugin: false, other: false } },
    ];
  });
  const [consolePaused, setConsolePaused] = useState(false);
  const [consoleFollow, setConsoleFollow] = useState(true);
  const [consoleSearch, setConsoleSearch] = useState('');
  const [consoleRange, setConsoleRange] = useState<'15m' | '1h' | '24h' | 'all'>('1h');
  const [consoleGrouped, setConsoleGrouped] = useState(false);
  const [consoleSnapshot, setConsoleSnapshot] = useState<Event[]>([]);
  const [consolePausedAt, setConsolePausedAt] = useState<number | null>(null);
  const [consoleClearedAt, setConsoleClearedAt] = useState<number | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [taskActionBusyId, setTaskActionBusyId] = useState<string | null>(null);
  const [taskUpdateBusy, setTaskUpdateBusy] = useState(false);
  const [taskUpdateError, setTaskUpdateError] = useState<string | null>(null);
  const [taskEditDraft, setTaskEditDraft] = useState({
    title: '',
    status: '',
    priority: '',
    assignee: '',
    depends_on: '',
    execution_mode: '',
    approvals: '',
    preferred_role: '',
    domain: '',
  });
  const [dependencyInput, setDependencyInput] = useState('');
  const [dependencyHighlight, setDependencyHighlight] = useState(0);
  const [dependencyInputFocused, setDependencyInputFocused] = useState(false);
  const [selectedTaskApprovals, setSelectedTaskApprovals] = useState<ApprovalRecord[]>([]);
  const [approvalNotes, setApprovalNotes] = useState<Record<string, string>>({});
  const [selectedAgent, setSelectedAgent] = useState<AgentSummary | null>(null);
  const {
    agentSearch,
    setAgentSearch,
    agentSort,
    setAgentSort,
    agentShowIdle,
    setAgentShowIdle,
    filteredAgents,
  } = useHealth(agents);
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsResult | null>(null);
  const [diagnosticsRunning, setDiagnosticsRunning] = useState(false);
  const [diagnosticsReport, setDiagnosticsReport] = useState('');
  const [connectivityOpen, setConnectivityOpen] = useState(false);
  const [connectivityRetryAt, setConnectivityRetryAt] = useState<number | null>(null);
  const [connectivityDelaySec, setConnectivityDelaySec] = useState(15);
  const [connectivityCountdown, setConnectivityCountdown] = useState<string | null>(null);
  const [apiCallLog, setApiCallLog] = useState<{ time: number; ok: boolean }[]>([]);
  const [panelUpdatedAt, setPanelUpdatedAt] = useState<{
    tasks: number | null;
    agents: number | null;
    batch: number | null;
    github: number | null;
    health: number | null;
  }>({
    tasks: null,
    agents: null,
    batch: null,
    github: null,
    health: null,
  });
  const [notifyPrefs, setNotifyPrefs] = useState<{ desktop: boolean; haptic: boolean }>(() => {
    if (typeof window === 'undefined') return { desktop: true, haptic: true };
    try {
      const stored = window.localStorage.getItem(NOTIFY_PREFS_STORAGE_KEY);
      if (stored) {
        const parsed = JSON.parse(stored) as { desktop?: boolean; haptic?: boolean };
        return { desktop: parsed.desktop !== false, haptic: parsed.haptic !== false };
      }
    } catch {
      // ignore storage errors
    }
    return { desktop: true, haptic: true };
  });
  const [pauseRefreshOnHidden, setPauseRefreshOnHidden] = useState(() => {
    if (typeof window === 'undefined') return true;
    try {
      const stored = window.localStorage.getItem(PAUSE_ON_HIDDEN_STORAGE_KEY);
      if (stored !== null) return stored === '1';
    } catch {
      // ignore storage errors
    }
    return true;
  });
  const notifyPrefsRef = useRef(notifyPrefs);
  const apiRecoveryAttemptedRef = useRef(false);
  const [lastWsConnectedAt, setLastWsConnectedAt] = useState<string | null>(null);
  const [onboardingDismissed, setOnboardingDismissed] = useState(() => {
    if (typeof window === 'undefined') return false;
    try {
      return window.localStorage.getItem(ONBOARDING_STORAGE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const isDesktop = useMemo(
    () => typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window,
    []
  );
  const hasLoadedRef = useRef(false);
  const merlinDefaultsRef = useRef(false);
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
  const registry = useRegistry(API_BASE);
  const refreshRegistry = registry.refresh;
  const [uiImages, setUiImages] = useState<UiImageEntry[]>([]);
  const [uiImageError, setUiImageError] = useState<string | null>(null);
  const [uiImageAutoRefresh, setUiImageAutoRefresh] = useState(false);
  const [uiImageIntervalSec, setUiImageIntervalSec] = useState(60);
  const [uiImageCaptureBusy, setUiImageCaptureBusy] = useState(false);
  const [uiImageCaptureError, setUiImageCaptureError] = useState<string | null>(null);
  const [uiImageCaptureResult, setUiImageCaptureResult] = useState<Record<string, unknown> | null>(null);
  const [pluginCommandId, setPluginCommandId] = useState('');
  const [pluginCommandName, setPluginCommandName] = useState('');
  const [pluginCommandArgs, setPluginCommandArgs] = useState('{}');
  const [pluginCommandResult, setPluginCommandResult] = useState<string | null>(null);
  const [pluginCommandError, setPluginCommandError] = useState<string | null>(null);
  const [pluginCommandBusy, setPluginCommandBusy] = useState(false);
  const [capabilityName, setCapabilityName] = useState('');
  const [capabilityArgs, setCapabilityArgs] = useState('{}');
  const [capabilityProvider, setCapabilityProvider] = useState('');
  const [capabilityResult, setCapabilityResult] = useState<string | null>(null);
  const [capabilityError, setCapabilityError] = useState<string | null>(null);
  const [capabilityBusy, setCapabilityBusy] = useState(false);

  const wsBase = useMemo(
    () => (apiBaseOverride || API_BASE).replace(/^http/, 'ws'),
    [apiBaseOverride]
  );
  const wsUrl = useMemo(() => {
    const token = authToken ? `?token=${encodeURIComponent(authToken)}` : '';
    return `${wsBase}/ws/events${token}`;
  }, [authToken, wsBase]);

  useEffect(() => {
    if (!pluginCommandId && registry.nodes.length) {
      setPluginCommandId(registry.nodes[0].id);
    }
  }, [pluginCommandId, registry.nodes]);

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
          updated: new Date().toISOString(),
          execution_mode: incoming.execution_mode || '-',
          approvals: incoming.approvals || '-',
          preferred_role: incoming.preferred_role || '-',
          domain: incoming.domain || '-'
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
    execution_mode: task.execution_mode || '-',
    approvals: task.approvals || '-',
    preferred_role: task.preferred_role || '-',
    domain: task.domain || '-',
  }));
  const taskRowPadding = taskDensity === 'compact' ? 'px-4 py-2' : 'px-6 py-4';
  const taskHeaderPadding = taskDensity === 'compact' ? 'px-4 py-3' : 'px-6 py-4';
  const taskRowText = taskDensity === 'compact' ? 'text-xs' : 'text-sm';
  const taskSubText = taskDensity === 'compact' ? 'text-[10px]' : 'text-xs';
  const viewedTasks = useMemo(() => {
    if (taskView === 'mine') {
      return normalizedTasks.filter(task => task.assignee?.toLowerCase() === CURRENT_USER.toLowerCase());
    }
    if (taskView === 'critical') {
      return normalizedTasks.filter(task => {
        const priority = (task.priority || '').toLowerCase();
        return priority.includes('critical') || priority.includes('high');
      });
    }
    if (taskView === 'blocked') {
      return normalizedTasks.filter(task => task.status === 'Blocked');
    }
    return normalizedTasks;
  }, [normalizedTasks, taskView]);
  const filteredTasks = useMemo(() => {
    const search = taskSearch.trim().toLowerCase();
    return viewedTasks.filter(task => {
      if (taskStatusFilter[task.status] === false) return false;
      if (!search) return true;
      return [
        task.id,
        task.title,
        task.assignee,
        task.status,
        task.priority,
        task.execution_mode,
        task.approvals,
        task.preferred_role,
        task.domain,
      ].some(value => (value || '').toLowerCase().includes(search));
    });
  }, [viewedTasks, taskSearch, taskStatusFilter]);
  const sortedTasks = useMemo(() => {
    const next = [...filteredTasks];
    const compareUpdated = (a: Task, b: Task) => (parseDateValue(b.updated) || 0) - (parseDateValue(a.updated) || 0);
    switch (taskSort) {
      case 'updated_asc':
        next.sort((a, b) => -compareUpdated(a, b));
        break;
      case 'priority_desc':
        next.sort((a, b) => priorityRank(b.priority) - priorityRank(a.priority));
        break;
      case 'priority_asc':
        next.sort((a, b) => priorityRank(a.priority) - priorityRank(b.priority));
        break;
      case 'status':
        next.sort((a, b) => statusSortRank(a.status) - statusSortRank(b.status));
        break;
      case 'assignee':
        next.sort((a, b) => (a.assignee || '').localeCompare(b.assignee || ''));
        break;
      case 'id':
        next.sort((a, b) => a.id.localeCompare(b.id));
        break;
      default:
        next.sort(compareUpdated);
        break;
    }
    return next;
  }, [filteredTasks, taskSort]);
  const allActiveTasks = normalizedTasks.filter(task => task.status !== 'Done');
  const activeTasks = sortedTasks.filter(task => task.status !== 'Done');
  const completedTasks = sortedTasks.filter(task => task.status === 'Done');
  const queuedSlaBreaches = normalizedTasks.filter(task => {
    if (task.status !== 'Queued') return false;
    const minutes = minutesSince(task.updated);
    if (minutes === null) return false;
    return minutes >= TASK_SLA_HOURS * 60;
  });
  const pinnedTasks = useMemo(
    () => normalizedTasks.filter(task => pinnedTaskIds.includes(task.id)),
    [normalizedTasks, pinnedTaskIds]
  );
  const selectedTaskList = useMemo(
    () => activeTasks.filter(task => selectedTaskIds[task.id]),
    [activeTasks, selectedTaskIds]
  );
  const allActiveSelected = activeTasks.length > 0 && activeTasks.every(task => selectedTaskIds[task.id]);
  const selectedTask = useMemo(
    () => (selectedTaskId ? normalizedTasks.find(task => task.id === selectedTaskId) ?? null : null),
    [normalizedTasks, selectedTaskId]
  );
  useEffect(() => {
    if (!selectedTask) {
      setTaskEditDraft({
        title: '',
        status: '',
        priority: '',
        assignee: '',
        depends_on: '',
        execution_mode: '',
        approvals: '',
        preferred_role: '',
        domain: '',
      });
      setDependencyInput('');
      setDependencyHighlight(0);
      setDependencyInputFocused(false);
      setTaskUpdateError(null);
      return;
    }

    setTaskEditDraft({
      title: selectedTask.title || '',
      status: selectedTask.status || '',
      priority: selectedTask.priority || '',
      assignee: selectedTask.assignee === '-' ? '' : (selectedTask.assignee || ''),
      depends_on: selectedTask.depends_on === '-' ? '' : (selectedTask.depends_on || ''),
      execution_mode: selectedTask.execution_mode || '',
      approvals: selectedTask.approvals || '',
      preferred_role: selectedTask.preferred_role || '',
      domain: selectedTask.domain || '',
    });
    setDependencyInput('');
    setDependencyHighlight(0);
    setDependencyInputFocused(false);
    setTaskUpdateError(null);
  }, [selectedTask]);
  const dependencyValidation = useMemo(() => {
    if (!selectedTask) return null;
    const raw = taskEditDraft.depends_on.trim();
    const fallback = selectedTask.depends_on && selectedTask.depends_on !== '-' ? selectedTask.depends_on : '';
    const source = raw || fallback;
    if (!source) {
      return { ids: [], missing: [], blocked: [], duplicates: [], self: [] };
    }
    const tokens = source
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean);
    const normalized = tokens.map((value) => value.toUpperCase());
    const seen = new Set<string>();
    const duplicates = new Set<string>();
    const missing = new Set<string>();
    const selfDeps = new Set<string>();
    const blocked: Array<{ id: string; status: string }> = [];
    const statusById = new Map(
      normalizedTasks.map((task) => [task.id.toUpperCase(), task.status])
    );
    const idByUpper = new Map(
      normalizedTasks.map((task) => [task.id.toUpperCase(), task.id])
    );

    normalized.forEach((depId) => {
      if (seen.has(depId)) {
        duplicates.add(depId);
      }
      seen.add(depId);
      const canonicalId = idByUpper.get(depId) || depId;
      if (canonicalId === selectedTask.id) {
        selfDeps.add(canonicalId);
      }
      const status = statusById.get(depId);
      if (!status) {
        missing.add(canonicalId);
        return;
      }
      if (status !== 'Done') {
        blocked.push({ id: canonicalId, status });
      }
    });

    return {
      ids: normalized,
      missing: Array.from(missing),
      blocked,
      duplicates: Array.from(duplicates),
      self: Array.from(selfDeps),
    };
  }, [normalizedTasks, selectedTask, taskEditDraft.depends_on]);
  const dependencyIssueSummary = useMemo(() => {
    if (!dependencyValidation) return '';
    const parts: string[] = [];
    if (dependencyValidation.self.length > 0) {
      parts.push(`Self: ${dependencyValidation.self.join(', ')}`);
    }
    if (dependencyValidation.duplicates.length > 0) {
      parts.push(`Duplicate: ${dependencyValidation.duplicates.join(', ')}`);
    }
    if (dependencyValidation.missing.length > 0) {
      parts.push(`Missing: ${dependencyValidation.missing.join(', ')}`);
    }
    if (dependencyValidation.blocked.length > 0) {
      parts.push(
        `Blocked: ${dependencyValidation.blocked.map((item) => `${item.id} (${item.status})`).join(', ')}`
      );
    }
    return parts.join(' | ');
  }, [dependencyValidation]);
  const parseDepends = useCallback((value: string) => (
    value
      .split(',')
      .map((entry) => entry.trim())
      .filter(Boolean)
  ), []);
  const dependencyList = useMemo(
    () => parseDepends(taskEditDraft.depends_on),
    [parseDepends, taskEditDraft.depends_on]
  );
  const dependencySuggestions = useMemo(() => {
    if (!selectedTask) return [];
    const query = dependencyInput.trim().toUpperCase();
    const existing = new Set(dependencyList.map((id) => id.toUpperCase()));
    return normalizedTasks
      .map((task) => task.id)
      .filter((id) => id !== selectedTask.id)
      .filter((id) => !existing.has(id.toUpperCase()))
      .filter((id) => (query ? id.toUpperCase().includes(query) : true))
      .sort((a, b) => a.localeCompare(b));
  }, [normalizedTasks, selectedTask, dependencyInput, dependencyList]);
  useEffect(() => {
    if (dependencyHighlight >= dependencySuggestions.length) {
      setDependencyHighlight(0);
    }
  }, [dependencyHighlight, dependencySuggestions.length]);
  const addDependencies = useCallback((depIds: string[]) => {
    const cleaned = depIds.map((dep) => dep.trim()).filter(Boolean);
    if (cleaned.length === 0) return;
    setTaskEditDraft((prev) => {
      const entries = parseDepends(prev.depends_on);
      const existing = new Set(entries.map((entry) => entry.toUpperCase()));
      const next = [...entries];
      cleaned.forEach((dep) => {
        const upper = dep.toUpperCase();
        if (!existing.has(upper)) {
          existing.add(upper);
          next.push(dep);
        }
      });
      return { ...prev, depends_on: next.join(', ') };
    });
    setDependencyInput('');
    setDependencyHighlight(0);
  }, [parseDepends]);
  const addDependency = useCallback((depId: string) => {
    addDependencies([depId]);
  }, [addDependencies]);
  const removeDependency = useCallback((depId: string) => {
    setTaskEditDraft((prev) => {
      const entries = parseDepends(prev.depends_on).filter(
        (entry) => entry.toUpperCase() !== depId.toUpperCase()
      );
      return { ...prev, depends_on: entries.join(', ') };
    });
  }, [parseDepends]);
  const taskStatusCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    TASK_STATUS_OPTIONS.forEach(status => {
      counts[status] = 0;
    });
    filteredTasks.forEach(task => {
      counts[task.status] = (counts[task.status] || 0) + 1;
    });
    return counts;
  }, [filteredTasks]);
  const filteredEvents = useMemo(() => events.filter(event => eventFilter[categorizeEvent(event)]), [events, eventFilter]);
  const consoleBaseEvents = useMemo(
    () => (consolePaused ? consoleSnapshot : filteredEvents),
    [consolePaused, consoleSnapshot, filteredEvents]
  );
  const consoleFilteredEvents = useMemo(() => {
    const search = consoleSearch.trim().toLowerCase();
    const now = Date.now();
    const rangeMs =
      consoleRange === '15m'
        ? 15 * 60 * 1000
        : consoleRange === '1h'
          ? 60 * 60 * 1000
          : consoleRange === '24h'
            ? 24 * 60 * 60 * 1000
            : null;
    return consoleBaseEvents.filter(event => {
      const timeMs = resolveEventTimeMs(event);
      if (consoleClearedAt && timeMs < consoleClearedAt) return false;
      if (rangeMs !== null && now - timeMs > rangeMs) return false;
      if (!search) return true;
      const haystack = `${event.type} ${event.message} ${event.traceId ?? ''}`.toLowerCase();
      return haystack.includes(search);
    });
  }, [consoleBaseEvents, consoleSearch, consoleRange, consoleClearedAt]);
  const consoleDisplayEvents = useMemo(() => {
    if (!consoleGrouped) {
      return consoleFilteredEvents.map(event => ({
        event,
        count: 1,
        timeMs: resolveEventTimeMs(event),
      }));
    }
    const grouped = new Map<string, { event: Event; count: number; timeMs: number }>();
    consoleFilteredEvents.forEach(event => {
      const key = `${event.type}::${event.message}`;
      const timeMs = resolveEventTimeMs(event);
      const existing = grouped.get(key);
      if (!existing) {
        grouped.set(key, { event, count: 1, timeMs });
      } else {
        existing.count += 1;
        if (timeMs > existing.timeMs) {
          existing.timeMs = timeMs;
          existing.event = event;
        }
      }
    });
    return Array.from(grouped.values()).sort((a, b) => b.timeMs - a.timeMs);
  }, [consoleFilteredEvents, consoleGrouped]);
  const newEventsWhilePaused = useMemo(() => {
    if (!consolePaused || !consolePausedAt) return 0;
    return filteredEvents.filter(event => resolveEventTimeMs(event) > consolePausedAt).length;
  }, [consolePaused, consolePausedAt, filteredEvents]);
  const sessionTimeline = useMemo(() => events.filter(event => categorizeEvent(event) === 'system').slice(0, 50), [events]);
  const heatlineBuckets = useMemo(() => {
    const buckets = Array.from({ length: HEATLINE_BUCKETS }, () => 0);
    const now = Date.now();
    const windowMs = 60 * 60 * 1000;
    const bucketSize = windowMs / HEATLINE_BUCKETS;
    events.forEach(event => {
      const timeMs = event.timeMs ?? now;
      const delta = now - timeMs;
      if (delta < 0 || delta > windowMs) return;
      const idx = Math.min(HEATLINE_BUCKETS - 1, Math.floor((windowMs - delta - 1) / bucketSize));
      buckets[idx] += 1;
    });
    return buckets;
  }, [events]);
  const errorBudget = useMemo(() => {
    const cutoff = Date.now() - 15 * 60 * 1000;
    const recent = apiCallLog.filter(entry => entry.time >= cutoff);
    const failed = recent.filter(entry => !entry.ok).length;
    return { total: recent.length, failed };
  }, [apiCallLog]);
  const totalBatchRequests = useMemo(() => {
    return batches.reduce((sum, batch) => sum + (batch.request_counts?.total || 0), 0);
  }, [batches]);
  const envConfigured = Boolean(config?.openai_model);
  const hubOnline = hubHealthStatus !== null && hubHealthStatus >= 200 && hubHealthStatus < 300;
  const onboardingSteps = [
    { id: 'env', label: 'Config loaded', done: envConfigured },
    { id: 'hub', label: 'Hub reachable', done: hubOnline },
    { id: 'ws', label: 'Live updates connected', done: wsConnected },
  ];
  const onboardingComplete = onboardingSteps.every(step => step.done);
  const healthTrend =
    health?.status === 'healthy'
      ? 'Stable'
      : health?.status === 'warning'
        ? 'Warning'
        : health?.status === 'critical'
          ? 'Alert'
          : '---';
  const imitationStateLabel =
    imitationStatus?.recording === true
      ? 'RECORDING'
      : imitationStatus?.recording === false
        ? 'IDLE'
        : 'UNKNOWN';
  const imitationStateClass =
    imitationStatus?.recording === true
      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
      : imitationStatus?.recording === false
        ? 'bg-slate-700 text-slate-300 border-slate-600'
        : 'bg-amber-500/10 text-amber-400 border-amber-500/20';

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
  const formatPercent = (value?: number | null): string => {
    if (value === null || value === undefined) return '—';
    return `${value}%`;
  };
  const formatList = (value?: string[] | string | null): string => {
    if (!value) return '—';
    return Array.isArray(value) ? value.join(', ') : String(value);
  };

  const controlLinks = [
    {
      id: 'mission-control',
      label: 'Mission Control',
      description: 'Primary AAS command dashboard',
      url: API_BASE,
      status: formatMaybe(health?.status),
    },
    {
      id: 'merlin',
      label: 'Merlin',
      description: 'Planning, research, and assistance',
      url: resolveControlUrl(MERLIN_UI_URL, '/merlin'),
      status: formatMaybe(merlinStatus?.status ?? merlinStatus?.state),
    },
    {
      id: 'fortress',
      label: 'Fortress',
      description: 'Home-link sector and automation',
      url: resolveControlUrl(FORTRESS_URL, '/fortress'),
      status: formatMaybe(homeGatewayHealth?.status),
    },
    {
      id: 'hive',
      label: 'Hive',
      description: 'Coordinator layer and swarm registry',
      url: resolveControlUrl(HIVE_URL, '/hive'),
      status: formatMaybe(maelstromStatus?.sync_state ?? maelstromStatus?.sync),
    },
    {
      id: 'swarm',
      label: 'Swarm',
      description: 'Distributed agents and task mesh',
      url: resolveControlUrl(SWARM_URL, '/swarm'),
      status: formatMaybe(maelstromStatus?.zone ?? maelstromStatus?.zone_world),
    },
    {
      id: 'plugins',
      label: 'Plugins',
      description: 'Plugin catalog and runtime controls',
      url: resolveControlUrl(PLUGIN_UI_URL, '/plugins'),
      status: 'catalog ready',
    },
  ];

  const registryCapabilityEntries = useMemo(() => {
    return Object.entries(registry.capabilities)
      .map(([name, providers]) => ({
        name,
        providers: (providers || []).map((provider) => provider.plugin || 'unknown').filter(Boolean),
      }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [registry.capabilities]);

  const capabilityProviderEntries = useMemo(() => {
    return Object.entries(registry.providerMap || {})
      .map(([name, providers]) => ({
        name,
        providers: (providers || []).map((provider) => ({
          id: provider.id || 'unknown',
          type: provider.type || 'plugin_local',
          display_name: provider.display_name || provider.id || 'unknown',
          source: provider.source,
          hive: provider.hive,
          module_id: provider.module_id,
        })),
      }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [registry.providerMap]);

  const projectShellEntries = useMemo(() => {
    const modules = health?.metrics?.hives?.modules || [];
    return modules
      .map((module) => {
        const healthData = (module?.health && typeof module.health === 'object')
          ? module.health as Record<string, unknown>
          : {};
        const projectsRaw = healthData.projects;
        const projects = Array.isArray(projectsRaw) ? projectsRaw : [];
        const projectCount = typeof healthData.project_count === 'number'
          ? healthData.project_count
          : projects.length;
        const hasProjectCaps = (module?.capabilities || []).some((cap) => cap.endsWith('.projects.list'));
        const hasProjects = projectCount > 0 || projects.length > 0;
        if (!hasProjectCaps && !hasProjects) {
          return null;
        }
        return {
          module_id: module?.module_id || 'unknown',
          display_name: module?.display_name || module?.module_id || 'Unknown module',
          root: typeof healthData.root === 'string' ? healthData.root : null,
          project_count: projectCount,
          projects,
          verification_ok: module?.verification?.ok,
        };
      })
      .filter(Boolean) as Array<{
        module_id: string;
        display_name: string;
        root: string | null;
        project_count: number;
        projects: Array<Record<string, unknown>>;
        verification_ok?: boolean | null;
      }>;
  }, [health]);

  const phase2Stats = useMemo(() => {
    if (!phase2Telemetry) return [];
    return Object.entries(phase2Telemetry)
      .map(([name, data]) => ({
        name,
        events_total: data.events_total ?? 0,
        errors_total: data.errors_total ?? 0,
        success_rate: data.success_rate ?? 0,
        last_event_at: data.last_event_at ?? null,
        custom_metrics: data.custom_metrics ?? {}
      }))
      .sort((a, b) => (b.events_total || 0) - (a.events_total || 0));
  }, [phase2Telemetry]);

  const setDataError = useCallback((key: string, error: string | null) => {
    setDataErrors(prev => {
      const next = { ...prev };
      if (error) {
        next[key] = error;
      } else {
        delete next[key];
      }
      return next;
    });
  }, []);

  const bumpPanelUpdated = useCallback((key: 'tasks' | 'agents' | 'batch' | 'github' | 'health') => {
    setPanelUpdatedAt(prev => ({ ...prev, [key]: Date.now() }));
  }, []);

  const recordApiCall = useCallback((ok: boolean) => {
    setApiCallLog(prev => {
      const next = [...prev, { time: Date.now(), ok }];
      return next.slice(-200);
    });
  }, []);

  const applyEventPreset = useCallback((preset: EventPreset) => {
    setEventFilter(prev => preset.categories ?? prev);
  }, []);

  const refreshTasksOnly = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      const res = await fetch(`${API_BASE}/guild/tasks`, { signal: controller.signal });
      if (!res.ok) {
        recordApiCall(false);
        throw new Error(`Tasks ${res.status}`);
      }
      recordApiCall(true);
      const data = await res.json();
      setTasks(data.tasks || []);
      bumpPanelUpdated('tasks');
      setDataError('tasks', null);
    } catch (err) {
      recordApiCall(false);
      setDataError('tasks', getErrorMessage(err));
    } finally {
      clearTimeout(timeout);
    }
  }, [recordApiCall, setDataError, bumpPanelUpdated]);

  const refreshAgentsOnly = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      const res = await fetch(`${API_BASE}/agents`, { signal: controller.signal });
      if (!res.ok) {
        recordApiCall(false);
        throw new Error(`Agents ${res.status}`);
      }
      recordApiCall(true);
      const data = await res.json();
      setAgents(data || []);
      bumpPanelUpdated('agents');
      setDataError('agents', null);
    } catch (err) {
      recordApiCall(false);
      setDataError('agents', getErrorMessage(err));
    } finally {
      clearTimeout(timeout);
    }
  }, [recordApiCall, setDataError, bumpPanelUpdated]);

  const refreshGithubOnly = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      const res = await fetch(`${API_BASE}/github/jobs?limit=50`, { signal: controller.signal });
      if (!res.ok) {
        recordApiCall(false);
        throw new Error(`GitHub jobs ${res.status}`);
      }
      recordApiCall(true);
      const data = await res.json();
      setGithubJobs(data.jobs || []);
      bumpPanelUpdated('github');
      setDataError('github', null);
    } catch (err) {
      recordApiCall(false);
      setDataError('github', getErrorMessage(err));
    } finally {
      clearTimeout(timeout);
    }
  }, [recordApiCall, setDataError, bumpPanelUpdated]);

  const refreshBatchOnly = useCallback(async () => {
    try {
      const res = await fetchWithTimeout(`${API_BASE}/batch/status`);
      if (!res.ok) {
        recordApiCall(false);
        throw new Error(`Batch status ${res.status}`);
      }
      recordApiCall(true);
      const batchData = await res.json();
      setBatches(batchData.active_batches || []);
      setBatchStats({
        total: (batchData.active_batches || []).length,
        configured: batchData.configured || false,
        cost_savings: batchData.cost_savings || '0%',
      });
      if (batchData.auto_monitor_enabled !== undefined) {
        setAutoMonitorEnabled(batchData.auto_monitor_enabled);
      }
      bumpPanelUpdated('batch');
      setDataError('batch', null);
    } catch (err) {
      recordApiCall(false);
      setDataError('batch', getErrorMessage(err));
    }
  }, [recordApiCall, setDataError, bumpPanelUpdated]);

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
        fetchJson<MerlinStatus>(`${API_BASE}/merlin/status`),
        fetchJson<MerlinSeedStatus>(`${API_BASE}/merlin/seed/status`),
        fetchJson<MaelstromStatus>(`${API_BASE}/maelstrom/status`),
        fetchJson<MaelstromScriptsResponse>(`${API_BASE}/maelstrom/scripts`),
        fetchJson<MaelstromMacrosResponse>(`${API_BASE}/maelstrom/macros`),
        fetchJson<MaelstromSettingsResponse>(`${API_BASE}/maelstrom/settings`),
        fetchJson<MaelstromTelemetryResponse>(`${API_BASE}/maelstrom/telemetry`),
        fetchJson<MaelstromBotsResponse>(`${API_BASE}/maelstrom/bots`),
        fetchJson<MaelstromOverlayResponse>(`${API_BASE}/maelstrom/overlay`)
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

  const fetchImitationStatus = useCallback(async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    setImitationLoading(true);
    setImitationError(null);
    try {
      const res = await fetch(`${API_BASE}/game_automation/imitation/status`, {
        signal: controller.signal
      });
      if (!res.ok) {
        throw new Error(`Imitation status ${res.status}`);
      }
      const data = (await res.json()) as ImitationStatusResponse;
      setImitationStatus(normalizeImitationStatus(data));
      setImitationUpdatedAt(Date.now());
      if (data?.success === false) {
        setImitationError(data.error || data.message || 'Imitation status failed');
      }
    } catch (err) {
      setImitationError(getErrorMessage(err));
    } finally {
      clearTimeout(timeout);
      setImitationLoading(false);
    }
  }, []);

  const startImitationCapture = useCallback(async () => {
    if (imitationBusy) return;
    setImitationBusy(true);
    setImitationError(null);
    const payload: Record<string, unknown> = {};
    const intervalMs = Number.parseInt(imitationIntervalMs, 10);
    if (Number.isFinite(intervalMs) && intervalMs > 0) {
      payload.interval_ms = intervalMs;
    }
    const fps = Number.parseInt(imitationFps, 10);
    if (Number.isFinite(fps) && fps > 0) {
      payload.fps = fps;
    }
    if (imitationSessionName.trim()) {
      payload.session_name = imitationSessionName.trim();
    }
    if (imitationProfile.trim()) {
      payload.profile = imitationProfile.trim();
    }
    if (imitationConfigPath.trim()) {
      payload.config_path = imitationConfigPath.trim();
    }
    try {
      const res = await fetch(`${API_BASE}/game_automation/imitation/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        throw new Error(`Imitation start ${res.status}`);
      }
      const data = (await res.json()) as ImitationStatusResponse;
      setImitationStatus(normalizeImitationStatus(data));
      setImitationUpdatedAt(Date.now());
      if (data?.success === false) {
        const message = data.error || data.message || 'Imitation start failed';
        setImitationError(message);
        setToast({ message, color: 'bg-rose-600' });
      } else {
        setToast({ message: 'Imitation capture started', color: 'bg-emerald-600' });
      }
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      const message = `Imitation start failed: ${getErrorMessage(err)}`;
      setImitationError(message);
      setToast({ message, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setImitationBusy(false);
    }
  }, [
    imitationBusy,
    imitationIntervalMs,
    imitationFps,
    imitationSessionName,
    imitationProfile,
    imitationConfigPath,
  ]);

  const stopImitationCapture = useCallback(async () => {
    if (imitationBusy) return;
    setImitationBusy(true);
    setImitationError(null);
    try {
      const res = await fetch(`${API_BASE}/game_automation/imitation/stop`, {
        method: 'POST',
      });
      if (!res.ok) {
        throw new Error(`Imitation stop ${res.status}`);
      }
      const data = (await res.json()) as ImitationStatusResponse;
      setImitationStatus(normalizeImitationStatus(data));
      setImitationUpdatedAt(Date.now());
      if (data?.success === false) {
        const message = data.error || data.message || 'Imitation stop failed';
        setImitationError(message);
        setToast({ message, color: 'bg-rose-600' });
      } else {
        setToast({ message: 'Imitation capture stopped', color: 'bg-emerald-600' });
      }
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      const message = `Imitation stop failed: ${getErrorMessage(err)}`;
      setImitationError(message);
      setToast({ message, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setImitationBusy(false);
    }
  }, [imitationBusy]);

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
      setApiBaseOverride(config.api_base_url ?? null);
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
        setApiBaseOverride(saved.api_base_url);
      } else {
        window.localStorage.removeItem(API_BASE_STORAGE_KEY);
        setApiBaseOverride(null);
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

  const registerSwarmClient = useCallback(async () => {
    let nodeId = '';
    try {
      nodeId = window.localStorage.getItem(SWARM_NODE_STORAGE_KEY) || '';
    } catch {
      nodeId = '';
    }
    if (!nodeId) {
      try {
        nodeId = typeof crypto !== 'undefined' && 'randomUUID' in crypto
          ? crypto.randomUUID()
          : `client-${Date.now()}`;
      } catch {
        nodeId = `client-${Date.now()}`;
      }
      try {
        window.localStorage.setItem(SWARM_NODE_STORAGE_KEY, nodeId);
      } catch {
        // ignore storage errors
      }
    }
    const payload = {
      node_id: `ui:${nodeId}`,
      node_type: isDesktop ? 'edge_gateway' : 'external_system',
      capabilities: ['mission_control.ui'],
      metadata: {
        client: isDesktop ? 'mission_control_desktop' : 'mission_control_web',
        platform: navigator?.platform,
        user_agent: navigator?.userAgent,
        api_base: API_BASE,
      },
    };
    try {
      await fetch(`${API_BASE}/swarm/nodes/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
    } catch {
      // ignore registration errors
    }
    return payload.node_id;
  }, [isDesktop]);

  const invokeCapabilityAction = useCallback(async (
    capability: string,
    provider?: string,
    args?: Record<string, unknown>
  ) => {
    const payload = {
      capability,
      provider,
      args: args || {},
    };
    const res = await fetch(`${API_BASE}/capabilities/invoke`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error(`Capability ${res.status}`);
    }
    const data = await res.json();
    return data.result ?? data;
  }, []);

  const pingSwarmNode = useCallback(async (nodeId: string) => {
    const res = await fetch(`${API_BASE}/swarm/nodes/heartbeat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ node_id: nodeId }),
    });
    if (!res.ok) {
      throw new Error(`Swarm heartbeat ${res.status}`);
    }
  }, []);

  const getSwarmNodeActions = useCallback((node: SwarmNodeStatus) => {
    const actions: Array<{
      id: string;
      label: string;
      type: 'capability' | 'ping';
      capability?: string;
      provider?: string;
      args?: Record<string, unknown>;
    }> = [];
    const nodeId = node.node_id || '';
    const moduleId = nodeId.startsWith('module:') ? nodeId.split(':')[1] : null;
    const caps = new Set(node.capabilities || []);
    const prefixMap: Record<string, string> = {
      'hub-core': 'core',
      'core': 'core',
      'merlin': 'merlin',
      'maelstrom': 'maelstrom',
      'local-agent': 'local_agent',
      'local_agent': 'local_agent',
      'myfortress': 'myfortress',
      'android': 'android_app',
      'android_app': 'android_app',
      'guild': 'guild',
      'workbench': 'workbench',
      'library': 'library',
    };
    const prefix = moduleId ? (prefixMap[moduleId] || moduleId.replace('-', '_')) : null;
    const provider = moduleId || undefined;

    if (caps.size > 0 && prefix) {
      const statusCapabilityMap: Record<string, string> = {
        core: 'core.status',
        merlin: 'merlin.status',
        maelstrom: 'maelstrom.status',
        local_agent: 'local_agent.status',
        myfortress: 'myfortress.health',
        android_app: 'android_app.status',
        guild: 'guild.kernel.health',
        workbench: 'workbench.status',
        library: 'library.status',
      };
      const statusCap = statusCapabilityMap[prefix];
      if (statusCap && caps.has(statusCap)) {
        actions.push({ id: 'status', label: 'Status', type: 'capability', capability: statusCap, provider });
      }
      const startCap = `${prefix}.start`;
      const stopCap = `${prefix}.stop`;
      const restartCap = `${prefix}.restart`;
      if (caps.has(startCap)) {
        actions.push({ id: 'start', label: 'Start', type: 'capability', capability: startCap, provider });
      }
      if (caps.has(stopCap)) {
        actions.push({ id: 'stop', label: 'Stop', type: 'capability', capability: stopCap, provider });
      }
      if (caps.has(restartCap)) {
        actions.push({ id: 'restart', label: 'Restart', type: 'capability', capability: restartCap, provider });
      }
      if (caps.has('core.repairs')) {
        actions.push({ id: 'repair', label: 'Repair', type: 'capability', capability: 'core.repairs', provider });
      }
    }

    actions.push({ id: 'ping', label: 'Ping', type: 'ping' });
    return actions;
  }, []);

  const handleSwarmAction = useCallback(async (
    node: SwarmNodeStatus,
    action: { id: string; label: string; type: 'capability' | 'ping'; capability?: string; provider?: string }
  ) => {
    if (!node.node_id) return;
    const busyKey = `${node.node_id}:${action.id}`;
    if (swarmActionBusyId) return;
    setSwarmActionBusyId(busyKey);
    try {
      if (action.type === 'ping') {
        await pingSwarmNode(node.node_id);
        setToast({ message: `Pinged ${node.node_id}`, color: 'bg-emerald-600' });
        setTimeout(() => setToast(null), 1500);
      } else if (action.capability) {
        await invokeCapabilityAction(action.capability, action.provider);
        setToast({ message: `${action.label} sent to ${node.node_id}`, color: 'bg-emerald-600' });
        setTimeout(() => setToast(null), 1800);
      }
    } catch (err) {
      setToast({ message: `Swarm action failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setSwarmActionBusyId(null);
    }
  }, [invokeCapabilityAction, pingSwarmNode, swarmActionBusyId]);

  useEffect(() => {
    let intervalId: number | null = null;
    let nodeId: string | null = null;
    const startHeartbeat = async () => {
      nodeId = await registerSwarmClient();
      if (!nodeId) return;
      intervalId = window.setInterval(() => {
        fetch(`${API_BASE}/swarm/nodes/heartbeat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            node_id: nodeId,
            metadata: {
              client: isDesktop ? 'mission_control_desktop' : 'mission_control_web',
              api_base: API_BASE,
            },
          }),
        }).catch(() => {
          // ignore heartbeat errors
        });
      }, 30000);
    };
    startHeartbeat();
    return () => {
      if (intervalId !== null) {
        window.clearInterval(intervalId);
      }
    };
  }, [isDesktop, registerSwarmClient]);

  const scheduleConnectivityRetry = useCallback((delaySec: number) => {
    const safeDelay = Math.max(1, Math.round(delaySec));
    setConnectivityRetryAt(Date.now() + safeDelay * 1000);
    setConnectivityCountdown(`${safeDelay}s`);
  }, []);

  const cancelConnectivityRetry = useCallback(() => {
    setConnectivityRetryAt(null);
    setConnectivityCountdown(null);
  }, []);

  const runDiagnostics = useCallback(async () => {
    setDiagnosticsRunning(true);
    const errors: string[] = [];
    let healthStatus: number | null = null;
    let configStatus: number | null = null;
    let healthMs: number | null = null;
    let configMs: number | null = null;
    let wsMs: number | null = null;
    let wsStatus: DiagnosticsResult['wsStatus'] = 'timeout';

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
    try {
      const start = performance.now();
      const res = await fetch(`${API_BASE}/health`, { signal: controller.signal });
      healthMs = Math.round(performance.now() - start);
      healthStatus = res.status;
      if (!res.ok) errors.push(`Health check failed: ${res.status}`);
    } catch (err) {
      errors.push(`Health check error: ${getErrorMessage(err)}`);
    }

    try {
      const start = performance.now();
      const res = await fetch(`${API_BASE}/config/all`, { signal: controller.signal });
      configMs = Math.round(performance.now() - start);
      configStatus = res.status;
      if (!res.ok) errors.push(`Config check failed: ${res.status}`);
    } catch (err) {
      errors.push(`Config check error: ${getErrorMessage(err)}`);
    } finally {
      clearTimeout(timeout);
    }

    try {
      wsStatus = await new Promise<DiagnosticsResult['wsStatus']>((resolve) => {
        const started = performance.now();
        const socket = new WebSocket(wsUrl);
        const timer = window.setTimeout(() => {
          socket.close();
          resolve('timeout');
        }, 4000);
        socket.onopen = () => {
          wsMs = Math.round(performance.now() - started);
          window.clearTimeout(timer);
          socket.close();
          resolve('ok');
        };
        socket.onerror = () => {
          window.clearTimeout(timer);
          resolve('error');
        };
      });
      if (wsStatus !== 'ok') {
        errors.push(`WebSocket check: ${wsStatus}`);
      }
    } catch (err) {
      errors.push(`WebSocket check error: ${getErrorMessage(err)}`);
      wsStatus = 'error';
    }

    const updatedAt = new Date().toLocaleString();
    const nextReport = [
      `AAS Connection Diagnostics`,
      `Timestamp: ${updatedAt}`,
      `API Base: ${API_BASE}`,
      `Health: ${healthStatus ?? '—'} (${healthMs ?? '—'} ms)`,
      `Config: ${configStatus ?? '—'} (${configMs ?? '—'} ms)`,
      `WebSocket: ${wsStatus} (${wsMs ?? '—'} ms)`,
      `WS Connected: ${wsConnected ? 'yes' : 'no'}`,
      `Last Refresh: ${lastRefreshFull ?? '—'}`,
      errors.length ? `Errors: ${errors.join(' | ')}` : 'Errors: none',
    ].join('\n');

    setDiagnostics({
      healthStatus,
      configStatus,
      healthMs,
      configMs,
      wsMs,
      wsStatus,
      errors,
      updatedAt,
    });
    setDiagnosticsReport(nextReport);
    setDiagnosticsRunning(false);
  }, [lastRefreshFull, wsConnected, wsUrl]);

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

  const markRefreshToastPending = useCallback((pending: boolean) => {
    refreshToastPendingRef.current = pending;
    setRefreshToastPending(pending);
  }, []);

  const attemptApiRecovery = useCallback(async (reason: string) => {
    if (apiRecoveryAttemptedRef.current || typeof window === 'undefined') return;
    const currentBase = normalizeApiBase(apiBaseOverride || API_BASE);
    const shouldProbe = currentBase.startsWith('http://127.0.0.1')
      || currentBase.startsWith('http://localhost');
    if (!shouldProbe) return;
    apiRecoveryAttemptedRef.current = true;
    const found = await discoverApiBase(currentBase);
    if (!found) {
      apiRecoveryAttemptedRef.current = false;
      return;
    }
    const normalized = normalizeApiBase(found);
    if (normalized === currentBase) {
      apiRecoveryAttemptedRef.current = false;
      return;
    }
    try {
      window.localStorage.setItem(API_BASE_STORAGE_KEY, normalized);
    } catch {
      // ignore storage errors
    }
    setApiBaseOverride(normalized);
    setToast({ message: `API base recovered (${reason}): ${normalized}`, color: 'bg-amber-600' });
    setTimeout(() => setToast(null), 3000);
    window.location.reload();
  }, [apiBaseOverride]);

  const resolveUiImageUrl = useCallback(
    (path: string) => `${API_BASE}/ui-imaging/file?path=${encodeURIComponent(path)}`,
    []
  );

  const loadUiImages = useCallback(async () => {
    try {
      setUiImageError(null);
      const uiRes = await fetchWithTimeout(`${API_BASE}/ui-imaging/list?limit=24`);
      if (!uiRes.ok) {
        throw new Error(`UI images ${uiRes.status}`);
      }
      const uiData = await uiRes.json();
      setUiImages(Array.isArray(uiData.images) ? uiData.images : []);
    } catch (err) {
      setUiImages([]);
      setUiImageError(getErrorMessage(err));
    }
  }, []);

  const fetchData = useCallback(async () => {
    const errors: Record<string, string> = {};
    let coreReachable = false;
    let healthStatus: number | null = null;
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
        const healthRes = await fetchWithTimeout(`${API_BASE}/health`);
        if (!healthRes.ok) {
          recordApiCall(false);
          throw new Error(`Health ${healthRes.status}`);
        }
        recordApiCall(true);
        const healthData = await healthRes.json();
        setHealth(healthData);
        bumpPanelUpdated('health');
        coreReachable = true;
        healthStatus = healthRes.status;
        setHubHealthStatus(healthStatus);
      } catch (err) {
        recordApiCall(false);
        recordError('health', err);
        healthStatus = null;
        setHubHealthStatus(null);
      }

      try {
        const hivesRes = await fetchWithTimeout(`${API_BASE}/hives/status`);
        if (!hivesRes.ok) {
          recordApiCall(false);
          throw new Error(`Hives ${hivesRes.status}`);
        }
        recordApiCall(true);
        const hivesData = await hivesRes.json();
        setHivesStatus(hivesData);
        coreReachable = true;
      } catch (err) {
        recordApiCall(false);
        recordError('hives', err);
        setHivesStatus(null);
      }

      try {
        const swarmRes = await fetchWithTimeout(`${API_BASE}/swarm/nodes/list`);
        if (!swarmRes.ok) {
          recordApiCall(false);
          throw new Error(`Swarm ${swarmRes.status}`);
        }
        recordApiCall(true);
        const swarmData = await swarmRes.json();
        setSwarmNodes(Array.isArray(swarmData.nodes) ? swarmData.nodes : []);
        coreReachable = true;
      } catch (err) {
        recordApiCall(false);
        recordError('swarm', err);
        setSwarmNodes([]);
      }

      try {
        const configRes = await fetchWithTimeout(`${API_BASE}/config/all`);
        if (!configRes.ok) {
          recordApiCall(false);
          throw new Error(`Config ${configRes.status}`);
        }
        recordApiCall(true);
        const configData = await configRes.json();
        setConfig(configData);
        setLmStudioUrl(configData.lm_studio_url);
        if (!merlinDefaultsRef.current) {
          setMerlinChatProvider((configData.merlin_chat_provider || 'auto').toLowerCase() as 'auto' | 'merlin' | 'lm_studio' | 'ollama');
          setMerlinChatModel(configData.merlin_chat_model || '');
          setOllamaModelPool(Array.isArray(configData.ollama_model_pool) ? configData.ollama_model_pool : []);
          setLmStudioModelPool(Array.isArray(configData.lm_studio_model_pool) ? configData.lm_studio_model_pool : []);
          merlinDefaultsRef.current = true;
        }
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
        setHubConfigStatus(configRes.status);
      } catch (err) {
        recordApiCall(false);
        recordError('config', err);
        setHubConfigStatus(null);
      }

      if (activeTab === 'control-center') {
        await refreshRegistry();
        await loadUiImages();
      }

      try {
        const tasksRes = await fetchWithTimeout(`${API_BASE}/guild/tasks`);
        if (!tasksRes.ok) {
          recordApiCall(false);
          throw new Error(`Tasks ${tasksRes.status}`);
        }
        recordApiCall(true);
        const tasksData = await tasksRes.json();
        setTasks(tasksData.tasks || []);
        bumpPanelUpdated('tasks');
        coreReachable = true;
      } catch (err) {
        recordApiCall(false);
        recordError('tasks', err);
      }

      try {
        const guildRes = await fetchWithTimeout(`${API_BASE}/guild/status`);
        if (!guildRes.ok) {
          recordApiCall(false);
          throw new Error(`Guild ${guildRes.status}`);
        }
        recordApiCall(true);
        const guildData = await guildRes.json();
        setGuildStatus(guildData);
        coreReachable = true;
      } catch (err) {
        recordApiCall(false);
        recordError('guild', err);
        setGuildStatus(null);
      }

      try {
        const agentsRes = await fetchWithTimeout(`${API_BASE}/agents`);
        if (!agentsRes.ok) {
          recordApiCall(false);
          throw new Error(`Agents ${agentsRes.status}`);
        }
        recordApiCall(true);
        const agentsData = await agentsRes.json();
        setAgents(agentsData || []);
        bumpPanelUpdated('agents');
        coreReachable = true;
      } catch (err) {
        recordApiCall(false);
        recordError('agents', err);
      }

      try {
        const gitRes = await fetchWithTimeout(`${API_BASE}/git/status`);
        if (!gitRes.ok) {
          recordApiCall(false);
          throw new Error(`Git ${gitRes.status}`);
        }
        recordApiCall(true);
        setGitStatus(await gitRes.json());
      } catch (err) {
        recordApiCall(false);
        recordError('git', err);
      }

      try {
        const jobsRes = await fetchWithTimeout(`${API_BASE}/github/jobs?limit=50`);
        if (!jobsRes.ok) {
          recordApiCall(false);
          throw new Error(`GitHub jobs ${jobsRes.status}`);
        }
        recordApiCall(true);
        const data = await jobsRes.json();
        setGithubJobs(data.jobs || []);
        bumpPanelUpdated('github');
      } catch (err) {
        recordApiCall(false);
        recordError('github', err);
      }

      try {
        const telemetryData = await fetchJson<Phase2TelemetryResponse>(`${API_BASE}/phase2/telemetry`);
        if (telemetryData?.telemetry) {
          setPhase2Telemetry(telemetryData.telemetry);
          setPhase2Error(null);
          coreReachable = true;
        } else {
          setPhase2Telemetry(null);
        }
      } catch (err) {
        recordError('phase2_telemetry', err);
        setPhase2Error(getErrorMessage(err));
      }

      try {
        const componentsData = await fetchJson<Phase2ComponentsResponse>(`${API_BASE}/phase2/components`);
        if (componentsData?.components) {
          setPhase2Components(componentsData.components);
          if (componentsData.components.length > 0) {
            setPhase2Selected(prev => prev || componentsData.components![0]);
          }
          coreReachable = true;
        }
      } catch (err) {
        recordError('phase2_components', err);
      }

      try {
        const batchRes = await fetchWithTimeout(`${API_BASE}/batch/status`);
        if (!batchRes.ok) {
          recordApiCall(false);
          throw new Error(`Batch status ${batchRes.status}`);
        }
        recordApiCall(true);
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
        bumpPanelUpdated('batch');
      } catch (err) {
        recordApiCall(false);
        recordError('batch', err);
      }

      try {
        const summaryRes = await fetchWithTimeout(`${API_BASE}/batch/summary`);
        if (!summaryRes.ok) {
          recordApiCall(false);
          throw new Error(`Batch summary ${summaryRes.status}`);
        }
        recordApiCall(true);
        setBatchSummary(await summaryRes.json());
      } catch (err) {
        recordApiCall(false);
        recordError('batchSummary', err);
      }

      try {
        const ollamaRes = await fetchWithTimeout(`${API_BASE}/llm/ollama/models`, {}, 5000);
        if (!ollamaRes.ok) {
          recordApiCall(false);
          throw new Error(`Ollama ${ollamaRes.status}`);
        }
        recordApiCall(true);
        const data = await ollamaRes.json();
        if (data.success === false) {
          throw new Error(data.error || 'Ollama unavailable');
        }
        setOllamaModels(data.models || []);
        setOllamaStatus('online');
      } catch (err) {
        recordApiCall(false);
        recordError('ollama', err);
        setOllamaStatus('offline');
      }

      try {
        const lmRes = await fetchWithTimeout(`${API_BASE}/llm/lm-studio/models`, {}, 5000);
        if (!lmRes.ok) {
          recordApiCall(false);
          throw new Error(`LM Studio ${lmRes.status}`);
        }
        recordApiCall(true);
        const data = await lmRes.json();
        if (data.success === false) {
          throw new Error(data.error || 'LM Studio unavailable');
        }
        setLmStudioModels(data.models || []);
        setLmStudioStatus('online');
      } catch (err) {
        recordApiCall(false);
        recordError('lm_studio', err);
        setLmStudioStatus('offline');
        setLmStudioModels([]);
      }

      try {
        const stabilityRes = await fetchWithTimeout(`${API_BASE}/stability/metrics`);
        if (stabilityRes.ok) {
          recordApiCall(true);
          setStabilityData(await stabilityRes.json());
        }
      } catch (err) {
        recordApiCall(false);
        recordError('stability', err);
      }
    } finally {
      hasLoadedRef.current = true;
      setIsLoading(false);
      setIsRefreshing(false);
      setDataErrors(errors);
      const now = new Date();
      setLastRefreshAt(now.toLocaleTimeString());
      setLastRefreshFull(now.toLocaleString());
      setLastRefreshTimestamp(now.getTime());
      setShowLastRefresh(true);
      setTimeout(() => setShowLastRefresh(false), 8000);
      setRefreshTick((tick) => tick + 1);
      const shouldToast = refreshToastPendingRef.current;
      if (healthStatus !== null && healthStatus >= 200 && healthStatus < 300) {
        setApiPulse('ok');
        setTimeout(() => setApiPulse(null), 1200);
      }
      setRefreshCheckPulse(true);
      setTimeout(() => setRefreshCheckPulse(false), 1200);
      if (shouldToast) {
        if (coreReachable) {
          const prefs = notifyPrefsRef.current;
          void notifyDesktopRefresh({
            isDesktop,
            allowDesktop: prefs.desktop,
            allowHaptic: prefs.haptic,
          });
        }
        setToast({ message: 'Refresh complete', color: 'bg-emerald-600' });
        setTimeout(() => setToast(null), 1500);
        markRefreshToastPending(false);
      }

      if (!coreReachable) {
        const coreError = errors.health || errors.config || errors.tasks || errors.agents;
        setApiError(coreError ? `API unreachable: ${coreError}` : 'API unreachable');
        void attemptApiRecovery(coreError || 'core unreachable');
      }
    }
  }, [activeTab, attemptApiRecovery, bumpPanelUpdated, isDesktop, loadUiImages, markRefreshToastPending, recordApiCall, refreshRegistry]);

  const copyCommand = useCallback(async (label: string, command: string) => {
    try {
      await navigator.clipboard.writeText(command);
      setCopyNotice(`${label} copied`);
      setTimeout(() => setCopyNotice(null), 1600);
    } catch {
      setCopyNotice('Clipboard unavailable');
      setTimeout(() => setCopyNotice(null), 1600);
    }
  }, []);

  const openControlLink = useCallback((url: string) => {
    try {
      window.open(url, '_blank', 'noopener');
    } catch {
      setToast({ message: 'Unable to open link', color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    }
  }, []);

  const openGuildBoard = useCallback(async () => {
    if (!isDesktop) {
      setToast({ message: 'Guild board is available in the desktop app', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2500);
      return;
    }
    try {
      await invoke('open_guild_board');
    } catch (err) {
      setToast({ message: `Guild board open failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    }
  }, [isDesktop]);

  const persistAuthSession = useCallback((token: string, user: AuthUserProfile | null) => {
    setAuthToken(token);
    setAuthUser(user);
    setAuthState(null);
    try {
      window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
      if (user) {
        window.localStorage.setItem(AUTH_USER_STORAGE_KEY, JSON.stringify(user));
      } else {
        window.localStorage.removeItem(AUTH_USER_STORAGE_KEY);
      }
      window.localStorage.removeItem(AUTH_STATE_STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
  }, []);

  const clearAuthSession = useCallback(() => {
    setAuthToken(null);
    setAuthUser(null);
    setAuthState(null);
    try {
      window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
      window.localStorage.removeItem(AUTH_USER_STORAGE_KEY);
      window.localStorage.removeItem(AUTH_STATE_STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
  }, []);

  const pollGithubSession = useCallback(async (state: string) => {
    const maxAttempts = 90;
    for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      try {
        const res = await fetchWithTimeout(`${API_BASE}/auth/github/session?state=${encodeURIComponent(state)}&consume=true`, {}, 4000);
        if (!res.ok) continue;
        const data = await res.json();
        if (data?.status === 'ready' && data?.token) {
          persistAuthSession(data.token, data.user || null);
          setToast({ message: 'GitHub login complete', color: 'bg-emerald-600' });
          setTimeout(() => setToast(null), 2500);
          return true;
        }
        if (data?.status === 'error') {
          setToast({ message: 'GitHub login failed', color: 'bg-rose-600' });
          setTimeout(() => setToast(null), 2500);
          return false;
        }
      } catch {
        // keep polling
      }
    }
    setToast({ message: 'GitHub login timed out', color: 'bg-amber-600' });
    setTimeout(() => setToast(null), 2500);
    return false;
  }, [persistAuthSession]);

  const handleGithubLogin = useCallback(async () => {
    if (githubLoginBusy) {
      return;
    }
    setGithubLoginBusy(true);
    try {
      const state = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
      try {
        window.localStorage.setItem(AUTH_STATE_STORAGE_KEY, state);
      } catch {
        // ignore storage errors
      }
      setAuthState(state);
      const res = await fetchWithTimeout(`${API_BASE}/auth/github/url?client_state=${encodeURIComponent(state)}`);
      if (!res.ok) {
        throw new Error(`GitHub auth ${res.status}`);
      }
      const data = await res.json();
      if (data?.message) {
        setToast({
          message: data.message,
          color: data.configured ? 'bg-emerald-600' : 'bg-amber-600',
        });
        setTimeout(() => setToast(null), 2500);
      }
      if (data?.url) {
        openControlLink(data.url);
        void pollGithubSession(data.state || state);
      } else {
        openControlLink('https://github.com/login');
      }
    } catch {
      openControlLink('https://github.com/login');
      setToast({
        message: 'GitHub login not configured. Opening GitHub sign-in.',
        color: 'bg-amber-600',
      });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setGithubLoginBusy(false);
    }
  }, [githubLoginBusy, openControlLink, pollGithubSession]);

  useEffect(() => {
    if (!uiImageAutoRefresh || activeTab !== 'control-center') return undefined;
    const intervalMs = Math.max(10, uiImageIntervalSec) * 1000;
    const timer = window.setInterval(() => {
      loadUiImages();
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [activeTab, loadUiImages, uiImageAutoRefresh, uiImageIntervalSec]);

  const invokePluginCommand = useCallback(async () => {
    const pluginId = pluginCommandId.trim();
    const command = pluginCommandName.trim();
    if (!pluginId || !command) {
      setPluginCommandError('Plugin ID and command are required.');
      setToast({ message: 'Plugin ID and command are required', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }

    let parsedArgs: unknown = {};
    if (pluginCommandArgs.trim()) {
      try {
        parsedArgs = JSON.parse(pluginCommandArgs);
      } catch {
        setPluginCommandError('Args must be valid JSON.');
        setToast({ message: 'Args must be valid JSON', color: 'bg-amber-600' });
        setTimeout(() => setToast(null), 2200);
        return;
      }
    }

    setPluginCommandBusy(true);
    setPluginCommandError(null);
    setPluginCommandResult(null);
    try {
      const resp = await fetchWithTimeout(
        `${API_BASE}/plugins/${encodeURIComponent(pluginId)}/command`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ command, args: parsedArgs })
        }
      );
      const payload = await resp.json();
      if (!resp.ok) {
        throw new Error(payload.detail || payload.error || `Command failed (${resp.status})`);
      }
      setPluginCommandResult(JSON.stringify(payload.result ?? payload, null, 2));
      setToast({ message: `Plugin ${pluginId} command completed`, color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      const message = getErrorMessage(err);
      setPluginCommandError(message);
      setToast({ message: `Plugin command failed: ${message}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setPluginCommandBusy(false);
    }
  }, [pluginCommandArgs, pluginCommandId, pluginCommandName]);

  const invokeCapability = useCallback(async () => {
    const capability = capabilityName.trim();
    if (!capability) {
      setCapabilityError('Capability name is required.');
      setToast({ message: 'Capability name is required', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }

    let parsedArgs: unknown = {};
    if (capabilityArgs.trim()) {
      try {
        parsedArgs = JSON.parse(capabilityArgs);
      } catch {
        setCapabilityError('Args must be valid JSON.');
        setToast({ message: 'Args must be valid JSON', color: 'bg-amber-600' });
        setTimeout(() => setToast(null), 2200);
        return;
      }
    }

    const provider = capabilityProvider.trim();
    setCapabilityBusy(true);
    setCapabilityError(null);
    setCapabilityResult(null);
    try {
      const resp = await fetchWithTimeout(
        `${API_BASE}/capabilities/invoke`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            capability,
            args: parsedArgs,
            provider: provider || undefined,
          })
        }
      );
      const payload = await resp.json();
      if (!resp.ok || payload.ok === false) {
        throw new Error(payload.detail || payload.error || `Invoke failed (${resp.status})`);
      }
      setCapabilityResult(JSON.stringify(payload.result ?? payload, null, 2));
      setToast({ message: `Capability ${capability} invoked`, color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      const message = getErrorMessage(err);
      setCapabilityError(message);
      setToast({ message: `Capability invoke failed: ${message}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setCapabilityBusy(false);
    }
  }, [capabilityArgs, capabilityName, capabilityProvider]);

  const captureUiAudit = useCallback(async () => {
    if (!config?.self_review_enabled) {
      setUiImageCaptureError('Self-review is disabled.');
      setToast({ message: 'Self-review is disabled', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }
    if (!config?.allow_screenshots) {
      setUiImageCaptureError('Screenshots are disabled.');
      setToast({ message: 'Screenshots are disabled', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }

    setUiImageCaptureBusy(true);
    setUiImageCaptureError(null);
    setUiImageCaptureResult(null);
    try {
      const resp = await fetchWithTimeout(`${API_BASE}/ui/self-review/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target: 'mission_control', close_on_finish: true, output_tag: 'control-center' }),
      });
      const payload = await resp.json();
      if (!resp.ok) {
        throw new Error(payload.detail || `Self-review failed (${resp.status})`);
      }
      setUiImageCaptureResult(payload);
      await loadUiImages();
      setToast({ message: 'UI capture complete', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      const message = getErrorMessage(err);
      setUiImageCaptureError(message);
      setToast({ message: `UI capture failed: ${message}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setUiImageCaptureBusy(false);
    }
  }, [config?.allow_screenshots, config?.self_review_enabled, loadUiImages]);

  const downloadJson = useCallback((payload: unknown, filename: string) => {
    if (typeof document === 'undefined') return;
    try {
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setToast({ message: 'Export failed', color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2000);
    }
  }, []);

  const toggleTaskPin = useCallback((taskId: string) => {
    setPinnedTaskIds(prev => {
      if (prev.includes(taskId)) {
        return prev.filter(id => id !== taskId);
      }
      return [...prev, taskId];
    });
  }, []);

  const toggleTaskSelection = useCallback((taskId: string) => {
    setSelectedTaskIds(prev => {
      const next = { ...prev };
      if (next[taskId]) {
        delete next[taskId];
      } else {
        next[taskId] = true;
      }
      return next;
    });
  }, []);

  const clearTaskSelection = useCallback(() => {
    setSelectedTaskIds({});
  }, []);

  const toggleSelectAllActive = useCallback(() => {
    setSelectedTaskIds(prev => {
      const allSelected = activeTasks.length > 0 && activeTasks.every(task => prev[task.id]);
      if (allSelected) return {};
      const next: Record<string, boolean> = {};
      activeTasks.forEach(task => {
        next[task.id] = true;
      });
      return next;
    });
  }, [activeTasks]);

  const copySelectedTasks = useCallback(() => {
    if (selectedTaskList.length === 0) return;
    const ids = selectedTaskList.map(task => task.id).join('\n');
    copyCommand('Selected task IDs', ids);
  }, [selectedTaskList, copyCommand]);

  const pinSelectedTasks = useCallback(() => {
    if (selectedTaskList.length === 0) return;
    setPinnedTaskIds(prev => {
      const merged = new Set(prev);
      selectedTaskList.forEach(task => merged.add(task.id));
      return Array.from(merged);
    });
  }, [selectedTaskList]);

  const fetchApprovalsForTask = useCallback(async (taskId: string) => {
    try {
      const res = await fetch(`${API_BASE}/approvals?task_id=${encodeURIComponent(taskId)}`);
      if (!res.ok) {
        setSelectedTaskApprovals([]);
        return;
      }
      const data = await res.json();
      setSelectedTaskApprovals(data.approvals || []);
    } catch {
      setSelectedTaskApprovals([]);
    }
  }, []);

  useEffect(() => {
    if (!selectedTaskId) {
      setSelectedTaskApprovals([]);
      return;
    }
    fetchApprovalsForTask(selectedTaskId);
  }, [selectedTaskId, fetchApprovalsForTask]);

  const requestExecuteGate = useCallback(async (taskId: string) => {
    try {
      const res = await fetch(`${API_BASE}/approvals/request`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_id: taskId,
          gate: 'execute',
          requested_by: 'dashboard',
          targets: ['desktop', 'androidapp'],
          metadata: { title: selectedTask?.title || taskId }
        })
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      await res.json();
      setToast({ message: 'Execute gate requested', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2500);
      fetchApprovalsForTask(taskId);
    } catch (err) {
      setToast({ message: `Execute gate request failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    }
  }, [fetchApprovalsForTask, selectedTask]);

  const approveTaskApproval = useCallback(async (approvalId: string, note?: string) => {
    try {
      const res = await fetch(`${API_BASE}/approvals/${approvalId}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decided_by: 'dashboard', note })
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      await res.json();
      setToast({ message: 'Approval granted', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
      if (selectedTaskId) {
        fetchApprovalsForTask(selectedTaskId);
      }
    } catch (err) {
      setToast({ message: `Approval failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    }
  }, [fetchApprovalsForTask, selectedTaskId]);

  const rejectTaskApproval = useCallback(async (approvalId: string, note?: string) => {
    try {
      const res = await fetch(`${API_BASE}/approvals/${approvalId}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decided_by: 'dashboard', note })
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      await res.json();
      setToast({ message: 'Approval rejected', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      if (selectedTaskId) {
        fetchApprovalsForTask(selectedTaskId);
      }
    } catch (err) {
      setToast({ message: `Rejection failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    }
  }, [fetchApprovalsForTask, selectedTaskId]);

  const startTaskExecution = useCallback(async (taskId: string) => {
    if (taskActionBusyId) return;
    setTaskActionBusyId(taskId);
    try {
      const res = await fetch(`${API_BASE}/guild/tasks/${taskId}/start?actor=Dashboard`, { method: 'POST' });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = await res.json();
      if (!data.ok) {
        setToast({ message: data.error || 'Execution blocked', color: 'bg-amber-600' });
        setTimeout(() => setToast(null), 2500);
        return;
      }
      setToast({ message: 'Execution started', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
      refreshTasksOnly();
    } catch (err) {
      setToast({ message: `Start failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    } finally {
      setTaskActionBusyId(null);
    }
  }, [refreshTasksOnly, taskActionBusyId]);

  const completeTaskExecution = useCallback(async (taskId: string) => {
    if (taskActionBusyId) return;
    setTaskActionBusyId(taskId);
    try {
      const res = await fetch(`${API_BASE}/guild/tasks/${taskId}/complete`, { method: 'POST' });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = await res.json();
      if (!data.ok) {
        setToast({ message: data.error || 'Completion failed', color: 'bg-amber-600' });
        setTimeout(() => setToast(null), 2500);
        return;
      }
      setToast({ message: 'Task marked done in guild', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
      refreshTasksOnly();
    } catch (err) {
      setToast({ message: `Complete failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 3000);
    } finally {
      setTaskActionBusyId(null);
    }
  }, [refreshTasksOnly, taskActionBusyId]);

  const hasDependencyIssues = useMemo(() => {
    if (!dependencyValidation) return false;
    return (
      dependencyValidation.self.length > 0
      || dependencyValidation.duplicates.length > 0
      || dependencyValidation.missing.length > 0
    );
  }, [dependencyValidation]);

  const applyTaskUpdate = useCallback(async () => {
    if (!selectedTask || taskUpdateBusy) return;
    if (hasDependencyIssues) {
      setTaskUpdateError('Resolve dependency issues before saving.');
      setToast({ message: 'Fix dependency issues first', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }
    const payload: Record<string, string> = {};
    const trimmedTitle = taskEditDraft.title.trim();
    const currentAssignee = selectedTask.assignee && selectedTask.assignee !== '-' ? selectedTask.assignee.trim() : '';
    const currentDepends = selectedTask.depends_on && selectedTask.depends_on !== '-' ? selectedTask.depends_on.trim() : '';
    const currentExecutionMode = selectedTask.execution_mode || '';
    const currentApprovals = selectedTask.approvals || '';
    const currentPreferredRole = selectedTask.preferred_role || '';
    const currentDomain = selectedTask.domain || '';

    if (trimmedTitle && trimmedTitle !== selectedTask.title) payload.title = trimmedTitle;
    if (taskEditDraft.status && taskEditDraft.status !== selectedTask.status) payload.status = taskEditDraft.status;
    if (taskEditDraft.priority && taskEditDraft.priority !== selectedTask.priority) payload.priority = taskEditDraft.priority;
    if (taskEditDraft.assignee.trim() !== currentAssignee) payload.assignee = taskEditDraft.assignee.trim();
    if (taskEditDraft.depends_on.trim() !== currentDepends) payload.depends_on = taskEditDraft.depends_on.trim();
    if (taskEditDraft.execution_mode.trim() !== currentExecutionMode) payload.execution_mode = taskEditDraft.execution_mode.trim();
    if (taskEditDraft.approvals.trim() !== currentApprovals) payload.approvals = taskEditDraft.approvals.trim();
    if (taskEditDraft.preferred_role.trim() !== currentPreferredRole) payload.preferred_role = taskEditDraft.preferred_role.trim();
    if (taskEditDraft.domain.trim() !== currentDomain) payload.domain = taskEditDraft.domain.trim();

    if (Object.keys(payload).length === 0) {
      setToast({ message: 'No changes to save', color: 'bg-slate-700' });
      setTimeout(() => setToast(null), 1600);
      return;
    }

    setTaskUpdateBusy(true);
    setTaskUpdateError(null);
    try {
      const res = await fetch(`${API_BASE}/guild/tasks/${selectedTask.id}/update`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      await res.json();
      setToast({ message: 'Guild task updated', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
      refreshTasksOnly();
    } catch (err) {
      const message = getErrorMessage(err);
      setTaskUpdateError(message);
      setToast({ message: `Update failed: ${message}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2500);
    } finally {
      setTaskUpdateBusy(false);
    }
  }, [hasDependencyIssues, refreshTasksOnly, selectedTask, taskEditDraft, taskUpdateBusy]);

  const toggleConsolePause = useCallback(() => {
    setConsolePaused(prev => {
      if (!prev) {
        setConsoleSnapshot(filteredEvents);
        setConsolePausedAt(Date.now());
      } else {
        setConsoleSnapshot([]);
        setConsolePausedAt(null);
      }
      return !prev;
    });
  }, [filteredEvents]);

  const exportConsoleEvents = useCallback(() => {
    const payload = consoleGrouped
      ? consoleDisplayEvents.map(item => ({
        ...item.event,
        count: item.count,
        timeMs: item.timeMs,
      }))
      : consoleFilteredEvents;
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    downloadJson(payload, `aas-console-${stamp}.json`);
  }, [consoleGrouped, consoleDisplayEvents, consoleFilteredEvents, downloadJson]);

  const clearConsoleView = useCallback(() => {
    const now = Date.now();
    setConsoleClearedAt(now);
    if (consolePaused) {
      setConsoleSnapshot(filteredEvents.filter(event => resolveEventTimeMs(event) >= now));
    }
  }, [consolePaused, filteredEvents]);

  const copyEventLine = useCallback((event: Event) => {
    copyCommand('Event', `[${event.type}] ${event.message}`);
  }, [copyCommand]);

  const exportTasksView = useCallback(() => {
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    downloadJson({
      view: taskView,
      filters: {
        search: taskSearch,
        status: taskStatusFilter,
        sort: taskSort,
      },
      tasks: sortedTasks,
    }, `aas-tasks-${stamp}.json`);
  }, [downloadJson, taskSearch, taskSort, taskStatusFilter, taskView, sortedTasks]);

  const exportSupportBundle = useCallback(async () => {
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    try {
      const res = await fetch(`${API_BASE}/support/bundle?include_logs=1&max_lines=200`);
      if (!res.ok) {
        throw new Error(`Support bundle ${res.status}`);
      }
      const payload = await res.json();
      downloadJson(payload, `aas-support-${stamp}.json`);
      setToast({ message: 'Support bundle exported', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    } catch {
      downloadJson({
        generated_at: new Date().toISOString(),
        api_base: API_BASE,
        last_refresh: lastRefreshFull,
        panel_updated_at: panelUpdatedAt,
        refresh_interval_sec: refreshIntervalSec,
        panel_refresh: panelRefresh,
        status: {
          ws_connected: wsConnected,
          hub_health_status: hubHealthStatus,
          hub_config_status: hubConfigStatus,
        },
        errors: dataErrors,
        health,
        config,
        counts: {
          tasks: tasks.length,
          agents: agents.length,
          batches: batches.length,
          github_jobs: githubJobs.length,
        },
        preferences: {
          focus_mode: focusMode,
          task_view: taskView,
          task_sort: taskSort,
          task_density: taskDensity,
          event_filter: eventFilter,
          event_presets: eventPresets,
          notify_prefs: notifyPrefs,
          pause_refresh_on_hidden: pauseRefreshOnHidden,
        },
        error_budget: errorBudget,
      }, `aas-support-${stamp}.json`);
      setToast({ message: 'Support bundle exported (local)', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2200);
    }
  }, [
    dataErrors,
    errorBudget,
    eventFilter,
    eventPresets,
    focusMode,
    githubJobs.length,
    health,
    hubConfigStatus,
    hubHealthStatus,
    lastRefreshFull,
    notifyPrefs,
    panelRefresh,
    panelUpdatedAt,
    pauseRefreshOnHidden,
    refreshIntervalSec,
    taskDensity,
    taskSort,
    taskView,
    tasks.length,
    agents.length,
    batches.length,
    wsConnected,
    config,
    downloadJson,
  ]);

  const loadSelfReviewLatest = useCallback(async () => {
    if (!isDesktop) return;
    try {
      const res = await fetch(`${API_BASE}/ui/self-review/latest`);
      if (!res.ok) return;
      const data = await res.json();
      if (data && Object.keys(data).length > 0) {
        setSelfReviewResult(data);
      }
    } catch {
      // ignore load errors
    }
  }, [isDesktop]);

  const runSelfReview = useCallback(async () => {
    if (!config?.self_review_enabled) {
      setToast({ message: 'Self-review is disabled in Settings', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 2000);
      return;
    }

    const parseCsv = (value: string) => value.split(',').map((entry) => entry.trim()).filter(Boolean);
    const parseNumbers = (value: string) => parseCsv(value).map((entry) => Number(entry)).filter((entry) => !Number.isNaN(entry));

    const panels = parseCsv(selfReviewPanels);
    const screens = parseCsv(selfReviewScreens);
    const dpiScales = parseNumbers(selfReviewDpiScales);

    setSelfReviewBusy(true);
    setSelfReviewError(null);
    try {
      const payload: Record<string, unknown> = {
        target: selfReviewTarget,
        close_on_finish: selfReviewCloseOnFinish,
      };
      if (selfReviewAppPath) payload.app_path = selfReviewAppPath;
      if (selfReviewWindowTitle) payload.window_title = selfReviewWindowTitle;
      if (selfReviewOutputTag) payload.output_tag = selfReviewOutputTag;
      if (panels.length > 0) payload.panels = panels;
      if (screens.length > 0) payload.screens = screens;
      if (dpiScales.length > 0) payload.dpi_scales = dpiScales;

      const res = await fetch(`${API_BASE}/ui/self-review/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        throw new Error(`Self-review failed (${res.status})`);
      }
      const data = await res.json();
      setSelfReviewResult(data);
      setToast({ message: 'Self-review completed', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 2000);
    } catch (err) {
      setSelfReviewError(getErrorMessage(err));
      setToast({ message: 'Self-review failed', color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2200);
    } finally {
      setSelfReviewBusy(false);
    }
  }, [
    config?.self_review_enabled,
    selfReviewTarget,
    selfReviewAppPath,
    selfReviewWindowTitle,
    selfReviewPanels,
    selfReviewScreens,
    selfReviewDpiScales,
    selfReviewCloseOnFinish,
    selfReviewOutputTag,
  ]);

  const recordPhase2Payload = useCallback(async () => {
    if (!phase2Selected) {
      setToast({ message: 'Select a Phase 2 component', color: 'bg-amber-600' });
      setTimeout(() => setToast(null), 1600);
      return;
    }
    setPhase2Recording(true);
    setPhase2RecordResult(null);
    try {
      const parsed = JSON.parse(phase2Payload || '{}');
      const res = await fetch(`${API_BASE}/phase2/${phase2Selected}/record`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parsed),
      });
      if (!res.ok) throw new Error(`Phase2 ${res.status}`);
      const data = await res.json();
      setPhase2RecordResult(data);
      setPhase2Latest(data?.result?.record ?? null);
      setToast({ message: 'Phase 2 record stored', color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 1500);
    } catch (err) {
      setPhase2Error(getErrorMessage(err));
      setToast({ message: 'Phase 2 record failed', color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 2000);
    } finally {
      setPhase2Recording(false);
    }
  }, [phase2Payload, phase2Selected]);

  const pushSystemEvent = useCallback((message: string, color = 'text-indigo-400') => {
    setEvents(prev => [{
      timestamp: new Date().toLocaleTimeString(),
      type: 'SYSTEM',
      message,
      color,
      timeMs: Date.now(),
    }, ...prev].slice(0, 50));
  }, []);

  const runHubAction = useCallback(async (action: string, label: string) => {
    if (!isDesktop || hubActionBusy) return;
    setHubError(null);
    if (action === 'hub_stop' && !skipDestructiveConfirm) {
      setConfirmAction({
        action,
        title: 'Stop AAS Hub?',
        body: 'This will disconnect the dashboard until the Hub is restarted.',
        label,
      });
      return;
    }
    if (action === 'hub_restart' && !skipDestructiveConfirm) {
      setConfirmAction({
        action,
        title: 'Restart AAS Hub?',
        body: 'This will briefly disconnect the dashboard.',
        label,
      });
      return;
    }
    setHubActionBusy(true);
    setHubActionLabel(label);
    try {
      await invoke(action);
      setToast({ message: `${label} requested`, color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 3000);
      pushSystemEvent(`${label} requested`, 'text-emerald-400');
      await refreshHubStatus();
    } catch (err) {
      setHubError(getErrorMessage(err));
      setToast({ message: `${label} failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 4000);
      pushSystemEvent(`${label} failed: ${getErrorMessage(err)}`, 'text-rose-400');
    } finally {
      setHubActionBusy(false);
      setHubActionLabel(null);
    }
  }, [isDesktop, hubActionBusy, refreshHubStatus, skipDestructiveConfirm, pushSystemEvent]);

  const confirmHubAction = useCallback(async () => {
    if (!confirmAction || hubActionBusy) return;
    setConfirmAction(null);
    setHubActionBusy(true);
    setHubActionLabel(confirmAction.label);
    try {
      await invoke(confirmAction.action);
      setToast({ message: `${confirmAction.label} requested`, color: 'bg-emerald-600' });
      setTimeout(() => setToast(null), 3000);
      pushSystemEvent(`${confirmAction.label} requested`, 'text-emerald-400');
      await refreshHubStatus();
    } catch (err) {
      setHubError(getErrorMessage(err));
      setToast({ message: `${confirmAction.label} failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
      setTimeout(() => setToast(null), 4000);
      pushSystemEvent(`${confirmAction.label} failed: ${getErrorMessage(err)}`, 'text-rose-400');
    } finally {
      setHubActionBusy(false);
      setHubActionLabel(null);
    }
  }, [confirmAction, hubActionBusy, refreshHubStatus, pushSystemEvent]);

  const copyAllCommands = useCallback(() => {
    const commands = [
      'python scripts/aas_cli.py setup',
      'python scripts/aas_orchestrator.py launch',
      'python scripts/aas_cli.py health',
    ].join('\\n');
    copyCommand('All commands', commands);
  }, [copyCommand]);

  const dismissOnboarding = useCallback(() => {
    setOnboardingDismissed(true);
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(ONBOARDING_STORAGE_KEY, '1');
    } catch {
      // ignore storage errors
    }
  }, []);

  const copyDiagnostics = useCallback(async () => {
    if (!diagnosticsReport) return;
    try {
      await navigator.clipboard.writeText(diagnosticsReport);
      setCopyNotice('Diagnostics copied');
      setTimeout(() => setCopyNotice(null), 1600);
    } catch {
      setCopyNotice('Clipboard unavailable');
      setTimeout(() => setCopyNotice(null), 1600);
    }
  }, [diagnosticsReport]);

  const saveEventPreset = useCallback(() => {
    const name = window.prompt('Name this preset');
    if (!name) return;
    setEventPresets(prev => {
      const next = prev.filter(preset => preset.name !== name);
      return [...next, { name, categories: eventFilter }];
    });
  }, [eventFilter]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      const stored = window.localStorage.getItem(API_BASE_STORAGE_KEY);
      if (stored) setApiBaseOverride(stored);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      const storedToken = window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
      if (storedToken) setAuthToken(storedToken);
      const storedUser = window.localStorage.getItem(AUTH_USER_STORAGE_KEY);
      if (storedUser) {
        setAuthUser(JSON.parse(storedUser));
      }
      const storedState = window.localStorage.getItem(AUTH_STATE_STORAGE_KEY);
      if (storedState) setAuthState(storedState);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (!authState || authToken) return;
    void pollGithubSession(authState);
  }, [authState, authToken, pollGithubSession]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const currentBase = normalizeApiBase(apiBaseOverride || API_BASE);
    const shouldProbe = isDesktop
      || currentBase.startsWith('http://127.0.0.1')
      || currentBase.startsWith('http://localhost');
    if (!shouldProbe) {
      return;
    }
    let cancelled = false;
    const run = async () => {
      const found = await discoverApiBase(currentBase);
      if (cancelled || !found) return;
      const normalized = normalizeApiBase(found);
      if (normalized === currentBase) return;
      try {
        window.localStorage.setItem(API_BASE_STORAGE_KEY, normalized);
      } catch {
        // ignore storage errors
      }
      setApiBaseOverride(normalized);
      window.location.reload();
    };
    run();
    return () => {
      cancelled = true;
    };
  }, [apiBaseOverride, isDesktop]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(REFRESH_INTERVAL_STORAGE_KEY, String(refreshIntervalSec));
    } catch {
      // ignore storage errors
    }
  }, [refreshIntervalSec]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(PANEL_REFRESH_STORAGE_KEY, JSON.stringify(panelRefresh));
    } catch {
      // ignore storage errors
    }
  }, [panelRefresh]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(FOCUS_MODE_STORAGE_KEY, focusMode ? '1' : '0');
    } catch {
      // ignore storage errors
    }
  }, [focusMode]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(TASK_VIEW_STORAGE_KEY, taskView);
    } catch {
      // ignore storage errors
    }
  }, [taskView]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(ACTIVE_TAB_STORAGE_KEY, activeTab);
    } catch {
      // ignore storage errors
    }
  }, [activeTab]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(TASK_SORT_STORAGE_KEY, taskSort);
    } catch {
      // ignore storage errors
    }
  }, [taskSort]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(TASK_STATUS_FILTER_STORAGE_KEY, JSON.stringify(taskStatusFilter));
    } catch {
      // ignore storage errors
    }
  }, [taskStatusFilter]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(TASK_DENSITY_STORAGE_KEY, taskDensity);
    } catch {
      // ignore storage errors
    }
  }, [taskDensity]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(TASK_PIN_STORAGE_KEY, JSON.stringify(pinnedTaskIds));
    } catch {
      // ignore storage errors
    }
  }, [pinnedTaskIds]);

  useEffect(() => {
    notifyPrefsRef.current = notifyPrefs;
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(NOTIFY_PREFS_STORAGE_KEY, JSON.stringify(notifyPrefs));
    } catch {
      // ignore storage errors
    }
  }, [notifyPrefs]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(PAUSE_ON_HIDDEN_STORAGE_KEY, pauseRefreshOnHidden ? '1' : '0');
    } catch {
      // ignore storage errors
    }
  }, [pauseRefreshOnHidden]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(EVENT_FILTER_STORAGE_KEY, JSON.stringify(eventFilter));
    } catch {
      // ignore storage errors
    }
  }, [eventFilter]);

  useEffect(() => {
    if (!phase2Selected) {
      setPhase2Latest(null);
      return;
    }
    const controller = new AbortController();
    fetchJson<{ record?: Record<string, unknown> }>(`${API_BASE}/phase2/${phase2Selected}/latest`)
      .then(data => {
        if (data?.record) {
          setPhase2Latest(data.record);
        } else {
          setPhase2Latest(null);
        }
      })
      .catch(() => setPhase2Latest(null));
    return () => controller.abort();
  }, [phase2Selected]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(EVENT_PRESET_STORAGE_KEY, JSON.stringify(eventPresets));
    } catch {
      // ignore storage errors
    }
  }, [eventPresets]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(CONFIRM_SKIP_STORAGE_KEY, skipDestructiveConfirm ? '1' : '0');
    } catch {
      // ignore storage errors
    }
  }, [skipDestructiveConfirm]);

  useEffect(() => {
    if (!consoleFollow || consolePaused) return;
    const container = consoleContainerRef.current;
    if (!container) return;
    container.scrollTop = 0;
  }, [consoleDisplayEvents, consoleFollow, consolePaused]);

  useEffect(() => {
    if (!onboardingComplete || onboardingDismissed) return;
    const timer = window.setTimeout(() => {
      dismissOnboarding();
    }, 2000);
    return () => window.clearTimeout(timer);
  }, [onboardingComplete, onboardingDismissed, dismissOnboarding]);

  useEffect(() => {
    if (!confirmAction) return;
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea') return;
      if (event.key === 'Escape') {
        setConfirmAction(null);
      }
      if (event.key === 'Enter') {
        confirmHubAction();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [confirmAction, confirmHubAction]);

  useEffect(() => {
    if (!selectedTask) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedTaskId(null);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [selectedTask]);

  useEffect(() => {
    if (!confirmAction) return;
    const modal = confirmModalRef.current;
    if (!modal) return;
    const focusable = modal.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    if (focusable.length > 0) {
      focusable[0].focus();
    }
    const trap = (event: KeyboardEvent) => {
      if (event.key !== 'Tab') return;
      const nodes = Array.from(focusable).filter(node => !node.hasAttribute('disabled'));
      if (nodes.length === 0) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', trap);
    return () => window.removeEventListener('keydown', trap);
  }, [confirmAction]);

  useEffect(() => {
    if (!connectivityRetryAt) return;
    const tick = () => {
      const remainingMs = connectivityRetryAt - Date.now();
      if (remainingMs <= 0) {
        setConnectivityRetryAt(null);
        setConnectivityCountdown(null);
        markRefreshToastPending(true);
        fetchData();
        return;
      }
      const seconds = Math.max(1, Math.ceil(remainingMs / 1000));
      setConnectivityCountdown(`${seconds}s`);
    };
    tick();
    const interval = window.setInterval(tick, 1000);
    return () => window.clearInterval(interval);
  }, [connectivityRetryAt, fetchData, markRefreshToastPending]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (activeTab !== 'overview') return;
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea') return;
      if (event.key.toLowerCase() === 'r') {
        markRefreshToastPending(true);
        fetchData();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [activeTab, fetchData, markRefreshToastPending]);

  useEffect(() => {
    if (!lastRefreshTimestamp) return;
    const update = () => {
      const deltaMs = Date.now() - lastRefreshTimestamp;
      const minutes = Math.floor(deltaMs / 60000);
      if (minutes <= 0) {
        setLastRefreshText('just now');
      } else if (minutes === 1) {
        setLastRefreshText('1 min ago');
      } else if (minutes < 60) {
        setLastRefreshText(`${minutes} min ago`);
      } else {
        const hours = Math.floor(minutes / 60);
        setLastRefreshText(hours === 1 ? '1 hour ago' : `${hours} hours ago`);
      }
    };
    update();
    const interval = setInterval(update, 60000);
    return () => clearInterval(interval);
  }, [lastRefreshTimestamp]);

  const updateConfig = useCallback(async (key: string, value: unknown) => {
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

  const merlinModelOptions = useMemo(() => {
    if (merlinChatProvider === 'lm_studio') {
      return lmStudioModels.map((model) => model.id);
    }
    if (merlinChatProvider === 'ollama') {
      return ollamaModels.map((model) => model.name);
    }
    if (merlinChatProvider === 'auto') {
      return [
        ...lmStudioModels.map((model) => model.id),
        ...ollamaModels.map((model) => model.name),
      ];
    }
    return [];
  }, [merlinChatProvider, lmStudioModels, ollamaModels]);

  const merlinQuickPrompts = useMemo(() => {
    const activeSnapshot = activeTasks
      .slice(0, 5)
      .map((task) => `${task.id}: ${task.title} (${task.status})`)
      .join('\n');
    const queuedSnapshot = queuedSlaBreaches
      .slice(0, 3)
      .map((task) => `${task.id}: ${task.title}`)
      .join('\n');
    const prompts = [
      {
        label: 'Summarize tasks',
        prompt: `Summarize active tasks and highlight blockers.\n${activeSnapshot || 'No active tasks listed.'}`,
      },
      {
        label: 'Draft guild update',
        prompt: `Draft a concise update for the guild board based on current task state.\n${activeSnapshot || 'No active tasks listed.'}`,
      },
      {
        label: 'Queued SLA risks',
        prompt: `Review queued SLA risks and suggest interventions.\n${queuedSnapshot || 'No queued SLA breaches.'}`,
      },
      {
        label: 'Health check',
        prompt: 'Summarize system health and call out any degradations or follow-ups to open.',
      },
    ];
    if (selectedTask) {
      prompts.unshift({
        label: `Plan ${selectedTask.id}`,
        prompt: `Create an execution plan for ${selectedTask.id} (${selectedTask.title}). Include acceptance checks and next actions.`,
      });
    }
    return prompts;
  }, [activeTasks, queuedSlaBreaches, selectedTask]);

  const sendMerlinChat = useCallback(async (override?: string) => {
    const content = (override ?? merlinChatInput).trim();
    if (!content || merlinChatBusy) return;
    setMerlinChatInput('');
    setMerlinChatMessages((prev) => [
      ...prev,
      { role: 'user', content, at: Date.now() },
    ]);
    setMerlinChatBusy(true);
    try {
      const res = await fetch(`${API_BASE}/merlin/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: content,
          provider: merlinChatProvider,
          model: merlinChatModel || null,
        }),
      });
      if (!res.ok) {
        throw new Error(`Merlin chat ${res.status}`);
      }
      const data = await res.json();
      setMerlinChatMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.response || data.reply || 'No response',
          at: Date.now(),
          provider: data.provider,
          model: data.model,
        },
      ]);
    } catch (err) {
      setMerlinChatMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `Error: ${getErrorMessage(err)}`,
          at: Date.now(),
          error: true,
        },
      ]);
    } finally {
      setMerlinChatBusy(false);
    }
  }, [merlinChatInput, merlinChatBusy, merlinChatProvider, merlinChatModel]);

  const clearMerlinChat = useCallback(() => {
    setMerlinChatMessages([]);
  }, []);

  const toggleModelPool = useCallback((provider: 'ollama' | 'lm_studio', model: string) => {
    if (provider === 'ollama') {
      setOllamaModelPool((prev) => prev.includes(model) ? prev.filter((item) => item !== model) : [...prev, model]);
    } else {
      setLmStudioModelPool((prev) => prev.includes(model) ? prev.filter((item) => item !== model) : [...prev, model]);
    }
  }, []);

  const saveModelPool = useCallback((provider: 'ollama' | 'lm_studio') => {
    if (provider === 'ollama') {
      updateConfig('ollama_model_pool', ollamaModelPool);
    } else {
      updateConfig('lm_studio_model_pool', lmStudioModelPool);
    }
  }, [ollamaModelPool, lmStudioModelPool, updateConfig]);

  const warmModelPool = useCallback(async (provider: 'ollama' | 'lm_studio') => {
    const models = provider === 'ollama' ? ollamaModelPool : lmStudioModelPool;
    if (models.length === 0) {
      setLlmWarmResult('No models selected');
      return;
    }
    setLlmWarmBusy(true);
    setLlmWarmResult(null);
    try {
      const res = await fetch(`${API_BASE}/llm/warm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider, models }),
      });
      if (!res.ok) {
        throw new Error(`Warm ${res.status}`);
      }
      const data = await res.json();
      const results = Array.isArray(data.results) ? data.results as Array<{ ok?: boolean }> : [];
      const okCount = results.filter((item) => item.ok).length;
      const total = results.length;
      setLlmWarmResult(`Warm complete: ${okCount}/${total} ok`);
    } catch (err) {
      setLlmWarmResult(`Warm failed: ${getErrorMessage(err)}`);
    } finally {
      setLlmWarmBusy(false);
    }
  }, [ollamaModelPool, lmStudioModelPool]);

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
        const res = await fetch(`${API_BASE}/llm/lm-studio/models`);
        if (res.ok) {
          const data = await res.json();
          if (data.success !== false) {
            setLmStudioStatus('online');
            setLmStudioModels(data.models || []);
            return;
          }
        }
        setLmStudioStatus('offline');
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
    loadSelfReviewLatest();
  }, [isDesktop, loadDesktopConfig, refreshHubStatus, refreshTrayDnd, loadSelfReviewLatest]);

  useEffect(() => {
    let isMounted = true;

    const tick = () => {
      if (!isMounted) return;
      if (pauseRefreshOnHidden && typeof document !== 'undefined' && document.visibilityState === 'hidden') {
        return;
      }
      fetchData();
    };

    tick();
    if (refreshIntervalSec <= 0) {
      return () => {
        isMounted = false;
      };
    }
    const interval = setInterval(tick, refreshIntervalSec * 1000); // lightweight fallback; primary updates via WebSocket

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [fetchData, refreshIntervalSec, pauseRefreshOnHidden]);

  useEffect(() => {
    if (panelRefresh.tasks <= 0) return;
    const tick = () => {
      if (pauseRefreshOnHidden && typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
      refreshTasksOnly();
    };
    tick();
    const interval = setInterval(tick, panelRefresh.tasks * 1000);
    return () => clearInterval(interval);
  }, [panelRefresh.tasks, refreshTasksOnly, pauseRefreshOnHidden]);

  useEffect(() => {
    if (panelRefresh.agents <= 0) return;
    const tick = () => {
      if (pauseRefreshOnHidden && typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
      refreshAgentsOnly();
    };
    tick();
    const interval = setInterval(tick, panelRefresh.agents * 1000);
    return () => clearInterval(interval);
  }, [panelRefresh.agents, refreshAgentsOnly, pauseRefreshOnHidden]);

  useEffect(() => {
    if (panelRefresh.github <= 0) return;
    const tick = () => {
      if (pauseRefreshOnHidden && typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
      refreshGithubOnly();
    };
    tick();
    const interval = setInterval(tick, panelRefresh.github * 1000);
    return () => clearInterval(interval);
  }, [panelRefresh.github, refreshGithubOnly, pauseRefreshOnHidden]);

  useEffect(() => {
    if (panelRefresh.batch <= 0) return;
    const tick = () => {
      if (pauseRefreshOnHidden && typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
      refreshBatchOnly();
    };
    tick();
    const interval = setInterval(tick, panelRefresh.batch * 1000);
    return () => clearInterval(interval);
  }, [panelRefresh.batch, refreshBatchOnly, pauseRefreshOnHidden]);

  useEffect(() => {
    if (!pauseRefreshOnHidden || typeof document === 'undefined') return;
    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        fetchData();
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);
    return () => document.removeEventListener('visibilitychange', handleVisibility);
  }, [pauseRefreshOnHidden, fetchData]);

  useEffect(() => {
    if (activeTab !== 'systems') return;
    fetchSystems();
    refreshHubStatus();
    refreshPatchStatus();
    fetchHomeGateway();
    refreshTrayDnd();
  }, [activeTab, fetchSystems, fetchHomeGateway, refreshHubStatus, refreshPatchStatus, refreshTrayDnd]);

  useEffect(() => {
    if (activeTab !== 'game-automation') return;
    fetchImitationStatus();
  }, [activeTab, fetchImitationStatus]);

  useEffect(() => {
    const socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      console.log("Connected to AAS WebSocket");
      setWsConnected(true);
      setLastWsConnectedAt(new Date().toLocaleTimeString());
      setEvents(prev => [{
        timestamp: new Date().toLocaleTimeString(),
        type: 'SYSTEM',
        message: 'WebSocket connection established',
        color: 'text-emerald-400',
        timeMs: Date.now()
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
            traceId,
            timeMs: Date.now()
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
            traceId,
            timeMs: Date.now()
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
            traceId,
            timeMs: Date.now()
          }, ...prev].slice(0, 50));
          setToast({ message: `${data.task_id || 'Task'} ${status.toLowerCase()}`, color: status === 'Done' ? 'bg-emerald-600' : 'bg-indigo-600' });
        } else if (data.event_type === 'HEALTH_UPDATE') {
          // Optional: server could push health; merge quickly
          if (data.payload) setHealth(data.payload as HealthSummary);
        } else if (data.event_type === 'AGENT_UPDATE') {
          if (data.payload && Array.isArray(data.payload)) setAgents(data.payload as AgentSummary[]);
        } else if (data.event_type === 'GIT_SYNC') {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: `Git sync: ${data.stage} (${data.branch || ''})`,
            color: 'text-indigo-400',
            traceId,
            timeMs: Date.now()
          }, ...prev].slice(0, 50));
        } else if (data.event_type === 'GIT_SYNC_DONE') {
          setToast({ message: `Git sync complete${data.push ? ' (push)' : ''}`, color: 'bg-emerald-600' });
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: `Git sync complete${data.push ? ' (push)' : ''}`,
            color: 'text-emerald-400',
            traceId,
            timeMs: Date.now()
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
            traceId,
            timeMs: Date.now()
          }, ...prev].slice(0, 50));
        } else if (data.event_type === 'GITHUB_EVENT' || data.event_type === 'GITHUB_OPENAI_SUBMITTED' || data.event_type === 'GITHUB_OPENAI_COMPLETED') {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: data.message || `${data.event_type} ${data.sha || data.job_id || ''}`,
            color: 'text-sky-400',
            traceId,
            timeMs: Date.now()
          }, ...prev].slice(0, 50));
          // Refresh jobs list on GH events
          fetchData();
        } else if (data.event_type) {
          setEvents(prev => [{
            timestamp: new Date().toLocaleTimeString(),
            type: data.event_type,
            message: data.message || data.event_type,
            color: 'text-indigo-400',
            traceId,
            timeMs: Date.now()
          }, ...prev].slice(0, 50));
        }
      } catch (err) {
        console.error("WS Message Error:", err);
      }
    };

    socket.onclose = () => {
      console.log("Disconnected from AAS WebSocket");
      setWsConnected(false);
      setEvents(prev => [{
        timestamp: new Date().toLocaleTimeString(),
        type: 'SYSTEM',
        message: 'WebSocket connection closed',
        color: 'text-rose-400',
        timeMs: Date.now()
      }, ...prev].slice(0, 50));
    };

    return () => socket.close();
  }, [fetchData, upsertBatch, upsertTask, wsUrl]);

  const toggleAutoMonitor = () => {
    setAutoMonitorEnabled(!autoMonitorEnabled);
    updateConfig('batch_auto_monitor', !autoMonitorEnabled);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200 font-sans">
      {confirmAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 px-4" role="dialog" aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-body">
          <div ref={confirmModalRef} className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 shadow-xl">
            <div className="p-6">
              <h3 id="confirm-title" className="text-lg font-semibold text-white">{confirmAction.title}</h3>
              <p id="confirm-body" className="text-sm text-slate-400 mt-2">{confirmAction.body}</p>
            </div>
            <div className="px-6 pb-6 flex flex-wrap items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={skipDestructiveConfirm}
                  onChange={(e) => setSkipDestructiveConfirm(e.target.checked)}
                  className="accent-indigo-500"
                />
                Don’t ask again
              </label>
              <div className="flex items-center gap-3">
              <button
                onClick={() => setConfirmAction(null)}
                className="px-4 py-2 text-sm font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                onClick={() => confirmHubAction()}
                className="px-4 py-2 text-sm font-semibold text-white bg-rose-600 border border-rose-500 rounded-lg hover:bg-rose-500"
              >
                Confirm
              </button>
              </div>
            </div>
          </div>
        </div>
      )}
      {connectivityOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 px-4" role="dialog" aria-modal="true" aria-labelledby="connectivity-title">
          <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 shadow-xl">
            <div className="p-6 border-b border-slate-800 flex items-start justify-between gap-4">
              <div>
                <h3 id="connectivity-title" className="text-lg font-semibold text-white">Connectivity</h3>
                <p className="text-sm text-slate-400 mt-1">Live connection health, retry controls, and base URLs.</p>
              </div>
              <button
                onClick={() => setConnectivityOpen(false)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <div className="text-xs text-slate-400">API Status</div>
                  <div className="text-white font-semibold">{hubOnline ? 'Online' : 'Offline'}</div>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <div className="text-xs text-slate-400">WebSocket</div>
                  <div className="text-white font-semibold">{wsConnected ? 'Connected' : 'Disconnected'}</div>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700 md:col-span-2">
                  <div className="text-xs text-slate-400">API Base</div>
                  <div className="text-white font-mono break-all">{API_BASE}</div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <button
                  onClick={() => {
                    markRefreshToastPending(true);
                    fetchData();
                  }}
                  className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
                >
                  Retry Now
                </button>
                <div className="flex items-center gap-2">
                  <select
                    value={connectivityDelaySec}
                    onChange={(e) => setConnectivityDelaySec(Number(e.target.value))}
                    className="bg-slate-950 border border-slate-700 rounded px-2 py-2 text-xs text-slate-200"
                  >
                    {[5, 10, 15, 30, 60].map((value) => (
                      <option key={value} value={value}>{value}s</option>
                    ))}
                  </select>
                  <button
                    onClick={() => scheduleConnectivityRetry(connectivityDelaySec)}
                    className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
                  >
                    Schedule Retry
                  </button>
                </div>
                {connectivityCountdown && (
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span>Retry in {connectivityCountdown}</span>
                    <button onClick={cancelConnectivityRetry} className="text-slate-300 hover:text-white">Cancel</button>
                  </div>
                )}
              </div>
              <div className="text-xs text-slate-500">
                Last refresh: {lastRefreshFull || '—'}
              </div>
            </div>
          </div>
        </div>
      )}
      {showDiagnostics && (
        <div className="fixed inset-0 z-50">
          <div className="absolute inset-0 bg-slate-950/70" onClick={() => setShowDiagnostics(false)} />
          <div className="absolute right-0 top-0 h-full w-full max-w-md bg-slate-900 border-l border-slate-800 shadow-xl flex flex-col">
            <div className="p-6 border-b border-slate-800 flex items-start justify-between gap-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Connection Diagnostics</h3>
                <p className="text-sm text-slate-400 mt-1">Health, config, and WebSocket latency checks.</p>
              </div>
              <button
                onClick={() => setShowDiagnostics(false)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="p-6 space-y-4 overflow-y-auto">
              <button
                onClick={() => runDiagnostics()}
                disabled={diagnosticsRunning}
                className="px-4 py-2 text-sm font-semibold text-white bg-indigo-600 border border-indigo-500 rounded-lg hover:bg-indigo-500 disabled:opacity-60"
              >
                {diagnosticsRunning ? 'Running…' : 'Run Diagnostics'}
              </button>
              <div className="grid grid-cols-1 gap-3 text-sm">
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <div className="text-xs text-slate-400">/health</div>
                  <div className="text-white font-semibold">
                    {diagnostics?.healthStatus ?? '—'} {diagnostics?.healthMs !== null ? `· ${diagnostics?.healthMs} ms` : ''}
                  </div>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <div className="text-xs text-slate-400">/config/all</div>
                  <div className="text-white font-semibold">
                    {diagnostics?.configStatus ?? '—'} {diagnostics?.configMs !== null ? `· ${diagnostics?.configMs} ms` : ''}
                  </div>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <div className="text-xs text-slate-400">WebSocket</div>
                  <div className="text-white font-semibold">
                    {diagnostics?.wsStatus ?? '—'} {diagnostics?.wsMs !== null ? `· ${diagnostics?.wsMs} ms` : ''}
                  </div>
                </div>
              </div>
              {diagnostics?.errors && diagnostics.errors.length > 0 && (
                <div className="p-3 bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs rounded-lg">
                  {diagnostics.errors.map((err, idx) => (
                    <p key={`${err}-${idx}`}>{err}</p>
                  ))}
                </div>
              )}
              <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs text-slate-400">Copy-paste report</span>
                  <button onClick={copyDiagnostics} className="text-xs text-slate-300 hover:text-white">Copy</button>
                </div>
                <textarea
                  readOnly
                  value={diagnosticsReport}
                  placeholder="Run diagnostics to generate a report."
                  className="w-full h-40 bg-slate-900 border border-slate-800 rounded px-3 py-2 text-xs text-slate-300 font-mono"
                />
              </div>
              <div className="text-xs text-slate-500">
                Updated: {diagnostics?.updatedAt || '—'}
              </div>
            </div>
          </div>
        </div>
      )}
      {selectedTask && (
        <div className="fixed inset-0 z-50">
          <div className="absolute inset-0 bg-slate-950/70" onClick={() => setSelectedTaskId(null)} />
          <div className="absolute right-0 top-0 h-full w-full max-w-md bg-slate-900 border-l border-slate-800 shadow-xl flex flex-col">
            <div className="p-6 border-b border-slate-800 flex items-start justify-between gap-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Task Details</h3>
                <p className="text-sm text-slate-400 mt-1">{selectedTask.title}</p>
              </div>
              <button
                onClick={() => setSelectedTaskId(null)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="p-6 space-y-4 overflow-y-auto">
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400">Task ID</p>
                <p className="text-sm text-white font-mono break-all">{selectedTask.id}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    onClick={() => copyCommand('Task ID', selectedTask.id)}
                    className="px-3 py-1.5 text-xs font-semibold text-slate-200 bg-slate-900 border border-slate-700 rounded"
                  >
                    Copy ID
                  </button>
                  <button
                    onClick={openGuildBoard}
                    className="px-3 py-1.5 text-xs font-semibold text-slate-200 bg-slate-900 border border-slate-700 rounded"
                  >
                    Open Guild Board
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Status</p>
                  <StatusBadge status={selectedTask.status} />
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Priority</p>
                  <p className="text-white">{selectedTask.priority}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Assignee</p>
                  <p className="text-white">{selectedTask.assignee || '—'}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Updated</p>
                  <p className="text-white">{selectedTask.updated}</p>
                  <p className="text-[10px] text-slate-500">{formatAgeFromMs(parseDateValue(selectedTask.updated) ?? undefined)}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Execution Mode</p>
                  <p className="text-white">{formatExecutionMode(selectedTask.execution_mode)}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Approvals</p>
                  <p className="text-white">{formatApprovalSummary(selectedTask.approvals)}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Preferred Role</p>
                  <p className="text-white">{selectedTask.preferred_role || '-'}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Domain</p>
                  <p className="text-white">{selectedTask.domain || '-'}</p>
                </div>
              </div>
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div>
                    <p className="text-xs text-slate-400">Guild Editable Fields</p>
                    <p className="text-[11px] text-slate-500">Changes sync to ACTIVE_TASKS.md</p>
                  </div>
                  <button
                    onClick={() => {
                      if (!selectedTask) return;
                      setTaskEditDraft({
                        title: selectedTask.title || '',
                        status: selectedTask.status || '',
                        priority: selectedTask.priority || '',
                        assignee: selectedTask.assignee === '-' ? '' : (selectedTask.assignee || ''),
                        depends_on: selectedTask.depends_on === '-' ? '' : (selectedTask.depends_on || ''),
                        execution_mode: selectedTask.execution_mode || '',
                        approvals: selectedTask.approvals || '',
                        preferred_role: selectedTask.preferred_role || '',
                        domain: selectedTask.domain || '',
                      });
                      setDependencyInput('');
                      setDependencyHighlight(0);
                      setDependencyInputFocused(false);
                      setTaskUpdateError(null);
                    }}
                    className="text-xs text-slate-400 hover:text-white"
                  >
                    Reset
                  </button>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400 mb-3">
                  <span className="uppercase tracking-wide text-slate-500">Quick Actions</span>
                  <button
                    onClick={() => setTaskEditDraft(prev => ({ ...prev, status: 'Queued' }))}
                    className="px-2 py-1 rounded border border-slate-700 text-slate-300 hover:text-white"
                  >
                    Queue
                  </button>
                  <button
                    onClick={() => setTaskEditDraft(prev => ({ ...prev, status: 'Blocked' }))}
                    className="px-2 py-1 rounded border border-slate-700 text-slate-300 hover:text-white"
                  >
                    Block
                  </button>
                  <button
                    onClick={() => setTaskEditDraft(prev => ({ ...prev, status: 'Error' }))}
                    className="px-2 py-1 rounded border border-slate-700 text-slate-300 hover:text-white"
                  >
                    Error
                  </button>
                  <button
                    onClick={() => startTaskExecution(selectedTask.id)}
                    disabled={selectedTask.status !== 'Queued' || taskActionBusyId === selectedTask.id}
                    className="px-2 py-1 rounded border border-emerald-500/30 text-emerald-200 hover:text-white disabled:opacity-60"
                  >
                    {taskActionBusyId === selectedTask.id ? 'Starting…' : 'Start'}
                  </button>
                  <button
                    onClick={() => completeTaskExecution(selectedTask.id)}
                    disabled={selectedTask.status !== 'In Progress' || taskActionBusyId === selectedTask.id}
                    className="px-2 py-1 rounded border border-emerald-500/30 text-emerald-200 hover:text-white disabled:opacity-60"
                  >
                    {taskActionBusyId === selectedTask.id ? 'Completing…' : 'Done'}
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="col-span-2">
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Title</label>
                    <input
                      value={taskEditDraft.title}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, title: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Status</label>
                    <select
                      value={taskEditDraft.status}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, status: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    >
                      {TASK_STATUS_OPTIONS.map((status) => (
                        <option key={`edit-status-${status}`} value={status}>{status}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Priority</label>
                    <select
                      value={taskEditDraft.priority}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, priority: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    >
                      {TASK_PRIORITY_OPTIONS.map((priority) => (
                        <option key={`edit-priority-${priority}`} value={priority}>{priority}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Assignee</label>
                    <input
                      value={taskEditDraft.assignee}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, assignee: event.target.value }))}
                      placeholder="Unassigned"
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="flex items-center gap-2 text-[10px] uppercase tracking-wide text-slate-500 mb-1">
                      Depends On
                      {dependencyValidation && dependencyValidation.ids.length > 0 && (
                        hasDependencyIssues
                          ? (
                            <span
                              title={dependencyIssueSummary || 'Dependency issues detected'}
                              className="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300"
                            >
                              Issues
                            </span>
                          )
                          : (
                            <span
                              title="Dependencies satisfied"
                              className="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300"
                            >
                              OK
                            </span>
                          )
                      )}
                    </label>
                    <div className="relative">
                      <div className="flex flex-wrap items-center gap-1 rounded bg-slate-900 border border-slate-700 px-2 py-1">
                        {dependencyList.map((depId) => (
                          <span
                            key={`dep-chip-${depId}`}
                            className="flex items-center gap-1 rounded-full bg-slate-800 border border-slate-700 px-2 py-0.5 text-[11px] text-slate-200"
                          >
                            {depId}
                            <button
                              onClick={() => removeDependency(depId)}
                              className="text-slate-400 hover:text-white"
                            >
                              ×
                            </button>
                          </span>
                        ))}
                        <input
                          value={dependencyInput}
                          onChange={(event) => {
                            setDependencyInput(event.target.value);
                            setDependencyHighlight(0);
                          }}
                          onFocus={() => setDependencyInputFocused(true)}
                          onBlur={() => {
                            if (dependencyInput.trim()) {
                              addDependencies(parseDepends(dependencyInput));
                            }
                            setDependencyInputFocused(false);
                          }}
                          onKeyDown={(event) => {
                            if (event.key === 'ArrowDown') {
                              event.preventDefault();
                              setDependencyHighlight((prev) => (
                                dependencySuggestions.length === 0
                                  ? 0
                                  : Math.min(prev + 1, dependencySuggestions.length - 1)
                              ));
                              return;
                            }
                            if (event.key === 'ArrowUp') {
                              event.preventDefault();
                              setDependencyHighlight((prev) => Math.max(prev - 1, 0));
                              return;
                            }
                            if (event.key === 'Enter') {
                              event.preventDefault();
                              if (dependencySuggestions.length > 0) {
                                const choice = dependencySuggestions[Math.min(dependencyHighlight, dependencySuggestions.length - 1)];
                                addDependency(choice);
                                return;
                              }
                              if (dependencyInput.trim()) {
                                addDependencies(parseDepends(dependencyInput));
                              }
                              return;
                            }
                            if (event.key === 'Backspace' && !dependencyInput && dependencyList.length > 0) {
                              removeDependency(dependencyList[dependencyList.length - 1]);
                            }
                          }}
                          placeholder={dependencyList.length ? '' : 'Add dependency'}
                          className="flex-1 min-w-[110px] bg-transparent outline-none text-xs text-slate-200 placeholder:text-slate-600"
                        />
                      </div>
                      {dependencyInputFocused && dependencySuggestions.length > 0 && (
                        <div className="absolute left-0 right-0 z-10 mt-1 max-h-40 overflow-auto rounded border border-slate-700 bg-slate-950 text-xs">
                          {dependencySuggestions.slice(0, 8).map((taskId, index) => (
                            <button
                              key={`dep-option-${taskId}`}
                              onMouseDown={(event) => {
                                event.preventDefault();
                                addDependency(taskId);
                              }}
                              onMouseEnter={() => setDependencyHighlight(index)}
                              className={`w-full text-left px-2 py-1 ${
                                index === dependencyHighlight
                                  ? 'bg-slate-800 text-white'
                                  : 'text-slate-300 hover:text-white'
                              }`}
                            >
                              {taskId}
                            </button>
                          ))}
                          {dependencySuggestions.length > 8 && (
                            <div className="px-2 py-1 text-[10px] text-slate-500">
                              +{dependencySuggestions.length - 8} more
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                    {dependencyValidation && dependencyValidation.ids.length > 0 && (
                      <div className="mt-1 space-y-1 text-[10px]">
                        {dependencyValidation.self.length > 0 && (
                          <p className="text-rose-400">Self dependency: {dependencyValidation.self.join(', ')}</p>
                        )}
                        {dependencyValidation.duplicates.length > 0 && (
                          <p className="text-amber-400">Duplicate dependencies: {dependencyValidation.duplicates.join(', ')}</p>
                        )}
                        {dependencyValidation.missing.length > 0 && (
                          <p className="text-rose-400">Missing tasks: {dependencyValidation.missing.join(', ')}</p>
                        )}
                        {dependencyValidation.blocked.length > 0 && (
                          <p className="text-amber-300">
                            Blocked by: {dependencyValidation.blocked.map((item) => `${item.id} (${item.status})`).join(', ')}
                          </p>
                        )}
                        {dependencyValidation.blocked.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              onClick={() => setSelectedTaskId(dependencyValidation.blocked[0].id)}
                              className="px-2 py-1 rounded border border-amber-500/30 text-amber-200 hover:text-white"
                            >
                              Open first blocker
                            </button>
                            {dependencyValidation.blocked.map((item) => (
                              <button
                                key={`blocker-${item.id}`}
                                onClick={() => setSelectedTaskId(item.id)}
                                className="px-2 py-1 rounded border border-slate-700 text-slate-300 hover:text-white"
                              >
                                {item.id}
                              </button>
                            ))}
                          </div>
                        )}
                        {dependencyValidation.self.length === 0 &&
                          dependencyValidation.duplicates.length === 0 &&
                          dependencyValidation.missing.length === 0 &&
                          dependencyValidation.blocked.length === 0 && (
                            <p className="text-emerald-400">Dependencies satisfied.</p>
                          )}
                      </div>
                    )}
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Execution Mode</label>
                    <input
                      value={taskEditDraft.execution_mode}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, execution_mode: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Preferred Role</label>
                    <input
                      value={taskEditDraft.preferred_role}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, preferred_role: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Domain</label>
                    <input
                      value={taskEditDraft.domain}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, domain: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                  <div className="col-span-2">
                    <label className="block text-[10px] uppercase tracking-wide text-slate-500 mb-1">Approvals</label>
                    <input
                      value={taskEditDraft.approvals}
                      onChange={(event) => setTaskEditDraft(prev => ({ ...prev, approvals: event.target.value }))}
                      className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                    />
                  </div>
                </div>
                {taskUpdateError && (
                  <p className="mt-2 text-[11px] text-rose-400">Update failed: {taskUpdateError}</p>
                )}
                <div className="mt-3 flex items-center gap-2">
                  <button
                    onClick={applyTaskUpdate}
                    disabled={taskUpdateBusy || hasDependencyIssues}
                    className="px-3 py-2 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded-lg hover:bg-emerald-500/20 disabled:opacity-60"
                  >
                    {taskUpdateBusy ? 'Saving…' : hasDependencyIssues ? 'Fix Dependencies' : 'Save Changes'}
                  </button>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => copyCommand('Task ID', selectedTask.id)}
                  className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
                >
                  Copy ID
                </button>
                <button
                  onClick={() => toggleTaskPin(selectedTask.id)}
                  className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
                >
                  {pinnedTaskIds.includes(selectedTask.id) ? 'Unpin' : 'Pin'}
                </button>
              </div>
              <div className="p-3 bg-slate-800/40 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400 mb-2">Execute Gate</p>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => requestExecuteGate(selectedTask.id)}
                    className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700"
                  >
                    Request Execute Gate
                  </button>
                  {selectedTask.status === 'Queued' && (
                    <button
                      onClick={() => startTaskExecution(selectedTask.id)}
                      disabled={taskActionBusyId === selectedTask.id}
                      className="px-3 py-2 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded-lg hover:bg-emerald-500/20 disabled:opacity-60"
                    >
                      {taskActionBusyId === selectedTask.id ? 'Starting…' : 'Start Execution'}
                    </button>
                  )}
                  {selectedTask.status === 'In Progress' && (
                    <button
                      onClick={() => completeTaskExecution(selectedTask.id)}
                      disabled={taskActionBusyId === selectedTask.id}
                      className="px-3 py-2 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded-lg hover:bg-emerald-500/20 disabled:opacity-60"
                    >
                      {taskActionBusyId === selectedTask.id ? 'Completing…' : 'Mark Done'}
                    </button>
                  )}
                </div>
                {hasPendingApproval(selectedTask.approvals) && (
                  <p className="mt-2 text-[10px] text-amber-300">Pending approval required before execution.</p>
                )}
              </div>
              {selectedTaskApprovals.length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs text-slate-400">Approvals</p>
                  {selectedTaskApprovals.map((approval) => (
                    <div key={approval.approval_id} className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-slate-300">{approval.gate}</span>
                        <span className="text-slate-400">{approval.status}</span>
                      </div>
                      {approval.status === 'pending' && (
                        <div className="mt-2 space-y-2">
                          <input
                            value={approvalNotes[approval.approval_id] || ''}
                            onChange={(event) =>
                              setApprovalNotes((prev) => ({
                                ...prev,
                                [approval.approval_id]: event.target.value
                              }))
                            }
                            placeholder="Optional note"
                            className="w-full rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs text-slate-200"
                          />
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => approveTaskApproval(approval.approval_id, approvalNotes[approval.approval_id])}
                              className="px-2 py-1 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded"
                            >
                              Approve
                            </button>
                            <button
                              onClick={() => rejectTaskApproval(approval.approval_id, approvalNotes[approval.approval_id])}
                              className="px-2 py-1 text-xs font-semibold text-amber-200 bg-amber-500/10 border border-amber-500/30 rounded"
                            >
                              Reject
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
      {selectedAgent && (
        <div className="fixed inset-0 z-50">
          <div className="absolute inset-0 bg-slate-950/70" onClick={() => setSelectedAgent(null)} />
          <div className="absolute right-0 top-0 h-full w-full max-w-md bg-slate-900 border-l border-slate-800 shadow-xl flex flex-col">
            <div className="p-6 border-b border-slate-800 flex items-start justify-between gap-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Agent Details</h3>
                <p className="text-sm text-slate-400 mt-1">{selectedAgent.agent_name}</p>
              </div>
              <button
                onClick={() => setSelectedAgent(null)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="p-6 space-y-4 overflow-y-auto">
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400">Session</p>
                <p className="text-sm text-white font-mono break-all">{selectedAgent.session_id}</p>
                <button
                  onClick={() => copyCommand('Session ID', selectedAgent.session_id)}
                  className="mt-2 text-xs text-slate-300 hover:text-white"
                >
                  Copy Session ID
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Current Task</p>
                  <p className="text-white">{selectedAgent.current_task || 'Idle'}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                  <p className="text-xs text-slate-400">Active Tasks</p>
                  <p className="text-white">{selectedAgent.active_tasks}</p>
                </div>
                <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700 col-span-2">
                  <p className="text-xs text-slate-400">Last Activity</p>
                  <p className="text-white">{selectedAgent.last_activity || '—'}</p>
                </div>
              </div>
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400 mb-2">Capabilities</p>
                <div className="flex flex-wrap gap-2 text-xs">
                  {selectedAgent.capabilities?.strengths?.map(item => (
                    <span key={`cap-${item}`} className="px-2 py-1 rounded-full bg-slate-700 text-slate-300">{item}</span>
                  ))}
                  {selectedAgent.capabilities?.languages?.map(item => (
                    <span key={`lang-${item}`} className="px-2 py-1 rounded-full bg-slate-700 text-slate-300">{item}</span>
                  ))}
                  {selectedAgent.capabilities?.best_for?.map(item => (
                    <span key={`best-${item}`} className="px-2 py-1 rounded-full bg-slate-700 text-slate-300">{item}</span>
                  ))}
                  {!selectedAgent.capabilities?.strengths?.length &&
                    !selectedAgent.capabilities?.languages?.length &&
                    !selectedAgent.capabilities?.best_for?.length && (
                      <span className="text-slate-500">No capabilities reported.</span>
                    )}
                </div>
              </div>
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400 mb-2">Recent Tool Calls</p>
                <p className="text-xs text-slate-500">No recent tool call data available.</p>
              </div>
              <div className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <p className="text-xs text-slate-400 mb-2">Last Message</p>
                <p className="text-xs text-slate-500">Message stream not connected.</p>
              </div>
            </div>
          </div>
        </div>
      )}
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
      {copyNotice && (
        <div className="fixed bottom-6 right-6 z-50">
          <div className="px-4 py-2 rounded-lg shadow-lg text-xs font-semibold bg-slate-900 border border-emerald-500/40 text-emerald-200">
            {copyNotice}
          </div>
        </div>
      )}
      {/* Sidebar */}
      <aside className="fixed left-0 top-0 h-full w-64 bg-slate-900 border-r border-slate-800 p-4">
        <div className="flex items-center gap-3 mb-8 px-2">
          <div className="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">AAS Hub</h1>
            <div className="mt-2 flex flex-col gap-1">
              <div className="flex items-center gap-2">
                {(() => {
                  const badge = statusBadge(hubHealthStatus);
                  const pulseClass =
                    apiPulse === 'ok'
                      ? 'animate-pulse-soft-ok'
                      : apiPulse === 'warn'
                        ? 'animate-pulse-soft-warn'
                        : apiPulse === 'error'
                          ? 'animate-pulse-soft-error'
                          : '';
                  return (
                    <button
                      type="button"
                      onClick={() => setConnectivityOpen(true)}
                      className={`inline-flex w-fit items-center gap-2 px-2 py-1 rounded border text-[10px] uppercase tracking-wide ${badge.className} ${pulseClass}`}
                      title="Connectivity details"
                    >
                      API {badge.label}
                    </button>
                  );
                })()}
                <button
                  onClick={() => {
                    if (reconnectBusy) return;
                    setReconnectBusy(true);
                    markRefreshToastPending(true);
                    fetchData();
                    setToast({ message: 'Reconnecting…', color: 'bg-slate-800' });
                    setTimeout(() => {
                      setToast(null);
                      setReconnectBusy(false);
                    }, 1500);
                  }}
                  className="text-[10px] text-slate-300 hover:text-white inline-flex items-center gap-1"
                  title="Reconnect (R)"
                >
                  <Loader2 className={`w-3 h-3 ${reconnectBusy ? 'animate-spin' : 'opacity-60'}`} />
                  Reconnect
                </button>
                <button
                  onClick={() => setShowDiagnostics(true)}
                  className="text-[10px] text-slate-300 hover:text-white inline-flex items-center gap-1"
                  title="Connection diagnostics"
                >
                  <Clock className="w-3 h-3 opacity-60" />
                  Diagnostics
                </button>
                {showLastRefresh && lastRefreshAt && (
                  <span
                    key={refreshTick}
                    className="text-[10px] text-slate-500 transition-opacity duration-700 inline-flex items-center gap-1"
                    title={lastRefreshFull || undefined}
                  >
                    <CheckCircle2 className={`w-3 h-3 text-emerald-400 ${refreshCheckPulse ? 'animate-check-flash' : ''}`} />
                    Updated {lastRefreshAt}{lastRefreshText ? ` · ${lastRefreshText}` : ''}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 text-[10px] text-slate-500">
                <span className="truncate" title={API_BASE}>Base: {API_BASE}</span>
                <button
                  onClick={() => copyCommand('API base', API_BASE)}
                  className="text-[10px] text-slate-300 hover:text-white"
                >
                  Copy
                </button>
              </div>
            </div>
          </div>
        </div>

        <nav className="space-y-1">
          <NavItem icon={<LayoutDashboard size={20} />} label="Overview" active={activeTab === 'overview'} onClick={() => setActiveTab('overview')} />
          <NavItem icon={<Compass size={20} />} label="Control Center" active={activeTab === 'control-center'} onClick={() => setActiveTab('control-center')} />
          <NavItem icon={<ListTodo size={20} />} label="Task Board" active={activeTab === 'tasks'} onClick={() => setActiveTab('tasks')} />
          <NavItem icon={<Activity size={20} />} label="Fleet Health" active={activeTab === 'health'} onClick={() => setActiveTab('health')} />
          <NavItem icon={<Terminal size={20} />} label="Live Console" active={activeTab === 'console'} onClick={() => setActiveTab('console')} />
          <NavItem icon={<Zap size={20} />} label="Batch Operations" active={activeTab === 'batch'} onClick={() => setActiveTab('batch')} />
          <NavItem icon={<Zap size={20} />} label="Optimization" active={activeTab === 'optimization'} onClick={() => setActiveTab('optimization')} />
          <NavItem icon={<Gamepad2 size={20} />} label="Game Automation" active={activeTab === 'game-automation'} onClick={() => setActiveTab('game-automation')} />
          <NavItem icon={<Server size={20} />} label="Systems" active={activeTab === 'systems'} onClick={() => setActiveTab('systems')} />
          <NavItem icon={<Github size={20} />} label="GitHub Jobs" active={activeTab === 'github'} onClick={() => setActiveTab('github')} />
          <NavItem icon={<Shield size={20} />} label="Stability" active={activeTab === 'stability'} onClick={() => setActiveTab('stability')} />
          <div className="pt-4 mt-4 border-t border-slate-800">
            <NavItem icon={<Shield size={20} />} label="Security" active={activeTab === 'security'} onClick={() => setActiveTab('security')} />
            <NavItem icon={<Settings size={20} />} label="Settings" active={activeTab === 'settings'} onClick={() => setActiveTab('settings')} />
          </div>
        </nav>

        <div className="absolute bottom-4 left-4 right-4 p-3 bg-slate-800/50 rounded-xl border border-slate-700/50">
          {authToken ? (
            <div className="flex items-center gap-3 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-3 py-2">
              <div className="w-9 h-9 rounded-full bg-slate-900/60 flex items-center justify-center border border-emerald-500/30 overflow-hidden">
                {authUser?.avatar_url ? (
                  <img src={authUser.avatar_url} alt="GitHub avatar" className="w-full h-full object-cover" />
                ) : (
                  <Github className="w-5 h-5 text-emerald-200" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-white">
                  {authUser?.name || authUser?.login || 'Signed in'}
                </p>
                <p className="text-[10px] text-emerald-200/80 truncate">
                  {authUser?.email || 'GitHub connected'}
                </p>
              </div>
              <button
                type="button"
                onClick={clearAuthSession}
                className="text-[10px] text-emerald-100/80 hover:text-white"
              >
                Sign out
              </button>
            </div>
          ) : (
            <button
              type="button"
              title="Sign in with GitHub"
              onClick={handleGithubLogin}
              disabled={githubLoginBusy}
              className="w-full flex items-center gap-3 rounded-lg border border-slate-700/60 bg-slate-900/60 px-3 py-2 text-left hover:border-indigo-500/40 hover:bg-slate-900/80 transition disabled:opacity-60 disabled:cursor-not-allowed"
            >
              <div className="w-9 h-9 rounded-full bg-slate-900/60 flex items-center justify-center border border-slate-700/60">
                <Github className="w-5 h-5 text-slate-200" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-white">
                  {githubLoginBusy ? 'Opening GitHub…' : 'Sign in with GitHub'}
                </p>
                <p className="text-[10px] text-slate-400 truncate">
                  {githubLoginBusy ? 'Launching OAuth flow' : 'Connect your GitHub account'}
                </p>
              </div>
            </button>
          )}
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
            <button
              onClick={() => setFocusMode(prev => !prev)}
              className={`px-3 py-2 border rounded-lg text-xs font-semibold ${focusMode ? 'bg-indigo-500/20 text-indigo-200 border-indigo-500/30' : 'bg-slate-800 border-slate-700 text-slate-300'}`}
            >
              Focus Mode {focusMode ? 'On' : 'Off'}
            </button>
            <div className={`px-4 py-2 border rounded-lg flex items-center gap-2 ${wsConnected ? 'bg-emerald-500/10 border-emerald-500/20' : 'bg-rose-500/10 border-rose-500/20'}`}>
              <div className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`} />
              <div className="flex flex-col">
                <span className={`text-sm font-medium ${wsConnected ? 'text-emerald-400' : 'text-rose-400'}`}>{wsConnected ? 'Live Updates' : 'Reconnecting...'}</span>
                {lastWsConnectedAt && (
                  <span className="text-[10px] text-slate-400">Last connect {lastWsConnectedAt}</span>
                )}
              </div>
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
        <div className="mb-6">
          <div className="flex items-center justify-between">
            <div className="text-xs uppercase tracking-wide text-slate-500">Activity Heatline (last 60m)</div>
            <div className="text-[10px] text-slate-500">{events.length} events</div>
          </div>
          <div className="mt-2 flex items-end gap-1 h-10">
            {heatlineBuckets.map((count, idx) => {
              const height = Math.max(4, Math.min(32, count * 4));
              const intensity = count > 6 ? 'bg-emerald-400' : count > 3 ? 'bg-amber-400' : 'bg-slate-600';
              return (
                <div
                  key={`heat-${idx}`}
                  className={`flex-1 rounded-sm ${intensity}`}
                  style={{ height }}
                  title={`${count} events`}
                />
              );
            })}
          </div>
        </div>
        <div className="sticky top-6 z-30 mb-8">
          <div className="flex flex-wrap items-center gap-3 bg-slate-900/90 border border-slate-800 rounded-2xl px-4 py-3 shadow-lg backdrop-blur">
            <span className="text-xs uppercase tracking-wide text-slate-500">Quick Ops</span>
            {isDesktop && (
              <>
                <button
                  onClick={() => runHubAction('hub_start', 'Hub start')}
                  disabled={hubActionBusy}
                  className="px-3 py-2 text-xs font-semibold text-white bg-emerald-600 border border-emerald-500 rounded-lg hover:bg-emerald-500 transition disabled:opacity-60"
                >
                  Start Hub
                </button>
                <button
                  onClick={() => runHubAction('hub_stop', 'Hub stop')}
                  disabled={hubActionBusy}
                  className="px-3 py-2 text-xs font-semibold text-white bg-rose-600 border border-rose-500 rounded-lg hover:bg-rose-500 transition disabled:opacity-60"
                >
                  Stop Hub
                </button>
                <button
                  onClick={() => openLogsDir()}
                  className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
                >
                  Open Logs
                </button>
              </>
            )}
            <button
              onClick={() => {
                markRefreshToastPending(true);
                fetchData();
              }}
              className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
            >
              Refresh
            </button>
          </div>
        </div>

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

        {activeTab === 'control-center' && (
          <ControlCenterTab
            apiBase={API_BASE}
            controlLinks={controlLinks}
            registryNodes={registry.nodes}
            registryStatus={registry.status}
            registryError={registry.error}
            registryCapabilityEntries={registryCapabilityEntries}
            capabilityProviderEntries={capabilityProviderEntries}
            capabilityProviderSummary={registry.providerSummary}
            projectShellEntries={projectShellEntries}
            capabilityName={capabilityName}
            capabilityProvider={capabilityProvider}
            capabilityArgs={capabilityArgs}
            capabilityError={capabilityError}
            capabilityResult={capabilityResult}
            capabilityBusy={capabilityBusy}
            onCapabilityNameChange={setCapabilityName}
            onCapabilityProviderChange={setCapabilityProvider}
            onCapabilityArgsChange={setCapabilityArgs}
            onInvokeCapability={invokeCapability}
            onClearCapability={() => {
              setCapabilityResult(null);
              setCapabilityError(null);
            }}
            uiImageAutoRefresh={uiImageAutoRefresh}
            uiImageIntervalSec={uiImageIntervalSec}
            onUiImageAutoRefreshChange={setUiImageAutoRefresh}
            onUiImageIntervalChange={setUiImageIntervalSec}
            onUiImageRefresh={loadUiImages}
            onUiImageCapture={captureUiAudit}
            uiImageCaptureBusy={uiImageCaptureBusy}
            uiImageCaptureError={uiImageCaptureError}
            uiImageCaptureResult={uiImageCaptureResult}
            uiImages={uiImages}
            uiImageError={uiImageError}
            pluginCommandId={pluginCommandId}
            pluginCommandName={pluginCommandName}
            pluginCommandArgs={pluginCommandArgs}
            pluginCommandError={pluginCommandError}
            pluginCommandResult={pluginCommandResult}
            pluginCommandBusy={pluginCommandBusy}
            onPluginCommandIdChange={setPluginCommandId}
            onPluginCommandNameChange={setPluginCommandName}
            onPluginCommandArgsChange={setPluginCommandArgs}
            onInvokePluginCommand={invokePluginCommand}
            onClearPluginCommand={() => {
              setPluginCommandResult(null);
              setPluginCommandError(null);
            }}
            onOpenLink={openControlLink}
            resolveUiImageUrl={resolveUiImageUrl}
            formatMaybe={formatMaybe}
            allowScreenshots={Boolean(config?.allow_screenshots)}
            selfReviewEnabled={Boolean(config?.self_review_enabled)}
          />
        )}

        {activeTab === 'overview' && (
          <OverviewTab
            focusMode={focusMode}
            onboardingDismissed={onboardingDismissed}
            onboardingSteps={onboardingSteps}
            onboardingComplete={onboardingComplete}
            dismissOnboarding={dismissOnboarding}
            isDesktop={isDesktop}
            runHubAction={runHubAction}
            hubActionBusy={hubActionBusy}
            hubActionLabel={hubActionLabel}
            markRefreshToastPending={markRefreshToastPending}
            fetchData={fetchData}
            isLoading={isLoading}
            isRefreshing={isRefreshing}
            copyAllCommands={copyAllCommands}
            setActiveTab={setActiveTab}
            statusBadge={statusBadge}
            hubHealthStatus={hubHealthStatus}
            hubConfigStatus={hubConfigStatus}
            apiBase={API_BASE}
            apiBaseOverride={apiBaseOverride}
            copyCommand={copyCommand}
            dataErrors={dataErrors}
            health={health}
            healthTrend={healthTrend}
            agents={agents}
            errorBudget={errorBudget}
            queuedSlaBreaches={queuedSlaBreaches}
            taskSlaHours={TASK_SLA_HOURS}
            allActiveTasks={allActiveTasks}
            viewedTasks={viewedTasks}
            panelUpdatedAt={panelUpdatedAt}
            refreshTasksOnly={refreshTasksOnly}
            formatAgeFromMs={formatAgeFromMs}
            StatCard={StatCard}
            StatusBadge={StatusBadge}
            StaleBadge={StaleBadge}
            minutesSince={minutesSince}
            formatExecutionMode={formatExecutionMode}
            formatApprovalSummary={formatApprovalSummary}
            eventPresets={eventPresets}
            applyEventPreset={applyEventPreset}
            saveEventPreset={saveEventPreset}
            eventFilter={eventFilter}
            setEventFilter={setEventFilter}
            filteredEvents={filteredEvents}
            sessionTimeline={sessionTimeline}
            whatsNewItems={WHATS_NEW_ITEMS}
          />
        )}

        {activeTab === 'github' && (
          <div className="space-y-6">
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Recent GitHub Jobs ({githubJobs.length})</h3>
                  <p className="text-sm text-slate-400">Webhook/poller events processed through GitHub App pipeline</p>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="text-slate-500">Updated {formatAgeFromMs(panelUpdatedAt.github)}</span>
                  <button
                    onClick={() => refreshGithubOnly()}
                    className="text-xs text-slate-300 hover:text-white"
                  >
                    Retry
                  </button>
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
          <TasksTab
            isDesktop={isDesktop}
            dataErrors={dataErrors}
            guildStatus={guildStatus}
            queuedSlaBreaches={queuedSlaBreaches}
            taskSlaHours={TASK_SLA_HOURS}
            taskView={taskView}
            setTaskView={setTaskView}
            taskSearch={taskSearch}
            setTaskSearch={setTaskSearch}
            taskSort={taskSort}
            setTaskSort={setTaskSort}
            taskDensity={taskDensity}
            setTaskDensity={setTaskDensity}
            taskStatusFilter={taskStatusFilter}
            setTaskStatusFilter={setTaskStatusFilter}
            taskStatusOptions={TASK_STATUS_OPTIONS}
            defaultTaskStatusFilter={DEFAULT_TASK_STATUS_FILTER}
            activeTasks={activeTasks}
            completedTasks={completedTasks}
            filteredTasks={filteredTasks}
            pinnedTasks={pinnedTasks}
            pinnedTaskIds={pinnedTaskIds}
            setPinnedTaskIds={setPinnedTaskIds}
            selectedTaskIds={selectedTaskIds}
            selectedTaskList={selectedTaskList}
            allActiveSelected={allActiveSelected}
            toggleSelectAllActive={toggleSelectAllActive}
            toggleTaskSelection={toggleTaskSelection}
            toggleTaskPin={toggleTaskPin}
            setSelectedTaskId={setSelectedTaskId}
            copyCommand={copyCommand}
            pinSelectedTasks={pinSelectedTasks}
            copySelectedTasks={copySelectedTasks}
            clearTaskSelection={clearTaskSelection}
            showCompletedTasks={showCompletedTasks}
            setShowCompletedTasks={setShowCompletedTasks}
            taskHeaderPadding={taskHeaderPadding}
            taskRowPadding={taskRowPadding}
            taskRowText={taskRowText}
            taskSubText={taskSubText}
            taskStatusCounts={taskStatusCounts}
            formatExecutionMode={formatExecutionMode}
            formatApprovalSummary={formatApprovalSummary}
            minutesSince={minutesSince}
            formatAgeFromMs={formatAgeFromMs}
            panelUpdatedAt={panelUpdatedAt}
            refreshTasksOnly={refreshTasksOnly}
            exportTasksView={exportTasksView}
            StatusBadge={StatusBadge}
            StaleBadge={StaleBadge}
            onOpenGuildBoard={openGuildBoard}
            onStartTask={startTaskExecution}
            onCompleteTask={completeTaskExecution}
            taskActionBusyId={taskActionBusyId}
            isLoading={isLoading}
          />
        )}

        {activeTab === 'console' && (
          <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
            <div className="p-6 border-b border-slate-800 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <Terminal className="text-sky-400" size={24} />
                  <h3 className="text-lg font-semibold text-white">Live Console Stream</h3>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <div className={`w-2 h-2 rounded-full ${consolePaused ? 'bg-amber-400' : 'bg-emerald-500 animate-pulse'}`} />
                  <span className={`text-xs font-bold ${consolePaused ? 'text-amber-300' : 'text-emerald-400'}`}>
                    {consolePaused ? 'PAUSED' : 'LIVE'}
                  </span>
                  {consolePaused && newEventsWhilePaused > 0 && (
                    <span className="text-[10px] text-amber-200">+{newEventsWhilePaused} new</span>
                  )}
                  <button
                    onClick={toggleConsolePause}
                    className="px-2 py-1 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded hover:bg-slate-700"
                  >
                    {consolePaused ? 'Resume' : 'Pause'}
                  </button>
                  <button
                    onClick={() => setConsoleFollow(prev => !prev)}
                    className={`px-2 py-1 text-xs font-semibold border rounded ${
                      consoleFollow ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'
                    }`}
                  >
                    Follow {consoleFollow ? 'On' : 'Off'}
                  </button>
                  <button
                    onClick={() => setConsoleGrouped(prev => !prev)}
                    className={`px-2 py-1 text-xs font-semibold border rounded ${
                      consoleGrouped ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'
                    }`}
                  >
                    Group {consoleGrouped ? 'On' : 'Off'}
                  </button>
                  <button
                    onClick={exportConsoleEvents}
                    className="px-2 py-1 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded hover:bg-slate-700"
                  >
                    Export
                  </button>
                  <button
                    onClick={clearConsoleView}
                    className="px-2 py-1 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded hover:bg-slate-700"
                  >
                    Clear
                  </button>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-[10px]">
                {eventPresets.map((preset) => (
                  <button
                    key={`${preset.name}-console`}
                    onClick={() => applyEventPreset(preset)}
                    className="px-2 py-1 text-[10px] font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded"
                  >
                    {preset.name}
                  </button>
                ))}
                <button
                  onClick={saveEventPreset}
                  className="px-2 py-1 text-[10px] font-semibold text-slate-300 border border-slate-700 rounded hover:text-white"
                >
                  Save Preset
                </button>
                <div className="flex flex-wrap gap-2 ml-auto">
                  {Object.keys(eventFilter).map((key) => (
                    <button
                      key={`${key}-console`}
                      onClick={() => setEventFilter(prev => ({ ...prev, [key]: !prev[key] }))}
                      className={`px-2 py-1 rounded border uppercase tracking-wide ${eventFilter[key] ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-500 border-slate-700'}`}
                    >
                      {key}
                    </button>
                  ))}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <input
                  type="text"
                  value={consoleSearch}
                  onChange={(e) => setConsoleSearch(e.target.value)}
                  placeholder="Search console events..."
                  className="flex-1 min-w-[200px] bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 placeholder:text-slate-600"
                />
                <select
                  value={consoleRange}
                  onChange={(e) => setConsoleRange(e.target.value as '15m' | '1h' | '24h' | 'all')}
                  className="bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                >
                  <option value="15m">Last 15m</option>
                  <option value="1h">Last 1h</option>
                  <option value="24h">Last 24h</option>
                  <option value="all">All</option>
                </select>
                <span className="ml-auto text-[11px] text-slate-500">
                  {consoleDisplayEvents.length} event{consoleDisplayEvents.length === 1 ? '' : 's'}
                </span>
              </div>
            </div>
            <div ref={consoleContainerRef} className="p-6 bg-slate-950 overflow-auto" style={{ maxHeight: '70vh' }}>
              {consoleDisplayEvents.length === 0 ? (
                <div className="text-center py-12">
                  <Terminal className="mx-auto text-slate-600 mb-4" size={48} />
                  <p className="text-slate-500 italic">Waiting for events...</p>
                  <p className="text-xs text-slate-600 mt-2">WebSocket connected to {wsUrl}</p>
                </div>
              ) : (
                <div className="space-y-2 font-mono text-sm">
                  {consoleDisplayEvents.map((entry, idx) => {
                    const event = entry.event;
                    return (
                      <div key={`${event.timestamp}-${idx}`} className="flex items-start gap-3 p-2 hover:bg-slate-900/50 rounded transition-colors">
                        <span className="text-slate-600 text-xs shrink-0">{event.timestamp}</span>
                        <span className={`text-xs font-bold shrink-0 ${
                          event.type === 'SYSTEM' ? 'text-cyan-400' :
                          event.type === 'TASK' ? 'text-indigo-400' :
                          event.type === 'AGENT' ? 'text-purple-400' :
                          'text-slate-400'
                        }`}>[{event.type}]</span>
                        <span className={`${event.color} flex-1`}>{event.message}</span>
                        {consoleGrouped && entry.count > 1 && (
                          <span className="text-amber-300 text-xs">x{entry.count}</span>
                        )}
                        {event.traceId && (
                          <span className="text-slate-500 text-xs">#{event.traceId.slice(0, 8)}</span>
                        )}
                        <button
                          onClick={() => copyEventLine(event)}
                          className="text-[10px] text-slate-500 hover:text-white"
                        >
                          Copy
                        </button>
                      </div>
                    );
                  })}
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
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Updated {formatAgeFromMs(panelUpdatedAt.batch)}</span>
              <button
                onClick={() => refreshBatchOnly()}
                className="text-xs text-slate-300 hover:text-white"
              >
                Retry
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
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

              <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800">
                <div className="flex items-center gap-3 mb-2">
                  <Zap className="text-emerald-400" size={24} />
                  <h3 className="text-sm font-medium text-slate-400">Batch Cost Forecast</h3>
                </div>
                <p className="text-2xl font-bold text-white">
                  {totalBatchRequests > 0 ? `${totalBatchRequests} reqs` : '—'}
                </p>
                <p className="text-xs text-slate-500 mt-1">Projected savings: {batchStats.cost_savings || '0%'}</p>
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
              <div className="p-6 border-b border-slate-800 flex items-center justify-between">
                <h3 className="text-lg font-semibold text-white">Active Batches ({batches.length})</h3>
                <button
                  onClick={() => refreshBatchOnly()}
                  className="text-xs text-slate-300 hover:text-white"
                >
                  Retry
                </button>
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

        {activeTab === 'optimization' && (
          <OptimizationPanel apiBase={apiBaseOverride || API_BASE} />
        )}

        {activeTab === 'game-automation' && (
          <div className="space-y-8">
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h3 className="text-lg font-semibold text-white">Imitation Capture</h3>
                  <p className="text-sm text-slate-400">Start/stop Maelstrom-driven capture for trainers like Dueling Diego.</p>
                </div>
                <button
                  onClick={fetchImitationStatus}
                  className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg text-sm text-slate-200 hover:bg-slate-700 transition-colors"
                >
                  Refresh Status
                </button>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-bold text-white">Status</h4>
                    <span className={`px-2 py-1 rounded text-xs font-semibold border ${imitationStateClass}`}>
                      {imitationStateLabel}
                    </span>
                  </div>
                  {imitationLoading && (
                    <p className="text-sm text-slate-400 mb-2">Loading status...</p>
                  )}
                  {imitationError && (
                    <p className="text-sm text-rose-400 mb-2">Imitation error: {imitationError}</p>
                  )}
                  <div className="grid grid-cols-2 gap-3 text-sm text-slate-300">
                    <div>
                      <p className="text-xs text-slate-500">Session Dir</p>
                      <p className="text-white break-all">{formatMaybe(imitationStatus?.session_dir)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Profile</p>
                      <p className="text-white">{formatMaybe(imitationStatus?.profile)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Frame Count</p>
                      <p className="text-white font-mono">{formatMaybe(imitationStatus?.frame_count)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Input Count</p>
                      <p className="text-white font-mono">{formatMaybe(imitationStatus?.input_count)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Event Count</p>
                      <p className="text-white font-mono">{formatMaybe(imitationStatus?.event_count)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Interval (ms)</p>
                      <p className="text-white font-mono">{formatMaybe(imitationStatus?.interval_ms)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Config Path</p>
                      <p className="text-white break-all">{formatMaybe(imitationStatus?.config_path)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Started</p>
                      <p className="text-white">{formatMaybe(imitationStatus?.started_utc ? new Date(imitationStatus.started_utc).toLocaleString() : null)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Ended</p>
                      <p className="text-white">{formatMaybe(imitationStatus?.ended_utc ? new Date(imitationStatus.ended_utc).toLocaleString() : null)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Last Update</p>
                      <p className="text-white">{formatAgeFromMs(imitationUpdatedAt)}</p>
                    </div>
                  </div>
                </div>

                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-3">Capture Controls</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Interval (ms)</label>
                      <input
                        type="number"
                        min={20}
                        value={imitationIntervalMs}
                        onChange={(e) => setImitationIntervalMs(e.target.value)}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">FPS (optional)</label>
                      <input
                        type="number"
                        min={1}
                        value={imitationFps}
                        onChange={(e) => setImitationFps(e.target.value)}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Session Name</label>
                      <input
                        type="text"
                        value={imitationSessionName}
                        onChange={(e) => setImitationSessionName(e.target.value)}
                        placeholder="dueling_diego_run_01"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Profile</label>
                      <input
                        type="text"
                        value={imitationProfile}
                        onChange={(e) => setImitationProfile(e.target.value)}
                        placeholder="dueling_diego"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      />
                    </div>
                    <div className="md:col-span-2">
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Config Path (optional)</label>
                      <input
                        type="text"
                        value={imitationConfigPath}
                        onChange={(e) => setImitationConfigPath(e.target.value)}
                        placeholder="Maelstrom/Resources/Profiles/dueling_diego_profile.json"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2 mt-4">
                    <button
                      onClick={startImitationCapture}
                      disabled={imitationBusy}
                      className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                    >
                      Start Capture
                    </button>
                    <button
                      onClick={stopImitationCapture}
                      disabled={imitationBusy}
                      className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                    >
                      Stop Capture
                    </button>
                  </div>
                  <p className="text-xs text-slate-500 mt-3">Tip: FPS overrides interval if both are provided.</p>
                </div>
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
                        onClick={() => runHubAction('hub_start', 'Hub start')}
                        className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold"
                      >
                        Start Hub
                      </button>
                      <button
                        onClick={() => runHubAction('hub_stop', 'Hub stop')}
                        className="px-3 py-1 bg-amber-500 hover:bg-amber-600 text-white rounded text-xs font-semibold"
                      >
                        Stop Hub
                      </button>
                      <button
                        onClick={() => runHubAction('hub_restart', 'Hub restart')}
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
            {isDesktop && (
              <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h3 className="text-lg font-semibold text-white">UI Self-Review</h3>
                    <p className="text-sm text-slate-400">Capture Mission Control or any desktop app for visual QA.</p>
                  </div>
                  <span className={`px-2 py-1 rounded text-xs font-semibold border ${
                    config?.self_review_enabled
                      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                      : 'bg-slate-700 text-slate-400 border-slate-600'
                  }`}>
                    {config?.self_review_enabled ? 'ENABLED' : 'DISABLED'}
                  </span>
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="space-y-4">
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Target</label>
                      <select
                        value={selfReviewTarget}
                        onChange={(e) => setSelfReviewTarget(e.target.value as 'mission_control' | 'custom')}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      >
                        <option value="mission_control">Mission Control (default)</option>
                        <option value="custom">Custom Desktop App</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">App Path (optional)</label>
                      <input
                        type="text"
                        value={selfReviewAppPath}
                        onChange={(e) => setSelfReviewAppPath(e.target.value)}
                        placeholder="C:\\Path\\To\\App.exe"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Window Title</label>
                      <input
                        type="text"
                        value={selfReviewWindowTitle}
                        onChange={(e) => setSelfReviewWindowTitle(e.target.value)}
                        placeholder="AAS Mission Control"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      />
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Panel Labels (comma)</label>
                      <input
                        type="text"
                        value={selfReviewPanels}
                        onChange={(e) => setSelfReviewPanels(e.target.value)}
                        placeholder="Overview, Task Board, Fleet Health"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      />
                      <p className="text-xs text-slate-500 mt-2">Leave blank to use Mission Control defaults.</p>
                    </div>
                    <div>
                      <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Window Title Filters (comma)</label>
                      <input
                        type="text"
                        value={selfReviewScreens}
                        onChange={(e) => setSelfReviewScreens(e.target.value)}
                        placeholder="AAS Mission Control, Settings"
                        className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                      />
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">DPI Scales</label>
                        <input
                          type="text"
                          value={selfReviewDpiScales}
                          onChange={(e) => setSelfReviewDpiScales(e.target.value)}
                          placeholder="100,125"
                          className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Output Tag</label>
                        <input
                          type="text"
                          value={selfReviewOutputTag}
                          onChange={(e) => setSelfReviewOutputTag(e.target.value)}
                          placeholder="before-refactor"
                          className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                        />
                      </div>
                    </div>
                    <div className="flex items-center justify-between bg-slate-900/60 border border-slate-700 rounded-lg px-3 py-2">
                      <span className="text-sm text-slate-300">Close App When Finished</span>
                      <button
                        onClick={() => setSelfReviewCloseOnFinish((prev) => !prev)}
                        className={`relative w-12 h-6 rounded-full transition-colors ${selfReviewCloseOnFinish ? 'bg-emerald-500' : 'bg-slate-700'}`}
                      >
                        <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${selfReviewCloseOnFinish ? 'right-1' : 'left-1'}`} />
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={runSelfReview}
                        disabled={selfReviewBusy || !config?.self_review_enabled}
                        className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                      >
                        {selfReviewBusy ? 'Running...' : 'Run Self Review'}
                      </button>
                      <button
                        onClick={loadSelfReviewLatest}
                        className="px-4 py-2 bg-slate-800 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                      >
                        Refresh
                      </button>
                    </div>
                    {selfReviewError && (
                      <p className="text-sm text-rose-400">Self-review error: {selfReviewError}</p>
                    )}
                    {!config?.allow_screenshots && (
                      <p className="text-xs text-amber-300">Screenshots are disabled; enable them in Settings to run self-review.</p>
                    )}
                  </div>

                  <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                    <h4 className="font-bold text-white mb-3">Latest Run</h4>
                      {selfReviewResult ? (
                        <div className="space-y-2 text-sm text-slate-300">
                          <p>Run ID: <span className="text-white">{formatMaybe(selfReviewResult.run_id)}</span></p>
                          <p>Output: <span className="text-white break-all">{formatMaybe(selfReviewResult.output_dir)}</span></p>
                          <p>Zip: <span className="text-white break-all">{formatMaybe(selfReviewResult.zip_path)}</span></p>
                          <p>Captures: <span className="text-white">{Array.isArray(selfReviewResult.captures) ? selfReviewResult.captures.length : 0}</span></p>
                          <div className="flex flex-wrap gap-2 pt-2">
                            <button
                              onClick={() => copyCommand('Self-review output', String(selfReviewResult.output_dir || ''))}
                              className="px-3 py-1 bg-slate-900 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                            >
                              Copy Output Path
                            </button>
                            <button
                              onClick={() => copyCommand('Self-review zip', String(selfReviewResult.zip_path || ''))}
                              className="px-3 py-1 bg-slate-900 border border-slate-700 text-slate-200 rounded text-xs font-semibold"
                            >
                              Copy Zip Path
                            </button>
                          </div>
                        </div>
                      ) : (
                      <p className="text-sm text-slate-500 italic">No self-review run yet.</p>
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
                    <p>Endpoint: <span className="text-white">{formatMaybe(merlinSeedStatus?.endpoint)}</span></p>
                    <p>Teachers: <span className="text-white">{formatList(merlinSeedStatus?.teachers)}</span></p>
                    <p>Prompts: <span className="text-white">{formatMaybe(merlinSeedStatus?.prompt_count)}</span> <span className="text-slate-500">({formatMaybe(merlinSeedStatus?.category)})</span></p>
                    <p>Repeat: <span className="text-white">{formatMaybe(merlinSeedStatus?.repeat)}</span> <span className="text-slate-500">Max</span> <span className="text-white">{formatMaybe(merlinSeedStatus?.max_prompts)}</span></p>
                    <p>Resource aware: <span className="text-white">{formatBool(merlinSeedStatus?.resource_aware)}</span></p>
                    <p>
                      Resource limits:{' '}
                      <span className="text-white">{formatPercent(merlinSeedStatus?.cpu_max)}</span>{' '}
                      <span className="text-slate-500">CPU</span>{' '}
                      <span className="text-slate-500">·</span>{' '}
                      <span className="text-white">{formatPercent(merlinSeedStatus?.mem_max)}</span>{' '}
                      <span className="text-slate-500">MEM</span>{' '}
                      <span className="text-slate-500">·</span>{' '}
                      <span className="text-white">{formatDuration(merlinSeedStatus?.resource_wait)}</span>{' '}
                      <span className="text-slate-500">wait</span>
                    </p>
                    <p>Last batch: <span className="text-white">{formatDuration(merlinSeedStatus?.last_batch?.seconds)}</span> <span className="text-slate-500">rc</span> <span className="text-white">{formatMaybe(merlinSeedStatus?.last_batch?.return_code)}</span></p>
                    <p>Last merge: <span className="text-white">{formatDuration(merlinSeedStatus?.last_merge?.seconds)}</span> <span className="text-slate-500">rc</span> <span className="text-white">{formatMaybe(merlinSeedStatus?.last_merge?.return_code)}</span></p>
                    <p className="text-xs text-slate-500 break-all">{formatMaybe(merlinSeedStatus?.prompt_set)}</p>
                    <p className="text-xs text-slate-500 break-all">{formatMaybe(merlinSeedStatus?.merged_jsonl)}</p>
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

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h3 className="text-lg font-semibold text-white">Merlin Console</h3>
                  <p className="text-sm text-slate-400">Chat with Merlin + local LMs and tune provider routing.</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={clearMerlinChat}
                    className="px-3 py-2 bg-slate-800 border border-slate-700 rounded-lg text-xs text-slate-200 hover:bg-slate-700"
                  >
                    Clear Chat
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 p-4 bg-slate-800/50 rounded-xl border border-slate-700 flex flex-col">
                  <div className="flex-1 min-h-[260px] max-h-[360px] overflow-auto space-y-3 pr-2">
                    {merlinChatMessages.length === 0 && (
                      <p className="text-sm text-slate-500 italic">No messages yet. Ask Merlin a question to begin.</p>
                    )}
                    {merlinChatMessages.map((msg, idx) => (
                      <div
                        key={`${msg.role}-${msg.at}-${idx}`}
                        className={`p-3 rounded-lg border ${
                          msg.role === 'user'
                            ? 'bg-indigo-500/10 border-indigo-500/20 text-indigo-100'
                            : msg.error
                              ? 'bg-rose-500/10 border-rose-500/20 text-rose-100'
                              : 'bg-slate-900/70 border-slate-700 text-slate-200'
                        }`}
                      >
                        <div className="flex items-center justify-between text-[10px] uppercase tracking-wide text-slate-400 mb-1">
                          <span>{msg.role}</span>
                          {(msg.provider || msg.model) && (
                            <span className="text-slate-500">{[msg.provider, msg.model].filter(Boolean).join(' · ')}</span>
                          )}
                        </div>
                        <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                      </div>
                    ))}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {merlinQuickPrompts.map((item) => (
                      <button
                        key={item.label}
                        onClick={() => sendMerlinChat(item.prompt)}
                        disabled={merlinChatBusy}
                        title={item.prompt}
                        className="px-2.5 py-1 text-[11px] font-semibold text-slate-200 bg-slate-900 border border-slate-700 rounded hover:text-white disabled:opacity-60"
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <input
                      type="text"
                      value={merlinChatInput}
                      onChange={(e) => setMerlinChatInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          sendMerlinChat();
                        }
                      }}
                      placeholder="Ask Merlin..."
                      className="flex-1 bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                    />
                    <button
                      onClick={() => sendMerlinChat()}
                      disabled={merlinChatBusy}
                      className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-semibold disabled:opacity-60"
                    >
                      {merlinChatBusy ? 'Sending…' : 'Send'}
                    </button>
                  </div>
                </div>
                <div className="space-y-4">
                  <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                    <h4 className="font-bold text-white mb-3">Provider Routing</h4>
                    <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Provider</label>
                    <select
                      value={merlinChatProvider}
                      onChange={(e) => {
                        const value = e.target.value as 'auto' | 'merlin' | 'lm_studio' | 'ollama';
                        setMerlinChatProvider(value);
                        updateConfig('merlin_chat_provider', value);
                      }}
                      className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                    >
                      <option value="auto">Auto (LM Studio → Ollama → Merlin)</option>
                      <option value="lm_studio">LM Studio</option>
                      <option value="ollama">Ollama</option>
                      <option value="merlin">Merlin Service</option>
                    </select>
                    <label className="block text-xs uppercase tracking-wide text-slate-500 mt-3 mb-1">Model</label>
                    <select
                      value={merlinChatModel}
                      onChange={(e) => {
                        setMerlinChatModel(e.target.value);
                        updateConfig('merlin_chat_model', e.target.value);
                      }}
                      className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                    >
                      <option value="">Auto-select model</option>
                      {merlinModelOptions.map((model) => (
                        <option key={model} value={model}>{model}</option>
                      ))}
                    </select>
                  </div>
                  <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700 space-y-2 text-sm text-slate-300">
                    <p>Merlin Status: <span className="text-white">{formatMaybe(merlinStatus?.status ?? merlinStatus?.state)}</span></p>
                    <p>LM Studio: <span className={lmStudioStatus === 'online' ? 'text-emerald-400' : 'text-rose-400'}>{lmStudioStatus}</span></p>
                    <p>Ollama: <span className={ollamaStatus === 'online' ? 'text-emerald-400' : 'text-rose-400'}>{ollamaStatus}</span></p>
                    {llmWarmResult && (
                      <p className="text-xs text-slate-400">Warm: {llmWarmResult}</p>
                    )}
                  </div>
                </div>
              </div>
            </section>

            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-white">Phase 2 Baselines</h3>
                  <p className="text-sm text-slate-400">Live telemetry + record ingestion across Phase 2 components.</p>
                </div>
                <button
                  onClick={() => fetchData()}
                  className="px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg text-sm text-slate-200 hover:bg-slate-700 transition-colors"
                >
                  Refresh
                </button>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {phase2Stats.length === 0 && (
                      <p className="text-sm text-slate-500 italic">No Phase 2 telemetry available yet.</p>
                    )}
                    {phase2Stats.slice(0, 10).map(item => (
                      <div key={item.name} className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-semibold text-white">{item.name}</p>
                          <span className="text-xs text-slate-400">{formatMaybe(item.events_total)}</span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 mt-2 text-xs text-slate-400">
                          <div>
                            <p className="uppercase tracking-wide text-slate-500">Success</p>
                            <p className="text-emerald-300">{(item.success_rate * 100).toFixed(1)}%</p>
                          </div>
                          <div>
                            <p className="uppercase tracking-wide text-slate-500">Errors</p>
                            <p className="text-rose-300">{item.errors_total}</p>
                          </div>
                        </div>
                        <p className="text-xs text-slate-500 mt-2">Last: {formatMaybe(item.last_event_at)}</p>
                      </div>
                    ))}
                  </div>
                  {phase2Error && (
                    <p className="text-sm text-rose-400 mt-3">Phase 2 error: {phase2Error}</p>
                  )}
                </div>

                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-3">Record Sample</h4>
                  <label className="block text-xs uppercase tracking-wide text-slate-500 mb-2">Component</label>
                  <select
                    value={phase2Selected}
                    onChange={(e) => setPhase2Selected(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
                  >
                    {phase2Components.length === 0 && <option value="">No components</option>}
                    {phase2Components.map(component => (
                      <option key={component} value={component}>{component}</option>
                    ))}
                  </select>
                  <label className="block text-xs uppercase tracking-wide text-slate-500 mt-3 mb-2">Payload (JSON)</label>
                  <textarea
                    value={phase2Payload}
                    onChange={(e) => setPhase2Payload(e.target.value)}
                    rows={6}
                    className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-xs text-slate-200 font-mono"
                  />
                  <button
                    onClick={recordPhase2Payload}
                    disabled={phase2Recording}
                    className="mt-3 w-full px-3 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                  >
                    {phase2Recording ? 'Recording…' : 'Record'}
                  </button>
                  <div className="mt-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500 mb-2">Latest Record</p>
                    <pre className="text-xs text-slate-200 bg-slate-950 border border-slate-800 rounded p-3 max-h-32 overflow-auto whitespace-pre-wrap">
                      {phase2Latest ? JSON.stringify(phase2Latest, null, 2) : 'No records yet.'}
                    </pre>
                  </div>
                  {phase2RecordResult && (
                    <p className="text-xs text-emerald-300 mt-2">Record stored.</p>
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
                      {(script.setup_notes || []).length > 0 && (
                        <p className="text-xs text-slate-500 mt-2">{(script.setup_notes || []).join('; ')}</p>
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
          <HealthTab
            dataErrors={dataErrors}
            panelUpdatedAt={panelUpdatedAt}
            filteredAgents={filteredAgents}
            agents={agents}
            refreshAgentsOnly={refreshAgentsOnly}
            agentSearch={agentSearch}
            setAgentSearch={setAgentSearch}
            agentSort={agentSort}
            setAgentSort={setAgentSort}
            agentShowIdle={agentShowIdle}
            setAgentShowIdle={setAgentShowIdle}
            isLoading={isLoading}
            health={health}
            hivesStatus={hivesStatus}
            swarmNodes={swarmNodes}
            swarmActionBusyId={swarmActionBusyId}
            getSwarmNodeActions={getSwarmNodeActions}
            onSwarmAction={handleSwarmAction}
            formatAgeFromMs={formatAgeFromMs}
            setSelectedAgent={setSelectedAgent}
            HealthMetric={HealthMetric}
          />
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

        {activeTab === 'stability' && (
          <div className="space-y-8">
            <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
              <h3 className="text-lg font-semibold text-white mb-6">Plugin Stability (Lane D)</h3>
              <StabilityTab 
                metrics={stabilityData} 
                isLoading={isLoading && !stabilityData} 
                error={dataErrors.stability || null}
                formatAgeFromMs={formatAgeFromMs}
                onReset={async () => {
                  try {
                    const res = await fetchWithTimeout(`${API_BASE}/stability/reset`, { method: 'POST' });
                    if (res.ok) {
                      await fetchData();
                      setToast({ message: 'Stability metrics reset successfully', color: 'bg-emerald-600' });
                    }
                  } catch (err) {
                    setToast({ message: `Reset failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
                  }
                }}
                onUpdateConfig={async (pluginName, config) => {
                  try {
                    const res = await fetchWithTimeout(`${API_BASE}/stability/config/${pluginName}`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify(config)
                    });
                    if (res.ok) {
                      await fetchData();
                      setToast({ message: `Config for ${pluginName} updated`, color: 'bg-emerald-600' });
                    }
                  } catch (err) {
                    setToast({ message: `Update failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
                  }
                }}
                onRunStressTest={async (pluginName) => {
                  try {
                    const res = await fetchWithTimeout(`${API_BASE}/stability/stress-test/${pluginName}`, {
                      method: 'POST'
                    });
                    if (res.ok) {
                      const result = await res.json();
                      await fetchData();
                      setToast({ message: `Stress test for ${pluginName} complete`, color: 'bg-amber-600' });
                      return result;
                    }
                  } catch (err) {
                    setToast({ message: `Stress test failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
                    return null;
                  }
                }}
                onAutoTune={async (pluginName) => {
                  try {
                    const res = await fetchWithTimeout(`${API_BASE}/stability/auto-tune/${pluginName}`, {
                      method: 'POST'
                    });
                    if (res.ok) {
                      const result = await res.json();
                      await fetchData();
                      setToast({ message: `Auto-tune for ${pluginName} complete`, color: 'bg-indigo-600' });
                      return result;
                    }
                  } catch (err) {
                    setToast({ message: `Auto-tune failed: ${getErrorMessage(err)}`, color: 'bg-rose-600' });
                    return null;
                  }
                }}
              />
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
                    <h4 className="font-bold text-white">Export Support Bundle</h4>
                    <p className="text-sm text-slate-400">Download a JSON snapshot of config, errors, and status.</p>
                  </div>
                  <button
                    onClick={exportSupportBundle}
                    className="px-4 py-2 text-sm font-semibold text-white bg-indigo-600 border border-indigo-500 rounded-lg hover:bg-indigo-500"
                  >
                    Export
                  </button>
                </div>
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
                    <h4 className="font-bold text-white">Self-Review Capture</h4>
                    <p className="text-sm text-slate-400">Enable automated UI screenshot audits for desktop apps.</p>
                  </div>
                  <button
                    onClick={() => updateConfig('self_review_enabled', !config?.self_review_enabled)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${config?.self_review_enabled ? 'bg-emerald-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${config?.self_review_enabled ? 'right-1' : 'left-1'}`} />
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
                  <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
                    <div>
                      <h4 className="font-bold text-white">Refresh Interval</h4>
                      <p className="text-sm text-slate-400">Auto-refresh dashboard data every N seconds. Set to 0 to disable.</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="number"
                        min={0}
                        max={MAX_REFRESH_INTERVAL_SEC}
                        step={5}
                        value={refreshIntervalSec}
                        onChange={(e) => {
                          const parsed = Number(e.target.value);
                          if (Number.isNaN(parsed)) return;
                          setRefreshIntervalSec(clampRefreshInterval(parsed));
                        }}
                        className="w-28 bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                      />
                      <span className="text-xs text-slate-400">sec</span>
                    </div>
                  </div>
                  {refreshIntervalSec === 0 && (
                    <p className="text-xs text-amber-300 mt-3">Auto-refresh disabled. Live WebSocket updates remain on.</p>
                  )}
                </div>
                <div className="flex items-center justify-between p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div>
                    <h4 className="font-bold text-white">Pause Refresh When Hidden</h4>
                    <p className="text-sm text-slate-400">Stop polling while the tab is not visible.</p>
                  </div>
                  <button
                    onClick={() => setPauseRefreshOnHidden(!pauseRefreshOnHidden)}
                    className={`w-12 h-6 rounded-full relative transition-colors ${pauseRefreshOnHidden ? 'bg-indigo-600' : 'bg-slate-700'}`}
                  >
                    <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${pauseRefreshOnHidden ? 'right-1' : 'left-1'}`} />
                  </button>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <h4 className="font-bold text-white mb-2">Notifications</h4>
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm text-white">Desktop Notifications</p>
                        <p className="text-xs text-slate-400">Show a system notification after manual refresh.</p>
                      </div>
                      <button
                        onClick={() => setNotifyPrefs(prev => ({ ...prev, desktop: !prev.desktop }))}
                        className={`w-12 h-6 rounded-full relative transition-colors ${notifyPrefs.desktop ? 'bg-emerald-600' : 'bg-slate-700'}`}
                      >
                        <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${notifyPrefs.desktop ? 'right-1' : 'left-1'}`} />
                      </button>
                    </div>
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm text-white">Haptic Feedback</p>
                        <p className="text-xs text-slate-400">Vibrate on supported devices after manual refresh.</p>
                      </div>
                      <button
                        onClick={() => setNotifyPrefs(prev => ({ ...prev, haptic: !prev.haptic }))}
                        className={`w-12 h-6 rounded-full relative transition-colors ${notifyPrefs.haptic ? 'bg-emerald-600' : 'bg-slate-700'}`}
                      >
                        <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${notifyPrefs.haptic ? 'right-1' : 'left-1'}`} />
                      </button>
                    </div>
                  </div>
                </div>
                <div className="p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                  <div className="flex flex-col gap-3">
                    <div>
                      <h4 className="font-bold text-white">Panel Refresh Intervals</h4>
                      <p className="text-sm text-slate-400">Override per-panel polling cadence (seconds). Set to 0 to disable.</p>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Tasks</label>
                        <input
                          type="number"
                          min={0}
                          max={MAX_PANEL_REFRESH_SEC}
                          step={5}
                          value={panelRefresh.tasks}
                          onChange={(e) => {
                            const parsed = Number(e.target.value);
                            if (Number.isNaN(parsed)) return;
                            setPanelRefresh(prev => ({ ...prev, tasks: clampPanelRefresh(parsed) }));
                          }}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                        />
                      </div>
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Agents</label>
                        <input
                          type="number"
                          min={0}
                          max={MAX_PANEL_REFRESH_SEC}
                          step={5}
                          value={panelRefresh.agents}
                          onChange={(e) => {
                            const parsed = Number(e.target.value);
                            if (Number.isNaN(parsed)) return;
                            setPanelRefresh(prev => ({ ...prev, agents: clampPanelRefresh(parsed) }));
                          }}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                        />
                      </div>
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">Batches</label>
                        <input
                          type="number"
                          min={0}
                          max={MAX_PANEL_REFRESH_SEC}
                          step={5}
                          value={panelRefresh.batch}
                          onChange={(e) => {
                            const parsed = Number(e.target.value);
                            if (Number.isNaN(parsed)) return;
                            setPanelRefresh(prev => ({ ...prev, batch: clampPanelRefresh(parsed) }));
                          }}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                        />
                      </div>
                      <div>
                        <label className="block text-xs uppercase tracking-wide text-slate-500 mb-1">GitHub</label>
                        <input
                          type="number"
                          min={0}
                          max={MAX_PANEL_REFRESH_SEC}
                          step={5}
                          value={panelRefresh.github}
                          onChange={(e) => {
                            const parsed = Number(e.target.value);
                            if (Number.isNaN(parsed)) return;
                            setPanelRefresh(prev => ({ ...prev, github: clampPanelRefresh(parsed) }));
                          }}
                          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm font-mono text-indigo-400"
                        />
                      </div>
                    </div>
                  </div>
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
              <div className="mt-4 p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-bold text-white">Warm Pool</h4>
                  <div className="flex gap-2">
                    <button
                      onClick={() => saveModelPool('ollama')}
                      className="px-3 py-1 bg-slate-700 hover:bg-slate-600 text-slate-100 rounded text-xs font-semibold"
                    >
                      Save Pool
                    </button>
                    <button
                      onClick={() => warmModelPool('ollama')}
                      disabled={llmWarmBusy}
                      className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                    >
                      {llmWarmBusy ? 'Warming…' : 'Warm Now'}
                    </button>
                  </div>
                </div>
                {ollamaModels.length === 0 ? (
                  <p className="text-xs text-slate-500">No Ollama models detected.</p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm text-slate-300">
                    {ollamaModels.map((model) => (
                      <label key={`pool-${model.name}`} className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={ollamaModelPool.includes(model.name)}
                          onChange={() => toggleModelPool('ollama', model.name)}
                          className="accent-emerald-500"
                        />
                        <span className="text-slate-200">{model.name}</span>
                      </label>
                    ))}
                  </div>
                )}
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
              {dataErrors.lm_studio && (
                <p className="text-sm text-rose-400 mb-4">LM Studio status unavailable: {dataErrors.lm_studio}</p>
              )}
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
              <div className="mt-4 p-4 bg-slate-800/50 rounded-xl border border-slate-700">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-bold text-white">Available Models</h4>
                  <div className="flex gap-2">
                    <button
                      onClick={() => saveModelPool('lm_studio')}
                      className="px-3 py-1 bg-slate-700 hover:bg-slate-600 text-slate-100 rounded text-xs font-semibold"
                    >
                      Save Pool
                    </button>
                    <button
                      onClick={() => warmModelPool('lm_studio')}
                      disabled={llmWarmBusy}
                      className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold disabled:opacity-60"
                    >
                      {llmWarmBusy ? 'Warming…' : 'Warm Now'}
                    </button>
                  </div>
                </div>
                {lmStudioModels.length === 0 ? (
                  <p className="text-xs text-slate-500">No LM Studio models detected.</p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm text-slate-300">
                    {lmStudioModels.map((model) => (
                      <label key={`lm-pool-${model.id}`} className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={lmStudioModelPool.includes(model.id)}
                          onChange={() => toggleModelPool('lm_studio', model.id)}
                          className="accent-emerald-500"
                        />
                        <span className="text-slate-200">{model.id}</span>
                      </label>
                    ))}
                  </div>
                )}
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

function StaleBadge({ minutes }: { minutes: number | null }) {
  if (minutes === null) {
    return <span className="text-[10px] text-slate-500">—</span>;
  }
  const label = minutes < 60
    ? `${minutes}m`
    : minutes < 1440
      ? `${Math.floor(minutes / 60)}h`
      : `${Math.floor(minutes / 1440)}d`;
  const styles = minutes < 30
    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
    : minutes < 120
      ? 'bg-amber-500/10 text-amber-400 border-amber-500/20'
      : 'bg-rose-500/10 text-rose-400 border-rose-500/20';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border ${styles}`} title={`${minutes} minutes ago`}>
      {label}
    </span>
  );
}

export default App;
