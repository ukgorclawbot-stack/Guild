import React from 'react';
import {
  ListTodo,
  Activity,
  User,
  Clock,
  AlertCircle,
  Loader2,
  CheckCircle2,
} from 'lucide-react';
import type {
  AgentSummary,
  EventPreset,
  EventSummary,
  HealthSummary,
  StatCardProps,
  TaskSummary,
} from '../types/missionControl';

type OverviewTabProps = {
  focusMode: boolean;
  onboardingDismissed: boolean;
  onboardingSteps: Array<{ id: string; label: string; done: boolean }>;
  onboardingComplete: boolean;
  dismissOnboarding: () => void;
  isDesktop: boolean;
  runHubAction: (action: string, label: string) => void | Promise<void>;
  hubActionBusy: boolean;
  hubActionLabel: string | null;
  markRefreshToastPending: (value: boolean) => void;
  fetchData: () => void;
  isLoading: boolean;
  isRefreshing: boolean;
  copyAllCommands: () => void;
  setActiveTab: (tab: string) => void;
  statusBadge: (value: number | null) => { label: string; className: string };
  hubHealthStatus: number | null;
  hubConfigStatus: number | null;
  apiBase: string;
  apiBaseOverride: string | null;
  copyCommand: (label: string, command: string) => void;
  dataErrors: Record<string, string | undefined>;
  health: HealthSummary | null;
  healthTrend: string;
  agents: AgentSummary[];
  errorBudget: { total: number; failed: number };
  queuedSlaBreaches: TaskSummary[];
  taskSlaHours: number;
  allActiveTasks: TaskSummary[];
  viewedTasks: TaskSummary[];
  panelUpdatedAt: Partial<Record<'tasks' | 'agents' | 'batch' | 'github' | 'health', number | null>>;
  refreshTasksOnly: () => void;
  formatAgeFromMs: (value: number | null | undefined) => string;
  StatCard: React.ComponentType<StatCardProps>;
  StatusBadge: React.ComponentType<{ status: string }>;
  StaleBadge: React.ComponentType<{ minutes: number | null }>;
  minutesSince: (value?: string | null) => number | null;
  formatExecutionMode: (value?: string) => string;
  formatApprovalSummary: (value?: string) => string;
  eventPresets: EventPreset[];
  applyEventPreset: (preset: EventPreset) => void;
  saveEventPreset: () => void;
  eventFilter: Record<string, boolean>;
  setEventFilter: React.Dispatch<React.SetStateAction<Record<string, boolean>>>;
  filteredEvents: EventSummary[];
  sessionTimeline: Array<{ timestamp: string; message: string }>;
  whatsNewItems: Array<{ title: string; detail: string; date: string }>;
};

