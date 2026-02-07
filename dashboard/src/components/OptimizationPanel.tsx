import React, { useState, useEffect, useCallback } from 'react';
import { 
  Zap, 
  Activity, 
  Settings, 
  TrendingUp, 
  AlertCircle, 
  CheckCircle2, 
  Clock,
  Cpu,
  MemoryStick,
  Network,
  Database,
  RefreshCw,
  Server,
  Link2,
  Power,
  RotateCcw,
  Plus,
  FileText,
  Clipboard,
  Download
} from 'lucide-react';

interface OptimizationMetrics {
  timestamp: string;
  cpu_usage: number;
  memory_usage: number;
  network_latency: number;
  throughput: number;
  error_rate: number;
  cache_hit_rate: number;
  custom_metrics: Record<string, number>;
}

interface OptimizationStatus {
  monitoring: {
    active: boolean;
    components: string[];
    collection_interval: number;
  };
  configuration: {
    loaded: boolean;
    communication_protocol: string | null;
    cache_enabled: boolean;
    batch_processing_enabled: boolean;
  };
  recent_events: Array<{
    timestamp: string;
    level: string;
    component: string;
    message: string;
    metadata: Record<string, unknown>;
  }>;
}

interface OptimizationImprovements {
  [componentId: string]: {
    baseline_established: string;
    sample_count: number;
    improvements: {
      cpu_usage: {
        baseline: number;
        current: number;
        improvement_percent: number;
      };
      memory_usage: {
        baseline: number;
        current: number;
        improvement_percent: number;
      };
      network_latency: {
        baseline: number;
        current: number;
        improvement_percent: number;
      };
      throughput: {
        baseline: number;
        current: number;
        improvement_percent: number;
      };
    };
  };
}

interface OptimizationPanelProps {
  apiBase: string;
}

interface LocalAgentStatus {
  host: string;
  port: number;
  status: string;
  reachable: boolean | null;
  process_running: boolean;
  available: boolean;
  last_tunnel_status?: {
    provider: string;
    status: string;
    url?: string;
  } | null;
}

interface ToolCatalogEntry {
  tool_id: string;
  name: string;
  owner: string;
  status: string;
  metadata: Record<string, unknown>;
}

interface SavingsReport {
  generated_at?: string;
  components?: Record<string, {
    baseline?: Record<string, number>;
    current?: Record<string, number>;
    improvements?: Record<string, number>;
  }>;
  connection_pools?: Record<string, {
    reuse_rate?: number;
    total_created?: number;
    total_reused?: number;
    total_closed?: number;
    current_size?: number;
  }>;
  cache?: {
    hit_rate?: number;
    hits?: number;
    misses?: number;
    entry_count?: number;
  };
  consolidation?: {
    summary?: {
      total_plugins?: number;
      recommendations_count?: number;
      potential_savings?: {
        memory_mb?: number;
        cpu_percent?: number;
        plugins_reduced?: number;
      };
    };
  };
  llm_backends?: {
    statistics?: Record<string, number>;
  };
  configuration?: Record<string, unknown>;
  saved_path?: string;
}

