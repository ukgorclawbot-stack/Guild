import React, { useMemo, useState } from 'react';

type ControlLink = {
  id: string;
  label: string;
  description: string;
  url: string;
  status: string;
};

type RegistryNode = {
  id: string;
  name?: string;
  type?: string;
  source?: string;
  version?: string;
  running?: boolean;
  mesh_registered?: boolean;
  health?: string;
  capabilities?: string[];
  interfaces?: Array<{ endpoint?: string | null }>;
};

type RegistryStatus = {
  total?: number;
  running?: number;
  mesh_registered?: number;
};

type RegistryCapabilityEntry = {
  name: string;
  providers: string[];
};

type CapabilityProvider = {
  id: string;
  type: string;
  display_name?: string;
  source?: string;
  hive?: string;
  module_id?: string;
};

type CapabilityProviderEntry = {
  name: string;
  providers: CapabilityProvider[];
};

type CapabilityProviderSummary = {
  modules?: number;
  plugin_local?: number;
  plugin_runtime?: number;
  capabilities?: number;
};

type ProjectShellEntry = {
  module_id: string;
  display_name: string;
  root: string | null;
  project_count: number;
  projects: Array<Record<string, unknown>>;
  verification_ok?: boolean | null;
};

type UiImageEntry = {
  name: string;
  path: string;
  updated_at?: string;
};

type ControlCenterTabProps = {
  apiBase: string;
  controlLinks: ControlLink[];
  registryNodes: RegistryNode[];
  registryStatus: RegistryStatus | null;
  registryError: string | null;
  registryCapabilityEntries: RegistryCapabilityEntry[];
  capabilityProviderEntries: CapabilityProviderEntry[];
  capabilityProviderSummary: CapabilityProviderSummary | null;
  projectShellEntries: ProjectShellEntry[];
  capabilityName: string;
  capabilityProvider: string;
  capabilityArgs: string;
  capabilityError: string | null;
  capabilityResult: string | null;
  capabilityBusy: boolean;
  onCapabilityNameChange: (value: string) => void;
  onCapabilityProviderChange: (value: string) => void;
  onCapabilityArgsChange: (value: string) => void;
  onInvokeCapability: () => void;
  onClearCapability: () => void;
  uiImageAutoRefresh: boolean;
  uiImageIntervalSec: number;
  onUiImageAutoRefreshChange: (value: boolean) => void;
  onUiImageIntervalChange: (value: number) => void;
  onUiImageRefresh: () => void;
  onUiImageCapture: () => void;
  uiImageCaptureBusy: boolean;
  uiImageCaptureError: string | null;
  uiImageCaptureResult: Record<string, unknown> | null;
  uiImages: UiImageEntry[];
  uiImageError: string | null;
  pluginCommandId: string;
  pluginCommandName: string;
  pluginCommandArgs: string;
  pluginCommandError: string | null;
  pluginCommandResult: string | null;
  pluginCommandBusy: boolean;
  onPluginCommandIdChange: (value: string) => void;
  onPluginCommandNameChange: (value: string) => void;
  onPluginCommandArgsChange: (value: string) => void;
  onInvokePluginCommand: () => void;
  onClearPluginCommand: () => void;
  onOpenLink: (url: string) => void;
  resolveUiImageUrl: (path: string) => string;
  formatMaybe: (value: unknown) => string;
  allowScreenshots: boolean;
  selfReviewEnabled: boolean;
};

