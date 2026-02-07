import React from 'react';
import { useCallback, useMemo, useState } from 'react';
import AgentCard from '../components/AgentCard';
import type { AgentSort, AgentSummary, HealthSummary, HiveStatusSummary, SwarmNodeStatus } from '../types/missionControl';

type HealthTabProps = {
  dataErrors: Record<string, string | undefined>;
  panelUpdatedAt: { agents: number | null; health: number | null };
  filteredAgents: AgentSummary[];
  agents: AgentSummary[];
  refreshAgentsOnly: () => void;
  agentSearch: string;
  setAgentSearch: React.Dispatch<React.SetStateAction<string>>;
  agentSort: AgentSort;
  setAgentSort: React.Dispatch<React.SetStateAction<AgentSort>>;
  agentShowIdle: boolean;
  setAgentShowIdle: React.Dispatch<React.SetStateAction<boolean>>;
  isLoading: boolean;
  health: HealthSummary | null;
  hivesStatus?: HiveStatusSummary | null;
  swarmNodes?: SwarmNodeStatus[];
  swarmActionBusyId?: string | null;
  getSwarmNodeActions?: (node: SwarmNodeStatus) => Array<{
    id: string;
    label: string;
    type: 'capability' | 'ping';
    capability?: string;
    provider?: string;
  }>;
  onSwarmAction?: (node: SwarmNodeStatus, action: { id: string; label: string; type: 'capability' | 'ping'; capability?: string; provider?: string }) => void;
  formatAgeFromMs: (value: number | null | undefined) => string;
  setSelectedAgent: (agent: AgentSummary) => void;
  HealthMetric: React.ComponentType<{ label: string; value: string; progress: number; color: string }>;
};

type SwarmMapNode = { node: SwarmNodeStatus; nodeId: string; status: string; x: number; y: number };
type SwarmCluster = { type: string; x: number; y: number; count: number };