export const OptimizationPanel: React.FC<OptimizationPanelProps> = ({ apiBase }) => {
  const [metrics, setMetrics] = useState<Record<string, OptimizationMetrics>>({});
  const [status, setStatus] = useState<OptimizationStatus | null>(null);
  const [improvements, setImprovements] = useState<OptimizationImprovements>({});
  const [localAgent, setLocalAgent] = useState<LocalAgentStatus | null>(null);
  const [toolCatalog, setToolCatalog] = useState<ToolCatalogEntry[]>([]);
  const [toolDraft, setToolDraft] = useState({ tool_id: '', name: '', owner: '' });
  const [tunnelProvider, setTunnelProvider] = useState('ngrok');
  const [tunnelFunnel, setTunnelFunnel] = useState(false);
  const [tunnelToken, setTunnelToken] = useState('');
  const [tunnelRoots, setTunnelRoots] = useState('');
  const [localAgentBusy, setLocalAgentBusy] = useState(false);
  const [toolBusy, setToolBusy] = useState(false);
  const [localAgentError, setLocalAgentError] = useState<string | null>(null);
  const [toolError, setToolError] = useState<string | null>(null);
  const [savingsReport, setSavingsReport] = useState<SavingsReport | null>(null);
  const [savingsBusy, setSavingsBusy] = useState(false);
  const [savingsError, setSavingsError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const fetchSavingsReport = useCallback(async (save: boolean = false) => {
    setSavingsBusy(true);
    setSavingsError(null);
    try {
      const saveParam = save ? '?save=true' : '';
      const res = await fetch(`${apiBase}/optimization/savings-report${saveParam}`);
      if (res.ok) {
        const data = await res.json();
        setSavingsReport(data);
      } else {
        setSavingsError('Failed to fetch savings report');
      }
    } catch (err) {
      setSavingsError(err instanceof Error ? err.message : 'Failed to fetch savings report');
    } finally {
      setSavingsBusy(false);
    }
  }, [apiBase]);

  const fetchOptimizationData = useCallback(async () => {
    try {
      setError(null);
      
      // Fetch current metrics
      const metricsRes = await fetch(`${apiBase}/api/optimization/metrics/current`);
      if (metricsRes.ok) {
        const metricsData = await metricsRes.json();
        if (metricsData.success) {
          setMetrics(metricsData.metrics);
        }
      }

      // Fetch status
      const statusRes = await fetch(`${apiBase}/api/optimization/status`);
      if (statusRes.ok) {
        const statusData = await statusRes.json();
        if (statusData.success) {
          setStatus(statusData);
        }
      }

      // Fetch improvements
      const improvementsRes = await fetch(`${apiBase}/api/optimization/improvements`);
      if (improvementsRes.ok) {
        const improvementsData = await improvementsRes.json();
        if (improvementsData.success) {
          setImprovements(improvementsData.improvements);
        }
      }

      // Fetch savings report
      await fetchSavingsReport(false);

      // Refresh tunnel status first so last_tunnel_status is up-to-date
      const tunnelTokenParam = tunnelToken ? `?token=${encodeURIComponent(tunnelToken)}` : '';
      try {
        await fetch(`${apiBase}/local-agent/tunnel/status${tunnelTokenParam}`);
      } catch {
        // Ignore tunnel refresh failures; we'll still show local agent status below.
      }

      // Fetch local agent status
      const localAgentRes = await fetch(`${apiBase}/local-agent/status`);
      if (localAgentRes.ok) {
        const localAgentData = await localAgentRes.json();
        setLocalAgent(localAgentData);
      } else {
        setLocalAgentError('Failed to fetch local agent status');
      }

      // Fetch tool catalog
      const toolsRes = await fetch(`${apiBase}/tools/catalog`);
      if (toolsRes.ok) {
        const toolsData = await toolsRes.json();
        setToolCatalog(toolsData.tools || []);
      } else {
        setToolError('Failed to fetch tool catalog');
      }

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch optimization data');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [apiBase, tunnelToken, fetchSavingsReport]);

  const handleRefresh = useCallback(async () => {
    setRefreshing(true);
    await fetchOptimizationData();
  }, [fetchOptimizationData]);

  const toggleMonitoring = useCallback(async () => {
    if (!status) return;
    
    try {
      const endpoint = status.monitoring.active ? 'stop' : 'start';
      const res = await fetch(`${apiBase}/api/optimization/monitoring/${endpoint}`, {
        method: 'POST'
      });
      
      if (res.ok) {
        await fetchOptimizationData();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle monitoring');
    }
  }, [apiBase, status, fetchOptimizationData]);

  const handleLocalAgentAction = useCallback(async (endpoint: string, payload: Record<string, unknown> = {}) => {
    setLocalAgentBusy(true);
    setLocalAgentError(null);
    try {
      const res = await fetch(`${apiBase}/local-agent/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok || data.ok === false) {
        setLocalAgentError(data?.reason || data?.error || 'Local agent action failed');
      }
      await fetchOptimizationData();
    } catch (err) {
      setLocalAgentError(err instanceof Error ? err.message : 'Local agent action failed');
    } finally {
      setLocalAgentBusy(false);
    }
  }, [apiBase, fetchOptimizationData]);

  const handleTunnelAction = useCallback(async (endpoint: string) => {
    await handleLocalAgentAction(`tunnel/${endpoint}`, {
      provider: tunnelProvider,
      funnel: tunnelFunnel,
      token: tunnelToken || undefined,
      roots: tunnelRoots || undefined
    });
  }, [handleLocalAgentAction, tunnelProvider, tunnelFunnel, tunnelToken, tunnelRoots]);

  const handleAddTool = useCallback(async () => {
    if (!toolDraft.tool_id || !toolDraft.name || !toolDraft.owner) {
      setToolError('tool_id, name, and owner are required');
      return;
    }
    setToolBusy(true);
    setToolError(null);
    try {
      const res = await fetch(`${apiBase}/tools/catalog`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(toolDraft)
      });
      const data = await res.json();
      if (!res.ok || data?.detail) {
        setToolError(data?.detail || 'Failed to add tool');
      } else {
        setToolDraft({ tool_id: '', name: '', owner: '' });
      }
      await fetchOptimizationData();
    } catch (err) {
      setToolError(err instanceof Error ? err.message : 'Failed to add tool');
    } finally {
      setToolBusy(false);
    }
  }, [apiBase, toolDraft, fetchOptimizationData]);

  const handleToolStatusUpdate = useCallback(async (toolId: string, status: string) => {
    setToolBusy(true);
    setToolError(null);
    try {
      const res = await fetch(`${apiBase}/tools/catalog/${toolId}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });
      const data = await res.json();
      if (!res.ok || data?.detail) {
        setToolError(data?.detail || 'Failed to update tool status');
      }
      await fetchOptimizationData();
    } catch (err) {
      setToolError(err instanceof Error ? err.message : 'Failed to update tool status');
    } finally {
      setToolBusy(false);
    }
  }, [apiBase, fetchOptimizationData]);

  useEffect(() => {
    fetchOptimizationData();
    
    // Auto-refresh every 30 seconds
    const interval = setInterval(fetchOptimizationData, 30000);
    return () => clearInterval(interval);
  }, [fetchOptimizationData]);

  const formatPercent = (value: number) => `${value.toFixed(1)}%`;
  const formatLatency = (value: number) => `${value.toFixed(2)}ms`;
  const formatThroughput = (value: number) => `${value.toFixed(1)}/s`;

  const getImprovementColor = (percent: number) => {
    if (percent > 10) return 'text-emerald-400';
    if (percent > 0) return 'text-blue-400';
    if (percent > -10) return 'text-yellow-400';
    return 'text-rose-400';
  };

  const getToolStatusClass = (statusValue: string) => {
    switch (statusValue) {
      case 'approved':
        return 'bg-emerald-500/20 text-emerald-300';
      case 'disabled':
        return 'bg-rose-500/20 text-rose-300';
      default:
        return 'bg-blue-500/20 text-blue-300';
    }
  };

  const handleCopyReport = useCallback(async () => {
    if (!savingsReport) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(savingsReport, null, 2));
    } catch {
      // ignore clipboard failures
    }
  }, [savingsReport]);

  const componentCount = savingsReport?.components ? Object.keys(savingsReport.components).length : 0;
  const poolStats = savingsReport?.connection_pools || {};
  const poolReuseRates = Object.values(poolStats).map((pool) => pool?.reuse_rate || 0);
  const avgPoolReuse = poolReuseRates.length
    ? poolReuseRates.reduce((sum, rate) => sum + rate, 0) / poolReuseRates.length
    : 0;
  const cacheHitRate = savingsReport?.cache?.hit_rate;
  const consolidationSavings = savingsReport?.consolidation?.summary?.potential_savings;

  if (loading) {
    return (
      <div className="bg-slate-800 rounded-lg p-6">
        <div className="flex items-center justify-center h-32">
          <RefreshCw className="w-6 h-6 animate-spin text-blue-400" />
          <span className="ml-2 text-slate-300">Loading optimization data...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-slate-800 rounded-lg p-6">
        <div className="flex items-center text-rose-400">
          <AlertCircle className="w-5 h-5 mr-2" />
          <span>Error: {error}</span>
        </div>
        <button
          onClick={handleRefresh}
          className="mt-4 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center">
          <Zap className="w-6 h-6 text-blue-400 mr-2" />
          <h2 className="text-xl font-semibold text-white">Optimization Dashboard</h2>
        </div>
        <div className="flex items-center space-x-2">
          <button
            onClick={toggleMonitoring}
            className={`px-3 py-1 rounded text-sm font-medium ${
              status?.monitoring.active
                ? 'bg-emerald-600 text-white hover:bg-emerald-700'
                : 'bg-slate-600 text-slate-300 hover:bg-slate-500'
            }`}
          >
            {status?.monitoring.active ? 'Stop Monitoring' : 'Start Monitoring'}
          </button>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="p-2 bg-slate-700 text-slate-300 rounded hover:bg-slate-600 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Status Overview */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-slate-800 rounded-lg p-4">
          <div className="flex items-center">
            <Activity className="w-5 h-5 text-blue-400 mr-2" />
            <span className="text-slate-300">Monitoring</span>
          </div>
          <div className="mt-2">
            <div className={`flex items-center ${status?.monitoring.active ? 'text-emerald-400' : 'text-slate-400'}`}>
              {status?.monitoring.active ? <CheckCircle2 className="w-4 h-4 mr-1" /> : <Clock className="w-4 h-4 mr-1" />}
              <span className="text-sm">{status?.monitoring.active ? 'Active' : 'Inactive'}</span>
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {status?.monitoring.components.length || 0} components
            </div>
          </div>
        </div>

        <div className="bg-slate-800 rounded-lg p-4">
          <div className="flex items-center">
            <Settings className="w-5 h-5 text-blue-400 mr-2" />
            <span className="text-slate-300">Configuration</span>
          </div>
          <div className="mt-2">
            <div className={`flex items-center ${status?.configuration.loaded ? 'text-emerald-400' : 'text-slate-400'}`}>
              {status?.configuration.loaded ? <CheckCircle2 className="w-4 h-4 mr-1" /> : <AlertCircle className="w-4 h-4 mr-1" />}
              <span className="text-sm">{status?.configuration.loaded ? 'Loaded' : 'Not Loaded'}</span>
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {status?.configuration.communication_protocol || 'No protocol'}
            </div>
          </div>
        </div>

        <div className="bg-slate-800 rounded-lg p-4">
          <div className="flex items-center">
            <Database className="w-5 h-5 text-blue-400 mr-2" />
            <span className="text-slate-300">Cache</span>
          </div>
          <div className="mt-2">
            <div className={`flex items-center ${status?.configuration.cache_enabled ? 'text-emerald-400' : 'text-slate-400'}`}>
              {status?.configuration.cache_enabled ? <CheckCircle2 className="w-4 h-4 mr-1" /> : <Clock className="w-4 h-4 mr-1" />}
              <span className="text-sm">{status?.configuration.cache_enabled ? 'Enabled' : 'Disabled'}</span>
            </div>
          </div>
        </div>

        <div className="bg-slate-800 rounded-lg p-4">
          <div className="flex items-center">
            <TrendingUp className="w-5 h-5 text-blue-400 mr-2" />
            <span className="text-slate-300">Batch Processing</span>
          </div>
          <div className="mt-2">
            <div className={`flex items-center ${status?.configuration.batch_processing_enabled ? 'text-emerald-400' : 'text-slate-400'}`}>
              {status?.configuration.batch_processing_enabled ? <CheckCircle2 className="w-4 h-4 mr-1" /> : <Clock className="w-4 h-4 mr-1" />}
              <span className="text-sm">{status?.configuration.batch_processing_enabled ? 'Enabled' : 'Disabled'}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Local Agent & Tooling */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-800 rounded-lg p-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <Server className="w-5 h-5 text-blue-400 mr-2" />
              <h3 className="text-lg font-medium text-white">Local Agent</h3>
            </div>
            <div className="text-xs text-slate-500">
              {localAgent ? `${localAgent.host}:${localAgent.port}` : 'Unknown'}
            </div>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-4">
            <div>
              <div className="text-sm text-slate-400">Availability</div>
              <div className={`text-sm font-medium ${localAgent?.available ? 'text-emerald-400' : 'text-slate-400'}`}>
                {localAgent?.available ? 'Available' : 'Unavailable'}
              </div>
            </div>
            <div>
              <div className="text-sm text-slate-400">Process</div>
              <div className={`text-sm font-medium ${localAgent?.process_running ? 'text-emerald-400' : 'text-slate-400'}`}>
                {localAgent?.process_running ? 'Running' : 'Stopped'}
              </div>
            </div>
            <div>
              <div className="text-sm text-slate-400">Reachable</div>
              <div className={`text-sm font-medium ${localAgent?.reachable ? 'text-emerald-400' : 'text-slate-400'}`}>
                {localAgent?.reachable ? 'Healthy' : 'Unreachable'}
              </div>
            </div>
            <div>
              <div className="text-sm text-slate-400">Tunnel</div>
              <div className="text-sm font-medium text-slate-300">
                {localAgent?.last_tunnel_status?.status || 'Unknown'}
              </div>
            </div>
          </div>
          {localAgentError && (
            <div className="mt-3 text-sm text-rose-400 flex items-center">
              <AlertCircle className="w-4 h-4 mr-1" />
              {localAgentError}
            </div>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              onClick={() => handleLocalAgentAction('start')}
              disabled={localAgentBusy}
              className="px-3 py-1 bg-emerald-600 text-white rounded text-sm hover:bg-emerald-700 disabled:opacity-50"
            >
              <Power className="w-4 h-4 inline mr-1" />
              Start
            </button>
            <button
              onClick={() => handleLocalAgentAction('stop')}
              disabled={localAgentBusy}
              className="px-3 py-1 bg-slate-600 text-white rounded text-sm hover:bg-slate-500 disabled:opacity-50"
            >
              Stop
            </button>
            <button
              onClick={() => handleLocalAgentAction('restart')}
              disabled={localAgentBusy}
              className="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
            >
              <RotateCcw className="w-4 h-4 inline mr-1" />
              Restart
            </button>
          </div>
          <div className="mt-4 border-t border-slate-700 pt-4">
            <div className="flex items-center">
              <Link2 className="w-4 h-4 text-blue-400 mr-2" />
              <span className="text-sm text-slate-300">Tunnel Control</span>
            </div>
            <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-2">
              <select
                value={tunnelProvider}
                onChange={(event) => setTunnelProvider(event.target.value)}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              >
                <option value="ngrok">ngrok</option>
                <option value="cloudflared">cloudflared</option>
                <option value="tailscale">tailscale</option>
              </select>
              <label className="flex items-center text-sm text-slate-400">
                <input
                  type="checkbox"
                  checked={tunnelFunnel}
                  onChange={(event) => setTunnelFunnel(event.target.checked)}
                  className="mr-2"
                />
                Enable funnel
              </label>
              <input
                type="text"
                placeholder="Token (optional)"
                value={tunnelToken}
                onChange={(event) => setTunnelToken(event.target.value)}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              />
              <input
                type="text"
                placeholder="Roots (optional, e.g. cwd)"
                value={tunnelRoots}
                onChange={(event) => setTunnelRoots(event.target.value)}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              />
            </div>
            <div className="mt-3 flex gap-2">
              <button
                onClick={() => handleTunnelAction('start')}
                disabled={localAgentBusy}
                className="px-3 py-1 bg-emerald-600 text-white rounded text-sm hover:bg-emerald-700 disabled:opacity-50"
              >
                Start Tunnel
              </button>
              <button
                onClick={() => handleTunnelAction('stop')}
                disabled={localAgentBusy}
                className="px-3 py-1 bg-slate-600 text-white rounded text-sm hover:bg-slate-500 disabled:opacity-50"
              >
                Stop Tunnel
              </button>
            </div>
            {localAgent?.last_tunnel_status?.url && (
              <div className="mt-2 text-xs text-slate-400">
                URL: {localAgent.last_tunnel_status.url}
              </div>
            )}
          </div>
        </div>

        <div className="bg-slate-800 rounded-lg p-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <Database className="w-5 h-5 text-blue-400 mr-2" />
              <h3 className="text-lg font-medium text-white">Tool Catalog</h3>
            </div>
            <span className="text-xs text-slate-500">{toolCatalog.length} tools</span>
          </div>
          {toolError && (
            <div className="mt-3 text-sm text-rose-400 flex items-center">
              <AlertCircle className="w-4 h-4 mr-1" />
              {toolError}
            </div>
          )}
          <div className="mt-4 space-y-2 max-h-56 overflow-y-auto pr-1">
            {toolCatalog.length === 0 && (
              <div className="text-sm text-slate-500">No tools registered.</div>
            )}
            {toolCatalog.map((tool) => (
              <div key={tool.tool_id} className="flex items-center justify-between bg-slate-700 rounded px-3 py-2">
                <div>
                  <div className="text-sm text-white">{tool.name}</div>
                  <div className="text-xs text-slate-400">Owner: {tool.owner}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`px-2 py-0.5 rounded text-xs ${getToolStatusClass(tool.status)}`}>
                    {tool.status}
                  </span>
                  <button
                    onClick={() => handleToolStatusUpdate(tool.tool_id, 'approved')}
                    disabled={toolBusy}
                    className="text-xs text-emerald-300 hover:text-emerald-200"
                  >
                    Approve
                  </button>
                  <button
                    onClick={() => handleToolStatusUpdate(tool.tool_id, 'disabled')}
                    disabled={toolBusy}
                    className="text-xs text-rose-300 hover:text-rose-200"
                  >
                    Disable
                  </button>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 border-t border-slate-700 pt-4 space-y-2">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
              <input
                type="text"
                placeholder="tool_id"
                value={toolDraft.tool_id}
                onChange={(event) => setToolDraft({ ...toolDraft, tool_id: event.target.value })}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              />
              <input
                type="text"
                placeholder="name"
                value={toolDraft.name}
                onChange={(event) => setToolDraft({ ...toolDraft, name: event.target.value })}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              />
              <input
                type="text"
                placeholder="owner"
                value={toolDraft.owner}
                onChange={(event) => setToolDraft({ ...toolDraft, owner: event.target.value })}
                className="bg-slate-700 text-slate-200 text-sm rounded px-2 py-1"
              />
            </div>
            <button
              onClick={handleAddTool}
              disabled={toolBusy}
              className="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
            >
              <Plus className="w-4 h-4 inline mr-1" />
              Add Tool
            </button>
          </div>
        </div>
      </div>

      {/* Current Metrics */}
      {Object.keys(metrics).length > 0 && (
        <div className="bg-slate-800 rounded-lg p-6">
          <h3 className="text-lg font-medium text-white mb-4">Current Performance Metrics</h3>
          <div className="space-y-4">
            {Object.entries(metrics).map(([componentId, componentMetrics]) => (
              <div key={componentId} className="border border-slate-700 rounded-lg p-4">
                <h4 className="font-medium text-white mb-3">{componentId}</h4>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="flex items-center">
                    <Cpu className="w-4 h-4 text-blue-400 mr-2" />
                    <div>
                      <div className="text-sm text-slate-300">CPU Usage</div>
                      <div className="text-lg font-medium text-white">{formatPercent(componentMetrics.cpu_usage)}</div>
                    </div>
                  </div>
                  <div className="flex items-center">
                    <MemoryStick className="w-4 h-4 text-green-400 mr-2" />
                    <div>
                      <div className="text-sm text-slate-300">Memory Usage</div>
                      <div className="text-lg font-medium text-white">{formatPercent(componentMetrics.memory_usage)}</div>
                    </div>
                  </div>
                  <div className="flex items-center">
                    <Network className="w-4 h-4 text-purple-400 mr-2" />
                    <div>
                      <div className="text-sm text-slate-300">Network Latency</div>
                      <div className="text-lg font-medium text-white">{formatLatency(componentMetrics.network_latency)}</div>
                    </div>
                  </div>
                  <div className="flex items-center">
                    <TrendingUp className="w-4 h-4 text-orange-400 mr-2" />
                    <div>
                      <div className="text-sm text-slate-300">Throughput</div>
                      <div className="text-lg font-medium text-white">{formatThroughput(componentMetrics.throughput)}</div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Performance Improvements */}
      {Object.keys(improvements).length > 0 && (
        <div className="bg-slate-800 rounded-lg p-6">
          <h3 className="text-lg font-medium text-white mb-4">Performance Improvements</h3>
          <div className="space-y-4">
            {Object.entries(improvements).map(([componentId, improvement]) => (
              <div key={componentId} className="border border-slate-700 rounded-lg p-4">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-medium text-white">{componentId}</h4>
                  <div className="text-xs text-slate-500">
                    Baseline: {new Date(improvement.baseline_established).toLocaleDateString()}
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div>
                    <div className="text-sm text-slate-300">CPU Usage</div>
                    <div className={`text-lg font-medium ${getImprovementColor(improvement.improvements.cpu_usage.improvement_percent)}`}>
                      {improvement.improvements.cpu_usage.improvement_percent > 0 ? '+' : ''}{formatPercent(improvement.improvements.cpu_usage.improvement_percent)}
                    </div>
                    <div className="text-xs text-slate-500">
                      {formatPercent(improvement.improvements.cpu_usage.baseline)} → {formatPercent(improvement.improvements.cpu_usage.current)}
                    </div>
                  </div>
                  <div>
                    <div className="text-sm text-slate-300">Memory Usage</div>
                    <div className={`text-lg font-medium ${getImprovementColor(improvement.improvements.memory_usage.improvement_percent)}`}>
                      {improvement.improvements.memory_usage.improvement_percent > 0 ? '+' : ''}{formatPercent(improvement.improvements.memory_usage.improvement_percent)}
                    </div>
                    <div className="text-xs text-slate-500">
                      {formatPercent(improvement.improvements.memory_usage.baseline)} → {formatPercent(improvement.improvements.memory_usage.current)}
                    </div>
                  </div>
                  <div>
                    <div className="text-sm text-slate-300">Network Latency</div>
                    <div className={`text-lg font-medium ${getImprovementColor(improvement.improvements.network_latency.improvement_percent)}`}>
                      {improvement.improvements.network_latency.improvement_percent > 0 ? '+' : ''}{formatPercent(improvement.improvements.network_latency.improvement_percent)}
                    </div>
                    <div className="text-xs text-slate-500">
                      {formatLatency(improvement.improvements.network_latency.baseline)} → {formatLatency(improvement.improvements.network_latency.current)}
                    </div>
                  </div>
                  <div>
                    <div className="text-sm text-slate-300">Throughput</div>
                    <div className={`text-lg font-medium ${getImprovementColor(-improvement.improvements.throughput.improvement_percent)}`}>
                      {improvement.improvements.throughput.improvement_percent > 0 ? '+' : ''}{formatPercent(improvement.improvements.throughput.improvement_percent)}
                    </div>
                    <div className="text-xs text-slate-500">
                      {formatThroughput(improvement.improvements.throughput.baseline)} → {formatThroughput(improvement.improvements.throughput.current)}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Savings Report */}
      <div className="bg-slate-800 rounded-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center">
            <FileText className="w-5 h-5 text-blue-400 mr-2" />
            <h3 className="text-lg font-medium text-white">Optimization Savings Report</h3>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => fetchSavingsReport(false)}
              disabled={savingsBusy}
              className="px-3 py-1 bg-slate-700 text-slate-200 rounded text-sm hover:bg-slate-600 disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 inline mr-1 ${savingsBusy ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              onClick={() => fetchSavingsReport(true)}
              disabled={savingsBusy}
              className="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
            >
              <Download className="w-4 h-4 inline mr-1" />
              Save
            </button>
            <button
              onClick={handleCopyReport}
              disabled={!savingsReport}
              className="px-3 py-1 bg-slate-600 text-white rounded text-sm hover:bg-slate-500 disabled:opacity-50"
            >
              <Clipboard className="w-4 h-4 inline mr-1" />
              Copy
            </button>
          </div>
        </div>

        {savingsError && (
          <div className="mb-3 text-sm text-rose-400 flex items-center">
            <AlertCircle className="w-4 h-4 mr-1" />
            {savingsError}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Generated</div>
            <div className="text-sm text-slate-100">
              {savingsReport?.generated_at ? new Date(savingsReport.generated_at).toLocaleString() : '—'}
            </div>
          </div>
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Components</div>
            <div className="text-sm text-slate-100">{componentCount}</div>
          </div>
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Avg Pool Reuse</div>
            <div className="text-sm text-slate-100">{poolReuseRates.length ? `${avgPoolReuse.toFixed(1)}%` : '—'}</div>
          </div>
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Cache Hit Rate</div>
            <div className="text-sm text-slate-100">{cacheHitRate !== undefined ? `${(cacheHitRate * 100).toFixed(1)}%` : '—'}</div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Potential Memory Savings</div>
            <div className="text-sm text-slate-100">
              {consolidationSavings?.memory_mb !== undefined ? `${consolidationSavings.memory_mb.toFixed(1)} MB` : '—'}
            </div>
          </div>
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Potential CPU Savings</div>
            <div className="text-sm text-slate-100">
              {consolidationSavings?.cpu_percent !== undefined ? `${consolidationSavings.cpu_percent.toFixed(1)}%` : '—'}
            </div>
          </div>
          <div className="bg-slate-900/40 rounded-lg p-3">
            <div className="text-xs text-slate-400">Plugins Reduced</div>
            <div className="text-sm text-slate-100">
              {consolidationSavings?.plugins_reduced !== undefined ? consolidationSavings.plugins_reduced : '—'}
            </div>
          </div>
        </div>

        <div>
          <div className="text-sm text-slate-300 mb-2">Report JSON</div>
          <textarea
            readOnly
            className="w-full h-48 bg-slate-900 text-slate-200 text-xs rounded p-3 font-mono border border-slate-700"
            value={savingsReport ? JSON.stringify(savingsReport, null, 2) : 'No report loaded.'}
          />
        </div>
      </div>

      {/* Recent Events */}
      {status?.recent_events && status.recent_events.length > 0 && (
        <div className="bg-slate-800 rounded-lg p-6">
          <h3 className="text-lg font-medium text-white mb-4">Recent Optimization Events</h3>
          <div className="space-y-2">
            {status.recent_events.slice(0, 10).map((event, index) => (
              <div key={index} className="flex items-start space-x-3 p-3 bg-slate-700 rounded">
                <div className={`w-2 h-2 rounded-full mt-2 ${
                  event.level === 'ERROR' ? 'bg-rose-400' :
                  event.level === 'WARNING' ? 'bg-yellow-400' :
                  'bg-blue-400'
                }`} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-white">{event.component}</span>
                    <span className="text-xs text-slate-500">
                      {new Date(event.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-sm text-slate-300 mt-1">{event.message}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default OptimizationPanel;
