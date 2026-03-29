import React from 'react';
import { useMemo, useState } from 'react';
import { RefreshCw, Trash2, AlertTriangle, ShieldCheck, Settings2, Save, X, LineChart, Zap, Cpu, History } from 'lucide-react';

type StabilityMetrics = {
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  success_rate: number;
  fallback_activations: number;
  retries_attempted: number;
  circuit_breaker_trips: number;
  errors_by_category: Record<string, number>;
  errors_by_plugin: Record<string, number>;
  plugin_configs: Record<string, any>;
  optimization_history: Array<{ timestamp: string; plugin: string; old_config: any; new_config: any; reason: string }>;
  history: Array<{ timestamp: string; success_rate: number }>;
  last_updated: string;
};

type StabilityTabProps = {
  metrics: StabilityMetrics | null;
  isLoading: boolean;
  error: string | null;
  formatAgeFromMs: (value: number | null | undefined) => string;
  onReset?: () => Promise<void>;
  onUpdateConfig?: (pluginName: string, config: any) => Promise<void>;
  onRunStressTest?: (pluginName: string) => Promise<any>;
  onAutoTune?: (pluginName: string) => Promise<any>;
};

const StabilityTab: React.FC<StabilityTabProps> = ({
  metrics,
  isLoading,
  error,
  formatAgeFromMs,
  onReset,
  onUpdateConfig,
  onRunStressTest,
  onAutoTune,
}) => {
  const [resetting, setResetting] = useState(false);
  const [stressTesting, setStressTesting] = useState<string | null>(null);
  const [autoTuning, setAutoTuning] = useState<string | null>(null);
  const [editingPlugin, setEditingPlugin] = useState<string | null>(null);
  const [showOptHistory, setShowOptHistory] = useState(false);
  const [configValue, setConfigValue] = useState({ max_retries: 3, timeout_seconds: 30 });

  const handleReset = async () => {
    if (!onReset || !window.confirm('Are you sure you want to reset all stability metrics? This cannot be undone.')) return;
    setResetting(true);
    try {
      await onReset();
    } finally {
      setResetting(false);
    }
  };

  const handleStressTest = async (pluginName: string) => {
    if (!onRunStressTest) return;
    setStressTesting(pluginName);
    try {
      const results = await onRunStressTest(pluginName);
      alert(`Stress Test Results for ${pluginName}:\nSuccesses: ${results.success}\nFallbacks Triggered: ${results.fallback_used}\nFailures: ${results.failure}`);
    } finally {
      setStressTesting(null);
    }
  };

  const handleAutoTune = async (pluginName: string) => {
    if (!onAutoTune) return;
    setAutoTuning(pluginName);
    try {
      const results = await onAutoTune(pluginName);
      alert(`Auto-Tune Result for ${pluginName}:\n${results.reason}\n${results.optimized ? 'Configuration updated.' : 'No change needed.'}`);
    } finally {
      setAutoTuning(null);
    }
  };

  const handleUpdateConfig = async () => {
    if (!editingPlugin || !onUpdateConfig) return;
    try {
      await onUpdateConfig(editingPlugin, configValue);
      setEditingPlugin(null);
    } catch (err) {
      console.error('Failed to update config', err);
    }
  };

  const topPlugins = useMemo(() => {
    if (!metrics?.errors_by_plugin) return [];
    return Object.entries(metrics.errors_by_plugin)
      .sort(([, a], [, b]) => b - a)
      .slice(0, 5);
  }, [metrics]);

  const errorCategories = useMemo(() => {
    if (!metrics?.errors_by_category) return [];
    return Object.entries(metrics.errors_by_category)
      .sort(([, a], [, b]) => b - a);
  }, [metrics]);

  if (isLoading && !metrics) {
    return <div className="p-8 text-center text-slate-500 italic">Loading stability metrics...</div>;
  }

  if (error && !metrics) {
    return (
      <div className="p-4 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200">
        Error loading stability data: {error}
      </div>
    );
  }

  if (!metrics) {
    return <div className="p-8 text-center text-slate-500 italic">No stability data available.</div>;
  }

  const updatedAtMs = metrics.last_updated ? Date.now() - new Date(metrics.last_updated).getTime() : null;

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="text-emerald-400" size={24} />
            Integrity & Stability Dashboard
          </h2>
          <p className="text-sm text-slate-500">Cross-domain plugin reliability monitoring (Lane D)</p>
        </div>
        <button
          onClick={() => setShowOptHistory(!showOptHistory)}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20 border border-indigo-500/20 transition-all text-xs font-medium"
        >
          <History size={14} />
          {showOptHistory ? 'Show Metrics' : 'Optimization Log'}
        </button>
        <button
          onClick={handleReset}
          disabled={resetting || isLoading}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 border border-rose-500/20 transition-all text-xs font-medium disabled:opacity-50"
        >
          {resetting ? <RefreshCw className="animate-spin" size={14} /> : <Trash2 size={14} />}
          Reset Metrics
        </button>
      </div>

      {/* Alert Banner if poor stability */}
      {metrics.success_rate < 0.8 && (
        <div className="flex items-center gap-3 p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-200">
          <AlertTriangle className="text-amber-400 shrink-0" size={20} />
          <div>
            <p className="text-sm font-bold">Low Stability Detected</p>
            <p className="text-xs text-amber-200/70">Overall success rate is below 80%. Review top failing plugins below for potential infrastructure issues.</p>
          </div>
        </div>
      )}

      {showOptHistory ? (
        <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <h3 className="text-lg font-semibold text-white mb-6 flex items-center gap-2">
            <Cpu size={20} className="text-indigo-400" />
            Agentic Optimization History
          </h3>
          <div className="space-y-4">
            {!metrics.optimization_history || metrics.optimization_history.length === 0 ? (
              <p className="text-slate-500 italic text-center py-8">No optimization events recorded.</p>
            ) : (
              metrics.optimization_history.map((entry, i) => (
                <div key={i} className="p-4 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="flex justify-between items-start mb-2">
                    <span className="text-sm font-bold text-emerald-400">{entry.plugin}</span>
                    <span className="text-[10px] text-slate-600">{new Date(entry.timestamp).toLocaleString()}</span>
                  </div>
                  <p className="text-xs text-slate-300 mb-3">{entry.reason}</p>
                  <div className="flex gap-4 text-[10px] font-mono">
                    <div className="text-rose-400/70">OLD: {JSON.stringify(entry.old_config)}</div>
                    <div className="text-emerald-400">NEW: {JSON.stringify(entry.new_config)}</div>
                  </div>
                </div>
              ))
            ).reverse()}
          </div>
        </section>
      ) : (
        <>
          {/* Historical Trend Banner (Phase 4G) */}
          {metrics.history && metrics.history.length > 1 && (
        <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6 overflow-hidden">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold text-white flex items-center gap-2">
              <LineChart size={20} className="text-indigo-400" />
              Success Rate Over Time (Historical Trend)
            </h3>
            <span className="text-xs text-slate-500">{metrics.history.length} data points collected</span>
          </div>
          
          <div className="h-24 flex items-end gap-1 w-full border-b border-slate-800/50 pb-1">
            {metrics.history.map((point, i) => (
              <div 
                key={i}
                title={`Time: ${new Date(point.timestamp).toLocaleTimeString()} | Rate: ${(point.success_rate * 100).toFixed(1)}%`}
                className={`flex-1 rounded-t-sm transition-all hover:brightness-110 ${
                  point.success_rate > 0.9 ? 'bg-emerald-500/40' : 
                  point.success_rate > 0.7 ? 'bg-amber-500/40' : 'bg-rose-500/40'
                }`}
                style={{ 
                  height: `${Math.max(10, point.success_rate * 100)}%`,
                  minWidth: '4px'
                }}
              />
            ))}
          </div>
          <div className="flex justify-between text-[10px] text-slate-600 mt-2 px-1">
            <span>{new Date(metrics.history[0].timestamp).toLocaleTimeString()}</span>
            <span>Current</span>
          </div>
        </section>
      )}

      {/* Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Success Rate</p>
          <p className={`text-2xl font-bold mt-1 ${metrics.success_rate > 0.9 ? 'text-emerald-400' : metrics.success_rate > 0.7 ? 'text-amber-400' : 'text-rose-400'}`}>
            {(metrics.success_rate * 100).toFixed(1)}%
          </p>
        </div>
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Total Executions</p>
          <p className="text-2xl font-bold text-white mt-1">{metrics.total_executions}</p>
        </div>
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Fallbacks Used</p>
          <p className="text-2xl font-bold text-sky-400 mt-1">{metrics.fallback_activations}</p>
        </div>
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Failed (Critical)</p>
          <p className="text-2xl font-bold text-rose-500 mt-1">{metrics.failed_executions}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Error Categories */}
        <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <h3 className="text-lg font-semibold text-white mb-4">Error Distributions (Lane D)</h3>
          <div className="space-y-4">
            {errorCategories.length === 0 && <p className="text-slate-500 italic text-sm">No errors recorded.</p>}
            {errorCategories.map(([category, count]) => (
              <div key={category} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-slate-300 font-mono">{category}</span>
                  <span className="text-slate-500">{count} occurrences</span>
                </div>
                <div className="w-full bg-slate-950 rounded-full h-1.5 overflow-hidden">
                  <div 
                    className="bg-indigo-500 h-full rounded-full" 
                    style={{ width: `${Math.min(100, (count / metrics.total_executions) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Top Failing Plugins (with Phase 4F Retry Config) */}
        <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <h3 className="text-lg font-semibold text-white mb-4">Plugin Stability Overrides</h3>
          <div className="space-y-3">
            {topPlugins.length === 0 && <p className="text-slate-500 italic text-sm">No plugin errors recorded yet.</p>}
            {topPlugins.map(([plugin, count]) => {
              const config = metrics.plugin_configs?.[plugin] || { max_retries: 3, timeout_seconds: 30 };
              const isEditing = editingPlugin === plugin;
              
              return (
                <div key={plugin} className="p-3 rounded-lg bg-slate-950/50 border border-slate-800 transition-all">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex flex-col">
                      <span className="text-sm font-medium text-slate-200">{plugin}</span>
                      <span className="text-[10px] text-rose-400 font-bold uppercase">{count} errors</span>
                    </div>
                    <div className="flex gap-2">
                        <button 
                        onClick={() => handleStressTest(plugin)}
                        disabled={!!stressTesting || !!autoTuning}
                        title="Run stability stress test"
                        className={`p-1.5 rounded transition-colors ${
                          stressTesting === plugin ? 'bg-amber-500 text-white animate-pulse' : 'bg-slate-800 text-amber-400 hover:text-amber-200'
                        }`}
                      >
                        <Zap size={14} />
                      </button>
                      <button 
                        onClick={() => handleAutoTune(plugin)}
                        disabled={!!stressTesting || !!autoTuning}
                        title="Auto-tune stability config"
                        className={`p-1.5 rounded transition-colors ${
                          autoTuning === plugin ? 'bg-indigo-500 text-white animate-pulse' : 'bg-slate-800 text-indigo-400 hover:text-indigo-200'
                        }`}
                      >
                        <Cpu size={14} />
                      </button>
                      {!isEditing ? (
                      <button 
                        onClick={() => {
                          setEditingPlugin(plugin);
                          setConfigValue(config);
                        }}
                        className="p-1.5 rounded bg-slate-800 text-slate-400 hover:text-white transition-colors"
                      >
                        <Settings2 size={14} />
                      </button>
                    ) : (
                      <div className="flex gap-2">
                        <button 
                          onClick={handleUpdateConfig}
                          className="p-1.5 rounded bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30 transition-colors"
                        >
                          <Save size={14} />
                        </button>
                        <button 
                          onClick={() => setEditingPlugin(null)}
                          className="p-1.5 rounded bg-rose-500/20 text-rose-400 hover:bg-rose-500/30 transition-colors"
                        >
                          <X size={14} />
                        </button>
                      </div>
                    )}
                  </div>
                  
                  {isEditing ? (
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="text-[10px] text-slate-500 block mb-1">Max Retries</label>
                        <input 
                          type="number" 
                          min="0" max="10"
                          value={configValue.max_retries}
                          onChange={e => setConfigValue(prev => ({ ...prev, max_retries: parseInt(e.target.value) }))}
                          className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-xs text-white"
                        />
                      </div>
                      <div>
                        <label className="text-[10px] text-slate-500 block mb-1">Timeout (s)</label>
                        <input 
                          type="number" 
                          min="1" max="300"
                          value={configValue.timeout_seconds}
                          onChange={e => setConfigValue(prev => ({ ...prev, timeout_seconds: parseInt(e.target.value) }))}
                          className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-xs text-white"
                        />
                      </div>
                    </div>
                  ) : (
                    <div className="flex gap-3">
                      <div className="flex flex-col">
                        <span className="text-[9px] text-slate-600 uppercase">Retries</span>
                        <span className="text-xs text-slate-400 font-mono">{config.max_retries}</span>
                      </div>
                      <div className="flex flex-col">
                        <span className="text-[9px] text-slate-600 uppercase">Timeout</span>
                        <span className="text-xs text-slate-400 font-mono">{config.timeout_seconds}s</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </div>
            ))}
          </div>
        </section>
      )}
      </>
      )}
    </div>
  );
};

export default StabilityTab;