const ControlCenterTab: React.FC<ControlCenterTabProps> = ({
  apiBase,
  controlLinks,
  registryNodes,
  registryStatus,
  registryError,
  registryCapabilityEntries,
  capabilityProviderEntries,
  capabilityProviderSummary,
  projectShellEntries,
  capabilityName,
  capabilityProvider,
  capabilityArgs,
  capabilityError,
  capabilityResult,
  capabilityBusy,
  onCapabilityNameChange,
  onCapabilityProviderChange,
  onCapabilityArgsChange,
  onInvokeCapability,
  onClearCapability,
  uiImageAutoRefresh,
  uiImageIntervalSec,
  onUiImageAutoRefreshChange,
  onUiImageIntervalChange,
  onUiImageRefresh,
  onUiImageCapture,
  uiImageCaptureBusy,
  uiImageCaptureError,
  uiImageCaptureResult,
  uiImages,
  uiImageError,
  pluginCommandId,
  pluginCommandName,
  pluginCommandArgs,
  pluginCommandError,
  pluginCommandResult,
  pluginCommandBusy,
  onPluginCommandIdChange,
  onPluginCommandNameChange,
  onPluginCommandArgsChange,
  onInvokePluginCommand,
  onClearPluginCommand,
  onOpenLink,
  resolveUiImageUrl,
  formatMaybe,
  allowScreenshots,
  selfReviewEnabled,
}) => {
  const projectTypeOptions = useMemo(() => {
    const types = new Set<string>();
    projectShellEntries.forEach((entry) => {
      entry.projects.forEach((item) => {
        if (item.type) {
          types.add(String(item.type));
        }
      });
    });
    return ['all', ...Array.from(types).sort()];
  }, [projectShellEntries]);

  const [projectTypeFilter, setProjectTypeFilter] = useState('all');

  const filteredProjectShellEntries = useMemo(() => {
    if (projectTypeFilter === 'all') {
      return projectShellEntries;
    }
    return projectShellEntries
      .map((entry) => {
        const filteredProjects = entry.projects.filter(
          (item) => String(item.type) === projectTypeFilter
        );
        return {
          ...entry,
          projects: filteredProjects,
          project_count: filteredProjects.length,
        };
      })
      .filter((entry) => entry.projects.length > 0);
  }, [projectShellEntries, projectTypeFilter]);

  return (
    <section className="mb-8 bg-slate-900 rounded-2xl border border-slate-800 p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h3 className="text-lg font-semibold text-white">AAS Control Center</h3>
          <p className="text-sm text-slate-400">Jump between subsystems, dashboards, and plugin surfaces.</p>
        </div>
        <button
          onClick={() => onOpenLink(apiBase)}
          className="px-3 py-2 text-xs font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
        >
          Open Mission Control
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {controlLinks.map(link => (
          <div key={link.id} className="p-4 rounded-xl border border-slate-800 bg-slate-800/40">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-white">{link.label}</p>
                <p className="text-xs text-slate-400 mt-1">{link.description}</p>
              </div>
              <span className="text-[10px] px-2 py-1 rounded-full bg-slate-900 border border-slate-700 text-slate-300">
                {link.status}
              </span>
            </div>
            <div className="mt-4 flex items-center justify-between gap-2">
              <span className="text-[10px] text-slate-500 truncate" title={link.url}>{link.url}</span>
              <button
                onClick={() => onOpenLink(link.url)}
                className="px-3 py-1 text-xs font-semibold text-indigo-200 bg-indigo-500/10 border border-indigo-500/30 rounded-lg hover:bg-indigo-500/20"
              >
                Open
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Plugin Inventory</h4>
            <p className="text-xs text-slate-400">Unified view of runtime, local, and service nodes.</p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
            <span>Total {registryStatus?.total ?? registryNodes.length}</span>
            <span>Running {registryStatus?.running ?? 0}</span>
            <span>Mesh {registryStatus?.mesh_registered ?? 0}</span>
          </div>
        </div>

        {registryError && (
          <div className="mb-4 p-3 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-100 text-xs">
            Registry error: {registryError}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {registryNodes.map(node => {
            const statusLabel = formatMaybe(node.health) || (node.running ? 'running' : 'unknown');
            const statusClass = node.running
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
              : 'bg-slate-900 border-slate-700 text-slate-300';
            const endpoint = node.interfaces?.[0]?.endpoint;

            return (
              <div key={node.id} className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-white">{node.name || node.id}</p>
                    <p className="text-xs text-slate-400 mt-1">{node.type || 'plugin'} · {node.source || 'local'}</p>
                    <p className="text-[10px] text-slate-500 mt-1">v{node.version || '0.0.0'}</p>
                  </div>
                  <span className={`text-[10px] px-2 py-1 rounded-full border ${statusClass}`}>
                    {statusLabel}
                  </span>
                </div>
                <div className="mt-3 text-[10px] text-slate-500">
                  Capabilities {node.capabilities?.length ?? 0}
                  {node.mesh_registered ? ' · mesh' : ''}
                </div>
                {endpoint && (
                  <div className="mt-3 flex items-center justify-between gap-2">
                    <span className="text-[10px] text-slate-500 truncate" title={endpoint}>{endpoint}</span>
                    <button
                      onClick={() => onOpenLink(endpoint)}
                      className="px-3 py-1 text-xs font-semibold text-indigo-200 bg-indigo-500/10 border border-indigo-500/30 rounded-lg hover:bg-indigo-500/20"
                    >
                      Open
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Capability Catalog</h4>
            <p className="text-xs text-slate-400">Provider mapping from the hub registry.</p>
          </div>
          <span className="text-xs text-slate-400">{registryCapabilityEntries.length} capabilities</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {registryCapabilityEntries.map(entry => (
            <div key={entry.name} className="p-4 rounded-xl border border-slate-800 bg-slate-800/30">
              <p className="text-sm font-semibold text-white">{entry.name}</p>
              <p className="text-[10px] text-slate-400 mt-2">
                Providers: {entry.providers.length ? entry.providers.join(', ') : '—'}
              </p>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Project Shells</h4>
            <p className="text-xs text-slate-400">Top-level tools with project manifests.</p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
            <span>{filteredProjectShellEntries.length} modules</span>
            <select
              value={projectTypeFilter}
              onChange={(event) => setProjectTypeFilter(event.target.value)}
              className="text-[10px] bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-300"
            >
              {projectTypeOptions.map((option) => (
                <option key={option} value={option}>
                  {option === 'all' ? 'All types' : option}
                </option>
              ))}
            </select>
          </div>
        </div>

        {filteredProjectShellEntries.length === 0 && (
          <p className="text-xs text-slate-500 italic">No project shells detected yet.</p>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filteredProjectShellEntries.map(entry => {
            const statusClass = entry.verification_ok === false
              ? 'bg-amber-500/10 border-amber-500/30 text-amber-200'
              : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200';
            const projectTypes = entry.projects
              .map(item => item.type)
              .filter(Boolean)
              .map(item => String(item));
            const uniqueTypes = Array.from(new Set(projectTypes)).slice(0, 6);
            const projectPaths = entry.projects
              .map(item => item.path)
              .filter(Boolean)
              .map(item => String(item));
            const previewPaths = projectPaths.slice(0, 6);
            return (
              <div key={entry.module_id} className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-white">{entry.display_name}</p>
                    <p className="text-xs text-slate-500 mt-1">{entry.module_id}</p>
                    {entry.root && (
                      <p className="text-[10px] text-slate-500 mt-1">{entry.root}</p>
                    )}
                  </div>
                  <span className={`text-[10px] px-2 py-1 rounded-full border ${statusClass}`}>
                    {entry.verification_ok === false ? 'needs attention' : 'ok'}
                  </span>
                </div>
                <div className="mt-3 text-[10px] text-slate-400">
                  Projects {entry.project_count}
                </div>
                {uniqueTypes.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2 text-[10px]">
                    {uniqueTypes.map(type => (
                      <span
                        key={`${entry.module_id}-${type}`}
                        className="px-2 py-1 rounded-full border bg-slate-800 border-slate-700 text-slate-300"
                      >
                        {type}
                      </span>
                    ))}
                  </div>
                )}
                {previewPaths.length > 0 && (
                  <div className="mt-3 space-y-1 text-[10px] text-slate-500">
                    {previewPaths.map((path) => (
                      <div key={`${entry.module_id}-${path}`} className="truncate" title={path}>
                        {path}
                      </div>
                    ))}
                    {projectPaths.length > previewPaths.length && (
                      <div className="text-slate-600">
                        +{projectPaths.length - previewPaths.length} more
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Capabilities (Providers)</h4>
            <p className="text-xs text-slate-400">Module hives vs plugin runtime coverage.</p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
            <span>Modules {capabilityProviderSummary?.modules ?? 0}</span>
            <span>Local {capabilityProviderSummary?.plugin_local ?? 0}</span>
            <span>Runtime {capabilityProviderSummary?.plugin_runtime ?? 0}</span>
            <span>Total {capabilityProviderSummary?.capabilities ?? capabilityProviderEntries.length}</span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {capabilityProviderEntries.map(entry => (
            <div key={entry.name} className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
              <p className="text-sm font-semibold text-white">{entry.name}</p>
              <div className="mt-3 flex flex-wrap gap-2 text-[10px]">
                {entry.providers.length === 0 && (
                  <span className="text-slate-500">No providers</span>
                )}
                {entry.providers.map(provider => {
                  const label = provider.display_name || provider.id;
                  const type = provider.type || 'plugin_local';
                  const chipClass = type === 'module'
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                    : type === 'plugin_runtime'
                      ? 'bg-amber-500/10 border-amber-500/30 text-amber-200'
                      : 'bg-slate-800 border-slate-700 text-slate-300';
                  return (
                    <span
                      key={`${entry.name}-${provider.id}-${type}`}
                      className={`px-2 py-1 rounded-full border ${chipClass}`}
                      title={`${label} · ${type}`}
                    >
                      {label}
                    </span>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Capability Invoke</h4>
            <p className="text-xs text-slate-400">Run a capability through the hub router.</p>
          </div>
          <button
            onClick={onClearCapability}
            className="text-xs text-slate-300 hover:text-white"
          >
            Clear
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
            <label className="block text-[10px] uppercase tracking-wider text-slate-500">Capability</label>
            <input
              list="capability-options"
              value={capabilityName}
              onChange={(event) => onCapabilityNameChange(event.target.value)}
              placeholder="assistant.chat"
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />
            <datalist id="capability-options">
              {registryCapabilityEntries.map(entry => (
                <option key={entry.name} value={entry.name} />
              ))}
            </datalist>

            <label className="mt-4 block text-[10px] uppercase tracking-wider text-slate-500">Provider (optional)</label>
            <input
              list="capability-provider-options"
              value={capabilityProvider}
              onChange={(event) => onCapabilityProviderChange(event.target.value)}
              placeholder="runtime_echo"
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />
            <datalist id="capability-provider-options">
              {registryNodes.map(node => (
                <option key={node.id} value={node.id}>{node.name || node.id}</option>
              ))}
            </datalist>

            <label className="mt-4 block text-[10px] uppercase tracking-wider text-slate-500">Args (JSON)</label>
            <textarea
              value={capabilityArgs}
              onChange={(event) => onCapabilityArgsChange(event.target.value)}
              rows={4}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-[11px] text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />

            {capabilityError && (
              <p className="mt-3 text-xs text-rose-300">{capabilityError}</p>
            )}
            <button
              onClick={onInvokeCapability}
              disabled={capabilityBusy}
              className="mt-4 px-3 py-2 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded-lg hover:bg-emerald-500/20 disabled:opacity-60"
            >
              {capabilityBusy ? 'Invoking…' : 'Invoke Capability'}
            </button>
          </div>

          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="flex items-center justify-between">
              <h5 className="text-xs uppercase tracking-wider text-slate-500">Result</h5>
              {capabilityResult && (
                <button
                  onClick={() => navigator.clipboard.writeText(capabilityResult)}
                  className="text-[10px] text-slate-400 hover:text-slate-200"
                >
                  Copy
                </button>
              )}
            </div>
            <pre className="mt-3 text-[11px] text-slate-200 whitespace-pre-wrap">
              {capabilityResult || 'No capability invoked yet.'}
            </pre>
          </div>
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Local UI Imaging</h4>
            <p className="text-xs text-slate-400">Latest local agent screenshots from `artifacts/ui_audits/`.</p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-[10px] text-slate-400">
              <input
                type="checkbox"
                checked={uiImageAutoRefresh}
                onChange={(event) => onUiImageAutoRefreshChange(event.target.checked)}
                className="accent-indigo-500"
              />
              Auto refresh
            </label>
            <select
              value={uiImageIntervalSec}
              onChange={(event) => onUiImageIntervalChange(Number(event.target.value))}
              className="text-[10px] bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-300"
            >
              <option value={30}>30s</option>
              <option value={60}>60s</option>
              <option value={120}>2m</option>
              <option value={300}>5m</option>
            </select>
            <button
              onClick={onUiImageRefresh}
              className="text-xs text-slate-300 hover:text-white"
            >
              Refresh
            </button>
            <button
              onClick={onUiImageCapture}
              disabled={uiImageCaptureBusy || !allowScreenshots || !selfReviewEnabled}
              className="px-3 py-1.5 text-xs font-semibold text-emerald-200 bg-emerald-500/10 border border-emerald-500/30 rounded-lg hover:bg-emerald-500/20 disabled:opacity-60"
            >
              {uiImageCaptureBusy ? 'Capturing…' : 'Capture Now'}
            </button>
          </div>
        </div>

        {uiImageCaptureError && (
          <div className="mb-4 p-3 rounded-lg border border-rose-500/40 bg-rose-500/10 text-rose-100 text-xs">
            Capture failed: {uiImageCaptureError}
          </div>
        )}
        {uiImageCaptureResult && (
          <div className="mb-4 text-[10px] text-slate-500">
            Last capture: {String(uiImageCaptureResult.run_id || '')}
          </div>
        )}
        {uiImageError && (
          <div className="mb-4 p-3 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-100 text-xs">
            UI imaging error: {uiImageError}
          </div>
        )}

        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3">
          {uiImages.map(image => (
            <button
              key={image.path}
              onClick={() => onOpenLink(resolveUiImageUrl(image.path))}
              className="group text-left rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden"
            >
              <img
                src={resolveUiImageUrl(image.path)}
                alt={image.name}
                loading="lazy"
                className="w-full h-28 object-cover group-hover:opacity-90"
              />
              <div className="p-2">
                <p className="text-[10px] text-slate-300 truncate">{image.name}</p>
                {image.updated_at && (
                  <p className="text-[10px] text-slate-500">
                    {new Date(image.updated_at).toLocaleString()}
                  </p>
                )}
              </div>
            </button>
          ))}
        </div>
      </div>

      <div className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h4 className="text-base font-semibold text-white">Plugin Command Console</h4>
            <p className="text-xs text-slate-400">Invoke registered plugin commands via the hub.</p>
          </div>
          <button
            onClick={onClearPluginCommand}
            className="text-xs text-slate-300 hover:text-white"
          >
            Clear
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
            <label className="block text-[10px] uppercase tracking-wider text-slate-500">Plugin ID</label>
            <input
              list="plugin-inventory-options"
              value={pluginCommandId}
              onChange={(event) => onPluginCommandIdChange(event.target.value)}
              placeholder="plugin_inventory"
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />
            <datalist id="plugin-inventory-options">
              {registryNodes.map(node => (
                <option key={node.id} value={node.id}>{node.name || node.id}</option>
              ))}
            </datalist>

            <label className="mt-4 block text-[10px] uppercase tracking-wider text-slate-500">Command</label>
            <input
              value={pluginCommandName}
              onChange={(event) => onPluginCommandNameChange(event.target.value)}
              placeholder="inventory.list"
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />

            <label className="mt-4 block text-[10px] uppercase tracking-wider text-slate-500">Args (JSON)</label>
            <textarea
              value={pluginCommandArgs}
              onChange={(event) => onPluginCommandArgsChange(event.target.value)}
              rows={4}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-[11px] text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />

            {pluginCommandError && (
              <p className="mt-3 text-xs text-rose-300">{pluginCommandError}</p>
            )}

            <div className="mt-4 flex items-center gap-3">
              <button
                onClick={onInvokePluginCommand}
                disabled={pluginCommandBusy}
                className="px-3 py-2 text-xs font-semibold text-indigo-200 bg-indigo-500/10 border border-indigo-500/30 rounded-lg hover:bg-indigo-500/20 disabled:opacity-60"
              >
                {pluginCommandBusy ? 'Running…' : 'Invoke Command'}
              </button>
              <span className="text-[10px] text-slate-500">POST /plugins/{'{plugin_id}'}/command</span>
            </div>
          </div>

          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="flex items-center justify-between mb-3">
              <p className="text-xs font-semibold text-slate-300">Result</p>
              {pluginCommandResult && (
                <button
                  onClick={() => navigator.clipboard.writeText(pluginCommandResult)}
                  className="text-[10px] text-slate-400 hover:text-slate-200"
                >
                  Copy
                </button>
              )}
            </div>
            <pre className="min-h-[160px] whitespace-pre-wrap text-[11px] text-slate-300">
              {pluginCommandResult || 'No command executed yet.'}
            </pre>
          </div>
        </div>
      </div>
    </section>
  );
};

export default ControlCenterTab;