const HealthTab: React.FC<HealthTabProps> = ({
  dataErrors,
  panelUpdatedAt,
  filteredAgents,
  agents,
  refreshAgentsOnly,
  agentSearch,
  setAgentSearch,
  agentSort,
  setAgentSort,
  agentShowIdle,
  setAgentShowIdle,
  isLoading,
  health,
  hivesStatus,
  swarmNodes,
  swarmActionBusyId,
  getSwarmNodeActions,
  onSwarmAction,
  formatAgeFromMs,
  setSelectedAgent,
  HealthMetric,
}) => {
  const hiveInfo = hivesStatus ?? health?.metrics?.hives;
  const hiveModules = Array.isArray(hiveInfo?.modules) ? hiveInfo?.modules : [];
  const hiveCount = hiveInfo?.count ?? hiveModules.length;
  const hiveStatusLabel = dataErrors.hives
    ? 'error'
    : (health?.components?.hives
      || (hiveInfo ? (hiveModules.length ? 'active' : 'idle') : 'unknown'));
  const hiveStatusClass = hiveStatusLabel === 'active'
    ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
    : hiveStatusLabel === 'degraded'
      ? 'bg-amber-500/10 text-amber-300 border-amber-500/30'
      : hiveStatusLabel === 'error'
        ? 'bg-rose-500/10 text-rose-300 border-rose-500/30'
        : 'bg-slate-800 text-slate-300 border-slate-700';
  const [selectedSwarmNodeId, setSelectedSwarmNodeId] = useState<string | null>(null);
  const [swarmStatusFilter, setSwarmStatusFilter] = useState<'all' | 'online' | 'stale'>('all');
  const [swarmTypeFilter, setSwarmTypeFilter] = useState('all');
  const [swarmSearch, setSwarmSearch] = useState('');
  const [swarmClusterByType, setSwarmClusterByType] = useState(true);
  const swarmEntries = useMemo(() => (swarmNodes || []).slice().sort((a, b) => {
    const aAge = typeof a.age_sec === 'number' ? a.age_sec : 0;
    const bAge = typeof b.age_sec === 'number' ? b.age_sec : 0;
    return aAge - bAge;
  }), [swarmNodes]);
  const resolveSwarmStatus = useCallback((node: SwarmNodeStatus) => (
    node.status || (node.age_sec && node.age_sec > 120 ? 'stale' : 'online')
  ), []);
  const swarmTypeOptions = useMemo(() => {
    const types = new Set<string>();
    swarmEntries.forEach((node) => {
      if (node.node_type) types.add(node.node_type);
    });
    return Array.from(types).sort((a, b) => a.localeCompare(b));
  }, [swarmEntries]);
  const swarmFiltered = useMemo(() => {
    const query = swarmSearch.trim().toLowerCase();
    return swarmEntries.filter((node) => {
      const status = resolveSwarmStatus(node);
      if (swarmStatusFilter !== 'all' && status !== swarmStatusFilter) return false;
      if (swarmTypeFilter !== 'all' && node.node_type !== swarmTypeFilter) return false;
      if (query) {
        const haystack = `${node.node_id || ''} ${node.node_type || ''}`.toLowerCase();
        if (!haystack.includes(query)) return false;
      }
      return true;
    });
  }, [resolveSwarmStatus, swarmEntries, swarmSearch, swarmStatusFilter, swarmTypeFilter]);
  const swarmCounts = useMemo(() => {
    const counts = { online: 0, stale: 0 };
    swarmEntries.forEach((node) => {
      const status = resolveSwarmStatus(node);
      if (status === 'online') counts.online += 1;
      else counts.stale += 1;
    });
    return counts;
  }, [resolveSwarmStatus, swarmEntries]);
  const swarmMapLimit = 40;
  const swarmMapNodes = useMemo<{ nodes: SwarmMapNode[]; clusters: SwarmCluster[] }>(() => {
    const seeded = (value: string, seed: number) => {
      let hash = seed;
      for (let i = 0; i < value.length; i += 1) {
        hash = (hash * 31 + value.charCodeAt(i)) % 100000;
      }
      return hash;
    };
    const clamp = (value: number) => Math.max(5, Math.min(95, value));
    const nodes = swarmFiltered.slice(0, swarmMapLimit);
    if (!swarmClusterByType) {
      const mapped = nodes.map((node, index) => {
        const nodeId = node.node_id || `node-${index}`;
        const hashA = seeded(nodeId, 7);
        const hashB = seeded(nodeId, 17);
        const angle = (hashA % 360) * (Math.PI / 180);
        const radius = 14 + (hashB % 26);
        const x = clamp(50 + Math.cos(angle) * radius);
        const y = clamp(50 + Math.sin(angle) * radius);
        const status = resolveSwarmStatus(node);
        return {
          node,
          nodeId,
          status,
          x,
          y,
        };
      });
      return { nodes: mapped, clusters: [] };
    }
    const groups = new Map<string, SwarmNodeStatus[]>();
    nodes.forEach((node) => {
      const key = node.node_type || 'unknown';
      const bucket = groups.get(key) || [];
      bucket.push(node);
      groups.set(key, bucket);
    });
    const entries = Array.from(groups.entries());
    const cols = entries.length > 3 ? 3 : Math.max(1, entries.length);
    const rows = Math.ceil(entries.length / cols);
    const placed: SwarmMapNode[] = [];
    const clusters: SwarmCluster[] = [];
    entries.forEach(([group, items], idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const centerX = ((col + 0.5) / cols) * 100;
      const centerY = ((row + 0.5) / rows) * 100;
      const radius = Math.min(12, 6 + items.length * 0.8);
      clusters.push({ type: group, x: clamp(centerX), y: clamp(centerY), count: items.length });
      items.forEach((node, itemIndex) => {
        const nodeId = node.node_id || `${group}-${itemIndex}`;
        const angle = (itemIndex / Math.max(1, items.length)) * Math.PI * 2;
        const x = clamp(centerX + Math.cos(angle) * radius);
        const y = clamp(centerY + Math.sin(angle) * radius);
        placed.push({
          node,
          nodeId,
          status: resolveSwarmStatus(node),
          x,
          y,
        });
      });
    });
    return { nodes: placed, clusters };
  }, [resolveSwarmStatus, swarmClusterByType, swarmFiltered]);
  const swarmSelected = useMemo(
    () => swarmEntries.find((node) => node.node_id === selectedSwarmNodeId) || null,
    [swarmEntries, selectedSwarmNodeId]
  );

  return (
    <div className="space-y-4">
      {(dataErrors.agents || dataErrors.health || dataErrors.hives || dataErrors.swarm) && (
        <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm space-y-1">
          {dataErrors.agents && <p>Agents unavailable: {dataErrors.agents}</p>}
          {dataErrors.health && <p>Health metrics unavailable: {dataErrors.health}</p>}
          {dataErrors.hives && <p>Hive telemetry unavailable: {dataErrors.hives}</p>}
          {dataErrors.swarm && <p>Swarm mesh unavailable: {dataErrors.swarm}</p>}
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold text-white">Active Agent Fleet</h3>
              <p className="text-xs text-slate-500 mt-1">
                Updated {formatAgeFromMs(panelUpdatedAt.agents)} · Showing {filteredAgents.length}/{agents.length}
              </p>
            </div>
            <button
              onClick={() => refreshAgentsOnly()}
              className="text-xs text-slate-300 hover:text-white"
            >
              Retry
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2 mb-6 text-xs">
            <input
              type="text"
              value={agentSearch}
              onChange={(e) => setAgentSearch(e.target.value)}
              placeholder="Search agents..."
              className="flex-1 min-w-[180px] bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 placeholder:text-slate-600"
            />
            <select
              value={agentSort}
              onChange={(e) => setAgentSort(e.target.value as AgentSort)}
              className="bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
            >
              <option value="activity">Sort: Recent activity</option>
              <option value="tasks">Sort: Active tasks</option>
              <option value="name">Sort: Name</option>
            </select>
            <button
              onClick={() => setAgentShowIdle(prev => !prev)}
              className={`px-3 py-2 text-xs font-semibold border rounded ${
                agentShowIdle ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'
              }`}
            >
              {agentShowIdle ? 'Hide idle' : 'Show idle'}
            </button>
          </div>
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
            {!isLoading && !dataErrors.agents && agents.length > 0 && filteredAgents.length === 0 && (
              <p className="text-slate-500 italic">No agents match the current filters.</p>
            )}
            {filteredAgents.map(agent => (
              <AgentCard
                key={agent.session_id}
                agent={agent}
                onSelect={setSelectedAgent}
              />
            ))}
          </div>
        </section>

        <div className="space-y-8">
          <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
            <h3 className="text-lg font-semibold text-white mb-6">System Health Metrics</h3>
            <p className="text-xs text-slate-500 mb-4">Updated {formatAgeFromMs(panelUpdatedAt.health)}</p>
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

          <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
            <div className="flex items-start justify-between gap-4 mb-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Hive Status</h3>
                <p className="text-xs text-slate-500 mt-1">
                  Modules {hiveCount} · Updated {formatAgeFromMs(panelUpdatedAt.health)}
                </p>
              </div>
              <span className={`text-xs font-semibold px-3 py-1 border rounded-full ${hiveStatusClass}`}>
                {hiveStatusLabel}
              </span>
            </div>
            {!health && !hivesStatus && (
              <p className="text-slate-500 italic">No hive telemetry available</p>
            )}
            {health && hiveModules.length === 0 && (
              <p className="text-slate-500 italic">No module hives registered yet.</p>
            )}
            {hiveModules.length > 0 && (
              <div className="space-y-3">
                {hiveModules.map(module => {
                  const verificationOk = module?.verification?.ok;
                  const issues = module?.verification?.issues || [];
                  const moduleStatus = verificationOk === false ? 'degraded' : 'ok';
                  const moduleClass = verificationOk === false
                    ? 'bg-amber-500/10 text-amber-200 border-amber-500/20'
                    : 'bg-emerald-500/10 text-emerald-200 border-emerald-500/20';
                  return (
                    <div
                      key={module?.module_id || module?.display_name}
                      className="p-3 rounded-xl border border-slate-800 bg-slate-950/50 flex flex-col gap-2"
                    >
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <p className="text-sm font-semibold text-white">
                            {module?.display_name || module?.module_id || 'Unknown module'}
                          </p>
                          <p className="text-xs text-slate-500">{module?.module_id}</p>
                        </div>
                        <span className={`text-xs font-semibold px-2 py-1 rounded-full border ${moduleClass}`}>
                          {moduleStatus}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
                        <span>Pending acks: {module?.pending_acks ?? 0}</span>
                        <span>Capabilities: {module?.capability_count ?? module?.capabilities?.length ?? 0}</span>
                        {verificationOk === false && issues.length > 0 && (
                          <span className="text-amber-300">Issues: {issues.join(', ')}</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
            <div className="flex items-start justify-between gap-4 mb-4">
              <div>
                <h3 className="text-lg font-semibold text-white">Swarm Mesh</h3>
                <p className="text-xs text-slate-500 mt-1">
                  Nodes {swarmEntries.length} · Online {swarmCounts.online} · Stale {swarmCounts.stale}
                  {swarmFiltered.length !== swarmEntries.length && (
                    <> · Showing {swarmFiltered.length}</>
                  )}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs mb-4">
              <input
                value={swarmSearch}
                onChange={(event) => setSwarmSearch(event.target.value)}
                placeholder="Search nodes..."
                className="min-w-[160px] flex-1 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs text-slate-200 placeholder:text-slate-600"
              />
              <div className="flex items-center gap-1">
                {(['all', 'online', 'stale'] as const).map((status) => (
                  <button
                    key={`swarm-status-${status}`}
                    onClick={() => setSwarmStatusFilter(status)}
                    className={`px-2 py-1 rounded border ${swarmStatusFilter === status ? 'bg-indigo-500/10 text-indigo-200 border-indigo-500/30' : 'bg-slate-900 text-slate-400 border-slate-700'}`}
                  >
                    {status}
                  </button>
                ))}
              </div>
              <select
                value={swarmTypeFilter}
                onChange={(event) => setSwarmTypeFilter(event.target.value)}
                className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs text-slate-200"
              >
                <option value="all">All types</option>
                {swarmTypeOptions.map((type) => (
                  <option key={`swarm-type-${type}`} value={type}>{type}</option>
                ))}
              </select>
              <button
                onClick={() => setSwarmClusterByType((prev) => !prev)}
                className={`px-2 py-1 rounded border ${swarmClusterByType ? 'bg-indigo-500/10 text-indigo-200 border-indigo-500/30' : 'bg-slate-900 text-slate-400 border-slate-700'}`}
              >
                {swarmClusterByType ? 'Clustered' : 'Free'}
              </button>
            </div>
            {swarmEntries.length === 0 && (
              <p className="text-slate-500 italic">No swarm nodes registered yet.</p>
            )}
            {swarmEntries.length > 0 && swarmFiltered.length === 0 && (
              <p className="text-slate-500 italic">No nodes match the current filters.</p>
            )}
            {swarmEntries.length > 0 && (
              <div className="space-y-2">
                <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4">
                  <div className="flex items-center justify-between text-xs text-slate-500 mb-3">
                    <span>Active Swarm Map</span>
                    <div className="flex items-center gap-3">
                      <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-400"></span>Online</span>
                      <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-400"></span>Stale</span>
                    </div>
                  </div>
                  {swarmClusterByType && swarmTypeOptions.length > 0 && (
                    <div className="flex flex-wrap gap-2 text-[11px] text-slate-500 mb-3">
                      {swarmTypeOptions.map((type) => (
                        <span
                          key={`swarm-legend-${type}`}
                          className="px-2 py-0.5 rounded border border-slate-800 bg-slate-900/60"
                        >
                          {type}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="relative h-56 rounded-xl border border-slate-800 bg-slate-950/60 overflow-hidden">
                    {swarmClusterByType && swarmMapNodes.clusters.length > 0 && swarmMapNodes.clusters.map((cluster) => (
                      <div
                        key={`swarm-cluster-${cluster.type}`}
                        className="absolute text-[10px] text-slate-500"
                        style={{ left: `${cluster.x}%`, top: `${cluster.y}%`, transform: 'translate(-50%, -140%)' }}
                      >
                        {cluster.type} · {cluster.count}
                      </div>
                    ))}
                    {swarmMapNodes.nodes.map((item) => {
                      const isSelected = item.nodeId === selectedSwarmNodeId;
                      const dotClass = item.status === 'online'
                        ? 'bg-emerald-400'
                        : 'bg-amber-400';
                      return (
                        <button
                          key={`swarm-dot-${item.nodeId}`}
                          type="button"
                          onClick={() => setSelectedSwarmNodeId(item.nodeId)}
                          title={`${item.nodeId} (${item.status})`}
                          className={`absolute w-2.5 h-2.5 rounded-full ${dotClass} ${isSelected ? 'ring-2 ring-white' : ''} hover:scale-110 transition-transform`}
                          style={{ left: `${item.x}%`, top: `${item.y}%`, transform: 'translate(-50%, -50%)' }}
                        />
                      );
                    })}
                    {swarmFiltered.length > swarmMapLimit && (
                      <div className="absolute bottom-2 right-2 text-[10px] text-slate-500">
                        +{swarmFiltered.length - swarmMapLimit} more nodes
                      </div>
                    )}
                  </div>
                  {swarmSelected && (
                    <div className="mt-3 p-3 rounded-lg border border-slate-800 bg-slate-900/60 text-xs text-slate-300">
                      <div className="flex items-center justify-between">
                        <span className="text-white font-semibold">{swarmSelected.node_id}</span>
                        <span className="text-slate-400">{swarmSelected.node_type || 'unknown'}</span>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-400">
                        <span>Status: {swarmSelected.status || 'unknown'}</span>
                        <span>Age: {typeof swarmSelected.age_sec === 'number' ? `${Math.round(swarmSelected.age_sec)}s` : '—'}</span>
                        <span>Capabilities: {swarmSelected.capabilities?.length ?? 0}</span>
                      </div>
                    </div>
                  )}
                </div>
                {swarmFiltered.slice(0, 12).map((node) => {
                  const status = resolveSwarmStatus(node);
                  const statusClass = status === 'online'
                    ? 'bg-emerald-500/10 text-emerald-200 border-emerald-500/20'
                    : 'bg-amber-500/10 text-amber-200 border-amber-500/20';
                  const actions = getSwarmNodeActions ? getSwarmNodeActions(node) : [];
                  const isSelected = node.node_id && node.node_id === selectedSwarmNodeId;
                  return (
                    <div
                      key={node.node_id}
                      onClick={() => node.node_id && setSelectedSwarmNodeId(node.node_id)}
                      className={`p-3 rounded-xl border bg-slate-950/50 flex flex-col gap-2 cursor-pointer ${
                        isSelected ? 'border-indigo-500/40' : 'border-slate-800'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <p className="text-sm font-semibold text-white">
                            {node.node_id || 'unknown node'}
                          </p>
                          <p className="text-xs text-slate-500">{node.node_type || 'unknown type'}</p>
                        </div>
                        <span className={`text-xs font-semibold px-2 py-1 rounded-full border ${statusClass}`}>
                          {status}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
                        <span>Capabilities: {node.capabilities?.length ?? 0}</span>
                        <span>Age: {typeof node.age_sec === 'number' ? `${Math.round(node.age_sec)}s` : '—'}</span>
                      </div>
                      {actions.length > 0 && (
                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          {actions.map((action) => {
                            const busyKey = `${node.node_id}:${action.id}`;
                            return (
                              <button
                                key={`swarm-action-${node.node_id}-${action.id}`}
                                onClick={(event) => {
                                  event.stopPropagation();
                                  if (onSwarmAction) onSwarmAction(node, action);
                                }}
                                disabled={Boolean(swarmActionBusyId)}
                                className={`px-2 py-1 rounded border text-slate-200 hover:text-white disabled:opacity-60 ${
                                  action.id === 'restart'
                                    ? 'border-rose-500/40 text-rose-200'
                                    : action.id === 'stop'
                                      ? 'border-amber-500/40 text-amber-200'
                                      : action.id === 'ping'
                                        ? 'border-slate-700 text-slate-300'
                                        : 'border-emerald-500/30 text-emerald-200'
                                }`}
                                title={action.capability || action.id}
                              >
                                {swarmActionBusyId === busyKey ? 'Working…' : action.label}
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })}
                {swarmFiltered.length > 12 && (
                  <p className="text-[11px] text-slate-500">+{swarmFiltered.length - 12} more nodes</p>
                )}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
};

export default HealthTab;
