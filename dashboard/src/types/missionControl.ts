import type { ReactNode } from 'react';

export type AgentSort = 'activity' | 'name' | 'tasks';

export type AgentSummary = {
  session_id: string;
  agent_name: string;
  agent_version?: string;
  current_task?: string | null;
  active_tasks: number;
  last_activity?: string;
  capabilities?: {
    strengths?: string[];
    languages?: string[];
    context_window?: string;
    best_for?: string[];
  };
};

export type TaskSummary = {
  id: string;
  title: string;
  priority: string;
  status: string;
  assignee: string;
  updated: string;
  depends_on?: string;
  created?: string;
  execution_mode?: string;
  approvals?: string;
  preferred_role?: string;
  domain?: string;
};

export type HealthSummary = {
  status?: string;
  overall_status?: string;
  health_score?: string;
  uptime?: string;
  components?: {
    hives?: string;
  };
  metrics: {
    cpu_usage?: string;
    cpu_progress?: number;
    memory_usage?: string;
    memory_progress?: number;
    network_latency?: string;
    network_progress?: number;
    database_load?: string;
    database_progress?: number;
    hives?: HiveStatusSummary;
  };
};

export type HiveModuleStatus = {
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
};

export type HiveStatusSummary = {
  modules?: HiveModuleStatus[];
  count?: number;
};

export type SwarmNodeStatus = {
  node_id?: string;
  node_type?: string;
  intelligence_level?: string;
  capabilities?: string[];
  metadata?: Record<string, unknown>;
  last_heartbeat?: string;
  age_sec?: number;
  status?: string;
};

export type GuildStatusResponse = {
  ok?: boolean;
  kernel?: {
    module?: string;
    adapter?: Record<string, unknown> | null;
    task_total?: number;
    status_counts?: Record<string, number>;
  } | null;
  adapter?: {
    adapter_id?: string;
    display_name?: string;
    board_path?: string | null;
    board_exists?: boolean;
    last_updated?: string | null;
  } | null;
  adapters?: Array<{
    adapter_id?: string;
    display_name?: string;
    board_path?: string | null;
    board_exists?: boolean;
    last_updated?: string | null;
    configured?: boolean;
    team_id?: string | null;
  }> | null;
  runtime?: Record<string, unknown> | null;
  hive?: {
    component_count?: number;
    capabilities?: string[];
    kernel?: boolean;
  } | null;
};

export type EventSummary = {
  timestamp: string;
  type: string;
  message: string;
  color: string;
  traceId?: string;
};

export type EventPreset = {
  name: string;
  categories?: Record<string, boolean>;
};

export type StatCardProps = {
  label: string;
  value: string;
  icon: ReactNode;
  trend: string;
  loading?: boolean;
  error?: boolean;
  onClick?: () => void;
};