const OverviewTab: React.FC<OverviewTabProps> = ({
  focusMode,
  onboardingDismissed,
  onboardingSteps,
  onboardingComplete,
  dismissOnboarding,
  isDesktop,
  runHubAction,
  hubActionBusy,
  hubActionLabel,
  markRefreshToastPending,
  fetchData,
  isLoading,
  isRefreshing,
  copyAllCommands,
  setActiveTab,
  statusBadge,
  hubHealthStatus,
  hubConfigStatus,
  apiBase,
  apiBaseOverride,
  copyCommand,
  dataErrors,
  health,
  healthTrend,
  agents,
  errorBudget,
  queuedSlaBreaches,
  taskSlaHours,
  allActiveTasks,
  viewedTasks,
  panelUpdatedAt,
  refreshTasksOnly,
  formatAgeFromMs,
  StatCard,
  StatusBadge,
  StaleBadge,
  minutesSince,
  formatExecutionMode,
  formatApprovalSummary,
  eventPresets,
  applyEventPreset,
  saveEventPreset,
  eventFilter,
  setEventFilter,
  filteredEvents,
  sessionTimeline,
  whatsNewItems,
}) => {
  return (
    <>
      {!focusMode && !onboardingDismissed && (
        <section className="mb-8 bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h3 className="text-lg font-semibold text-white">Onboarding Checklist</h3>
              <p className="text-sm text-slate-400">Finish these steps once to unlock the full dashboard experience.</p>
            </div>
            <button
              onClick={dismissOnboarding}
              className="text-xs text-slate-300 hover:text-white"
            >
              Dismiss
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {onboardingSteps.map(step => (
              <div key={step.id} className="p-4 bg-slate-800/50 rounded-xl border border-slate-700 flex items-center gap-3">
                {step.done ? (
                  <CheckCircle2 className="text-emerald-400" size={18} />
                ) : (
                  <Clock className="text-amber-400" size={18} />
                )}
                <div>
                  <p className="text-sm font-semibold text-white">{step.label}</p>
                  <p className="text-xs text-slate-400">{step.done ? 'Completed' : 'Pending'}</p>
                </div>
              </div>
            ))}
          </div>
          {onboardingComplete && (
            <p className="text-xs text-emerald-300 mt-4">All steps complete. This checklist will hide automatically.</p>
          )}
        </section>
      )}
      {!focusMode && (
        <section className="mb-8 bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <h3 className="text-lg font-semibold text-white">Getting Started</h3>
              <p className="text-sm text-slate-400 mt-1">Quick setup + launch flow for first-time runs.</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {isDesktop && (
                <>
                  <button
                    onClick={() => runHubAction('hub_start', 'Hub start')}
                    disabled={hubActionBusy}
                    className="px-4 py-2 text-sm font-semibold text-white bg-emerald-600 border border-emerald-500 rounded-lg hover:bg-emerald-500 transition disabled:opacity-60"
                  >
                    {hubActionBusy && hubActionLabel === 'Hub start' ? 'Starting…' : 'Start Hub'}
                  </button>
                  <button
                    onClick={() => runHubAction('hub_stop', 'Hub stop')}
                    disabled={hubActionBusy}
                    className="px-4 py-2 text-sm font-semibold text-white bg-rose-600 border border-rose-500 rounded-lg hover:bg-rose-500 transition disabled:opacity-60"
                  >
                    {hubActionBusy && hubActionLabel === 'Hub stop' ? 'Stopping…' : 'Stop Hub'}
                  </button>
                  <button
                    onClick={() => runHubAction('hub_restart', 'Hub restart')}
                    disabled={hubActionBusy}
                    className="px-4 py-2 text-sm font-semibold text-white bg-amber-600 border border-amber-500 rounded-lg hover:bg-amber-500 transition disabled:opacity-60"
                  >
                    {hubActionBusy && hubActionLabel === 'Hub restart' ? 'Restarting…' : 'Restart Hub'}
                  </button>
                </>
              )}
              <button
                onClick={() => {
                  markRefreshToastPending(true);
                  fetchData();
                }}
                disabled={isLoading || isRefreshing}
                title="Refresh (R)"
                className="px-4 py-2 text-sm font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
              >
                <span className="inline-flex items-center gap-2">
                  {(isLoading || isRefreshing) && (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  )}
                  Refresh Now
                </span>
              </button>
              <button
                onClick={() => copyAllCommands()}
                className="px-4 py-2 text-sm font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
              >
                Copy All
              </button>
              <button
                onClick={() => setActiveTab('settings')}
                className="px-4 py-2 text-sm font-semibold text-slate-200 bg-slate-800 border border-slate-700 rounded-lg hover:bg-slate-700 transition"
              >
                Open Settings
              </button>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-slate-400">
            <div className="flex items-center gap-2">
              <span className="text-slate-500">Hub</span>
              {(() => {
                const badge = statusBadge(hubHealthStatus);
                return <span className={`px-2 py-1 rounded border ${badge.className}`}>{badge.label}</span>;
              })()}
              <span className="text-slate-500">/health</span>
            </div>
            <div className="flex items-center gap-2">
              {(() => {
                const badge = statusBadge(hubConfigStatus);
                return <span className={`px-2 py-1 rounded border ${badge.className}`}>{badge.label}</span>;
              })()}
              <span className="text-slate-500">/config/all</span>
            </div>
            <div className="text-slate-500">
              Base: <span className="text-slate-300">{apiBase}</span>
            </div>
            {apiBaseOverride && (
              <div className="text-amber-300 text-xs">
                Override: <span className="text-amber-200">{apiBaseOverride}</span>
              </div>
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
            <div className="bg-slate-950 border border-slate-800 rounded-xl p-4">
              <p className="text-xs uppercase tracking-wider text-slate-500">1. Configure</p>
              <p className="text-sm text-slate-300 mt-2">Create or update your `.env`.</p>
              <div className="mt-3 flex items-center justify-between gap-2 font-mono text-xs text-emerald-400 bg-slate-900/60 border border-slate-800 rounded px-3 py-2">
                <span>python scripts/aas_cli.py setup</span>
                <button
                  onClick={() => copyCommand('Setup command', 'python scripts/aas_cli.py setup')}
                  className="text-xs text-slate-300 hover:text-white"
                >
                  Copy
                </button>
              </div>
            </div>
            <div className="bg-slate-950 border border-slate-800 rounded-xl p-4">
              <p className="text-xs uppercase tracking-wider text-slate-500">2. Launch Hub</p>
              <p className="text-sm text-slate-300 mt-2">Start preflight + runtime registry.</p>
              <div className="mt-3 flex items-center justify-between gap-2 font-mono text-xs text-emerald-400 bg-slate-900/60 border border-slate-800 rounded px-3 py-2">
                <span>python scripts/aas_orchestrator.py launch</span>
                <button
                  onClick={() => copyCommand('Launch command', 'python scripts/aas_orchestrator.py launch')}
                  className="text-xs text-slate-300 hover:text-white"
                >
                  Copy
                </button>
              </div>
            </div>
            <div className="bg-slate-950 border border-slate-800 rounded-xl p-4">
              <p className="text-xs uppercase tracking-wider text-slate-500">3. Verify</p>
              <p className="text-sm text-slate-300 mt-2">Check health + task list.</p>
              <div className="mt-3 flex items-center justify-between gap-2 font-mono text-xs text-emerald-400 bg-slate-900/60 border border-slate-800 rounded px-3 py-2">
                <span>python scripts/aas_cli.py health</span>
                <button
                  onClick={() => copyCommand('Health command', 'python scripts/aas_cli.py health')}
                  className="text-xs text-slate-300 hover:text-white"
                >
                  Copy
                </button>
              </div>
            </div>
          </div>
          <p className="text-xs text-slate-500 mt-4">Guide: `docs/START_HERE.md`</p>
        </section>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6 mb-8">
        <StatCard
          label="Active Tasks"
          value={dataErrors.tasks ? '---' : allActiveTasks.length.toString()}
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
        <StatCard
          label="Error Budget (15m)"
          value={errorBudget.total === 0 ? '0' : `${errorBudget.failed}/${errorBudget.total}`}
          icon={<AlertCircle className="text-rose-400" />}
          trend={errorBudget.failed > 0 ? 'Warn' : 'OK'}
          loading={isLoading}
          error={errorBudget.failed > 0}
        />
      </div>
      {queuedSlaBreaches.length > 0 && (
        <div className="mb-8 p-3 rounded-lg border border-amber-500/30 bg-amber-500/10 text-amber-100 text-sm">
          {queuedSlaBreaches.length} queued task{queuedSlaBreaches.length === 1 ? '' : 's'} older than {taskSlaHours}h.
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <section className="lg:col-span-2 bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
          <div className="p-6 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-lg font-semibold text-white">Active Task Board</h3>
            <div className="flex items-center gap-3">
              <span className="text-xs text-slate-500">Updated {formatAgeFromMs(panelUpdatedAt.tasks)}</span>
              <button
                onClick={() => refreshTasksOnly()}
                className="text-xs text-slate-300 hover:text-white"
              >
                Retry
              </button>
              <button onClick={() => setActiveTab('tasks')} className="text-sm text-indigo-400 hover:text-indigo-300 font-medium">View All</button>
            </div>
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
                {isLoading && viewedTasks.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-6 py-6 text-sm text-slate-500 italic">
                      Loading tasks...
                    </td>
                  </tr>
                )}
                {!isLoading && dataErrors.tasks && viewedTasks.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-6 py-6 text-sm text-rose-400">
                      Unable to load tasks: {dataErrors.tasks}
                    </td>
                  </tr>
                )}
                {!isLoading && !dataErrors.tasks && viewedTasks.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-6 py-6 text-sm text-slate-500 italic">
                      No tasks available.
                    </td>
                  </tr>
                )}
                {viewedTasks.slice(0, 5).map(task => (
                  <tr key={task.id} className="hover:bg-slate-800/20 transition-colors">
                    <td className="px-6 py-4 text-sm font-mono text-slate-400">{task.id}</td>
                    <td className="px-6 py-4">
                      <p className="text-sm font-medium text-white">{task.title}</p>
                      <p className="text-xs text-slate-500">{task.priority} Priority</p>
                      <p className="text-[10px] text-slate-600">Mode: {formatExecutionMode(task.execution_mode)} | Approvals: {formatApprovalSummary(task.approvals)}</p>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex flex-col gap-1">
                        <StatusBadge status={task.status} />
                        <StaleBadge minutes={minutesSince(task.updated)} />
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-slate-400">{task.assignee}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="space-y-6">
          <section className="bg-slate-900 rounded-2xl border border-slate-800 flex flex-col">
            <div className="p-6 border-b border-slate-800">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-lg font-semibold text-white">Live Event Stream</h3>
                  <p className="text-xs text-slate-400 mt-1">Filter by category or apply a saved preset.</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {eventPresets.map((preset) => (
                    <button
                      key={preset.name}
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
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-2 text-[10px]">
                {Object.keys(eventFilter).map((key) => (
                  <button
                    key={key}
                    onClick={() => setEventFilter(prev => ({ ...prev, [key]: !prev[key] }))}
                    className={`px-2 py-1 rounded border uppercase tracking-wide ${eventFilter[key] ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-500 border-slate-700'}`}
                  >
                    {key}
                  </button>
                ))}
              </div>
            </div>
            <div className="flex-1 p-4 space-y-4 overflow-y-auto max-h-[420px] font-mono text-xs">
              {filteredEvents.length === 0 && (
                <div className="p-3 bg-slate-950 rounded border border-slate-800 text-slate-400 italic">
                  Waiting for live events...
                </div>
              )}
              {filteredEvents.map((event, i) => (
                <div key={i} className={`p-3 bg-slate-950 rounded border border-slate-800 ${event.color}`}>
                  <span className="text-slate-600">[{event.timestamp}]</span> {event.type}: {event.message}
                  {event.traceId && (
                    <span className="text-slate-500 text-xs ml-2">#{event.traceId.slice(0, 8)}</span>
                  )}
                </div>
              ))}
            </div>
          </section>
          <section className="bg-slate-900 rounded-2xl border border-slate-800 p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-white">Session Timeline</h3>
              <span className="text-xs text-slate-500">Last 50 events</span>
            </div>
            <div className="space-y-3 text-xs">
              {sessionTimeline.length === 0 && (
                <p className="text-slate-500 italic">No recent system events.</p>
              )}
              {sessionTimeline.map((event, idx) => (
                <div key={`${event.timestamp}-${idx}`} className="flex items-start gap-3">
                  <div className="text-slate-500 w-16">{event.timestamp}</div>
                  <div className="flex-1 text-slate-200">{event.message}</div>
                  {event.message.includes('Config updated') && (
                    <button
                      onClick={() => setActiveTab('settings')}
                      className="text-[10px] text-indigo-300 hover:text-indigo-200"
                    >
                      Settings
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
      {!focusMode && (
        <section className="mt-8 bg-slate-900 rounded-2xl border border-slate-800 p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">What’s New</h3>
            <span className="text-xs text-slate-500">Recent updates</span>
          </div>
          <div className="space-y-3 text-sm">
            {whatsNewItems.map((item) => (
              <div key={item.title} className="p-3 bg-slate-800/50 rounded-lg border border-slate-700">
                <div className="flex items-center justify-between">
                  <span className="text-white font-semibold">{item.title}</span>
                  <span className="text-xs text-slate-500">{item.date}</span>
                </div>
                <p className="text-xs text-slate-400 mt-1">{item.detail}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
};

export default OverviewTab;
