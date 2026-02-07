import React from 'react';
import { ChevronDown, ChevronRight, CheckCircle2 } from 'lucide-react';
import type { GuildStatusResponse, TaskSummary } from '../types/missionControl';

type TasksTabProps = {
  isDesktop: boolean;
  dataErrors: Record<string, string | undefined>;
  guildStatus: GuildStatusResponse | null;
  queuedSlaBreaches: TaskSummary[];
  taskSlaHours: number;
  taskView: string;
  setTaskView: (value: string) => void;
  taskSearch: string;
  setTaskSearch: (value: string) => void;
  taskSort: string;
  setTaskSort: (value: string) => void;
  taskDensity: 'comfortable' | 'compact';
  setTaskDensity: React.Dispatch<React.SetStateAction<'comfortable' | 'compact'>>;
  taskStatusFilter: Record<string, boolean>;
  setTaskStatusFilter: React.Dispatch<React.SetStateAction<Record<string, boolean>>>;
  taskStatusOptions: readonly string[];
  defaultTaskStatusFilter: Record<string, boolean>;
  activeTasks: TaskSummary[];
  completedTasks: TaskSummary[];
  filteredTasks: TaskSummary[];
  pinnedTasks: TaskSummary[];
  pinnedTaskIds: string[];
  setPinnedTaskIds: React.Dispatch<React.SetStateAction<string[]>>;
  selectedTaskIds: Record<string, boolean>;
  selectedTaskList: TaskSummary[];
  allActiveSelected: boolean;
  toggleSelectAllActive: () => void;
  toggleTaskSelection: (id: string) => void;
  toggleTaskPin: (id: string) => void;
  setSelectedTaskId: (id: string) => void;
  copyCommand: (label: string, command: string) => void;
  pinSelectedTasks: () => void;
  copySelectedTasks: () => void;
  clearTaskSelection: () => void;
  showCompletedTasks: boolean;
  setShowCompletedTasks: (value: boolean) => void;
  taskHeaderPadding: string;
  taskRowPadding: string;
  taskRowText: string;
  taskSubText: string;
  taskStatusCounts: Record<string, number>;
  formatExecutionMode: (value?: string) => string;
  formatApprovalSummary: (value?: string) => string;
  minutesSince: (value?: string | null) => number | null;
  formatAgeFromMs: (value: number | null | undefined) => string;
  panelUpdatedAt: { tasks: number | null };
  refreshTasksOnly: () => void;
  exportTasksView: () => void;
  StatusBadge: React.ComponentType<{ status: string }>;
  StaleBadge: React.ComponentType<{ minutes: number | null }>;
  onOpenGuildBoard: () => void;
  onStartTask: (taskId: string) => void;
  onCompleteTask: (taskId: string) => void;
  taskActionBusyId: string | null;
  isLoading: boolean;
};

const TasksTab: React.FC<TasksTabProps> = ({
  isDesktop,
  dataErrors,
  guildStatus,
  queuedSlaBreaches,
  taskSlaHours,
  taskView,
  setTaskView,
  taskSearch,
  setTaskSearch,
  taskSort,
  setTaskSort,
  taskDensity,
  setTaskDensity,
  taskStatusFilter,
  setTaskStatusFilter,
  taskStatusOptions,
  defaultTaskStatusFilter,
  activeTasks,
  completedTasks,
  filteredTasks,
  pinnedTasks,
  pinnedTaskIds,
  setPinnedTaskIds,
  selectedTaskIds,
  selectedTaskList,
  allActiveSelected,
  toggleSelectAllActive,
  toggleTaskSelection,
  toggleTaskPin,
  setSelectedTaskId,
  copyCommand,
  pinSelectedTasks,
  copySelectedTasks,
  clearTaskSelection,
  showCompletedTasks,
  setShowCompletedTasks,
  taskHeaderPadding,
  taskRowPadding,
  taskRowText,
  taskSubText,
  taskStatusCounts,
  formatExecutionMode,
  formatApprovalSummary,
  minutesSince,
  formatAgeFromMs,
  panelUpdatedAt,
  refreshTasksOnly,
  exportTasksView,
  StatusBadge,
  StaleBadge,
  onOpenGuildBoard,
  onStartTask,
  onCompleteTask,
  taskActionBusyId,
  isLoading,
}) => {
  const guildAdapter = guildStatus?.adapter;
  const linearAdapter = guildStatus?.adapters?.find((item) => item.adapter_id === 'linear');
  const guildBoardState = guildAdapter?.board_exists === true
    ? 'Board OK'
    : guildAdapter?.board_exists === false
      ? 'Board missing'
      : 'Board status unknown';

  return (
    <div className="space-y-6">
      {dataErrors.tasks && (
        <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
          Task feed unavailable: {dataErrors.tasks}
        </div>
      )}
      {queuedSlaBreaches.length > 0 && (
        <div className="p-3 rounded-lg border border-amber-500/30 bg-amber-500/10 text-amber-100 text-sm">
          {queuedSlaBreaches.length} queued task{queuedSlaBreaches.length === 1 ? '' : 's'} older than {taskSlaHours}h.
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg border border-slate-800 bg-slate-900/60">
        <div>
          <p className="text-xs uppercase tracking-wide text-slate-500">Guild Source</p>
          <p className="text-sm text-slate-200">ACTIVE_TASKS.md</p>
          <p className="text-[11px] text-slate-500">{guildBoardState} · Task actions sync directly to the guild board.</p>
          {guildAdapter?.board_path && (
            <p className="text-[11px] text-slate-600 break-all">{guildAdapter.board_path}</p>
          )}
          {linearAdapter && (
            <p className="text-[11px] text-slate-500">
              Linear adapter: {linearAdapter.configured ? 'Configured' : 'Not configured'}
            </p>
          )}
          {dataErrors.guild && (
            <p className="text-[11px] text-rose-400">Guild status unavailable: {dataErrors.guild}</p>
          )}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <button
            onClick={onOpenGuildBoard}
            disabled={!isDesktop}
            className="px-3 py-1 rounded border border-slate-700 text-slate-300 hover:text-white disabled:opacity-60"
          >
            Open Guild Board
          </button>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="uppercase tracking-wide text-slate-500">Saved Views</span>
        {[
          { id: 'all', label: 'All' },
          { id: 'mine', label: 'My Tasks' },
          { id: 'critical', label: 'Critical' },
          { id: 'blocked', label: 'Blocked' },
        ].map(view => (
          <button
            key={view.id}
            onClick={() => setTaskView(view.id)}
            className={`px-3 py-1 rounded border ${taskView === view.id ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'}`}
          >
            {view.label}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1 min-w-[220px]">
          <input
            type="text"
            value={taskSearch}
            onChange={(e) => setTaskSearch(e.target.value)}
            placeholder="Search tasks by id, title, assignee, status..."
            className="w-full bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200 placeholder:text-slate-600"
          />
        </div>
        <select
          value={taskSort}
          onChange={(e) => setTaskSort(e.target.value)}
          className="bg-slate-950 border border-slate-800 rounded px-3 py-2 text-sm text-slate-200"
        >
          <option value="updated_desc">Updated (newest)</option>
          <option value="updated_asc">Updated (oldest)</option>
          <option value="priority_desc">Priority (high → low)</option>
          <option value="priority_asc">Priority (low → high)</option>
          <option value="status">Status</option>
          <option value="assignee">Assignee</option>
          <option value="id">ID</option>
        </select>
        <div className="flex items-center gap-2 text-xs">
          <button
            onClick={() => setTaskDensity('comfortable')}
            className={`px-2.5 py-1 rounded border ${taskDensity === 'comfortable' ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'}`}
          >
            Comfortable
          </button>
          <button
            onClick={() => setTaskDensity('compact')}
            className={`px-2.5 py-1 rounded border ${taskDensity === 'compact' ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30' : 'bg-slate-800 text-slate-400 border-slate-700'}`}
          >
            Compact
          </button>
        </div>
        {taskSearch && (
          <button
            onClick={() => setTaskSearch('')}
            className="text-xs text-slate-400 hover:text-white"
          >
            Clear
          </button>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="uppercase tracking-wide text-slate-500">Status Filters</span>
        {taskStatusOptions.map((status) => (
          <button
            key={status}
            onClick={() => setTaskStatusFilter(prev => ({ ...prev, [status]: !prev[status] }))}
            className={`px-2 py-1 rounded border ${
              taskStatusFilter[status]
                ? 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30'
                : 'bg-slate-800 text-slate-500 border-slate-700'
            }`}
          >
            {status}
          </button>
        ))}
        <button
          onClick={() => setTaskStatusFilter({ ...defaultTaskStatusFilter })}
          className="px-2 py-1 rounded border bg-slate-800 text-slate-400 border-slate-700 hover:text-white"
        >
          Reset
        </button>
        <span className="ml-auto text-[11px] text-slate-500">
          Showing {activeTasks.length} active / {completedTasks.length} done
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="uppercase tracking-wide text-slate-500">Summary</span>
        {Object.keys(taskStatusCounts).map((status) => (
          <div key={`summary-${status}`} className="flex items-center gap-2">
            <StatusBadge status={status} />
            <span className="text-slate-300">{taskStatusCounts[status] ?? 0}</span>
          </div>
        ))}
      </div>
      {selectedTaskList.length > 0 && (
        <div className="p-3 rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-indigo-200 flex flex-wrap items-center gap-3 text-xs">
          <span className="font-semibold">{selectedTaskList.length} selected</span>
          <button
            onClick={pinSelectedTasks}
            className="px-2 py-1 rounded border border-indigo-400/40 bg-indigo-500/20 text-indigo-100 hover:bg-indigo-500/30"
          >
            Pin selected
          </button>
          <button
            onClick={copySelectedTasks}
            className="px-2 py-1 rounded border border-slate-600 bg-slate-800 text-slate-200 hover:bg-slate-700"
          >
            Copy IDs
          </button>
          <button
            onClick={clearTaskSelection}
            className="px-2 py-1 rounded border border-slate-700 text-slate-400 hover:text-white"
          >
            Clear
          </button>
        </div>
      )}
      {pinnedTasks.length > 0 && (
        <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
          <div className="p-6 border-b border-slate-800 flex items-center justify-between">
            <div>
              <h3 className="text-lg font-semibold text-white">Watchlist ({pinnedTasks.length})</h3>
              <p className="text-xs text-slate-500">Pinned tasks across all views</p>
            </div>
            <button
              onClick={() => setPinnedTaskIds([])}
              className="text-xs text-slate-400 hover:text-white"
            >
              Clear All
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-800/30">
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>ID</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Task</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Status</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Assignee</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Updated</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {pinnedTasks.map(task => (
                  <tr key={`pinned-${task.id}`} className="hover:bg-slate-800/20 transition-colors">
                    <td className={`${taskRowPadding} ${taskRowText} font-mono text-slate-400`}>{task.id}</td>
                    <td className={`${taskRowPadding}`}>
                      <p className={`${taskRowText} font-medium text-white`}>{task.title}</p>
                      <p className={`${taskSubText} text-slate-500`}>{task.priority} Priority</p>
                      <p className={`${taskSubText} text-slate-600`}>
                        Mode: {formatExecutionMode(task.execution_mode)} | Approvals: {formatApprovalSummary(task.approvals)}
                      </p>
                      <p className={`${taskSubText} text-slate-600`}>
                        Role: {task.preferred_role || '-'} | Domain: {task.domain || '-'}
                      </p>
                    </td>
                    <td className={`${taskRowPadding}`}>
                      <StatusBadge status={task.status} />
                    </td>
                    <td className={`${taskRowPadding} ${taskRowText} text-slate-400`}>{task.assignee}</td>
                    <td className={`${taskRowPadding} ${taskRowText} text-slate-500`}>
                      <div className="flex items-center gap-2">
                        <span>{task.updated}</span>
                        <StaleBadge minutes={minutesSince(task.updated)} />
                      </div>
                    </td>
                    <td className={`${taskRowPadding} ${taskRowText}`}>
                      <div className="flex items-center gap-2">
                        {task.status === 'Queued' && (
                          <button
                            onClick={() => onStartTask(task.id)}
                            disabled={taskActionBusyId === task.id}
                            className="text-xs text-emerald-300 hover:text-emerald-200 disabled:opacity-60"
                          >
                            {taskActionBusyId === task.id ? 'Starting…' : 'Start'}
                          </button>
                        )}
                        {task.status === 'In Progress' && (
                          <button
                            onClick={() => onCompleteTask(task.id)}
                            disabled={taskActionBusyId === task.id}
                            className="text-xs text-emerald-300 hover:text-emerald-200 disabled:opacity-60"
                          >
                            {taskActionBusyId === task.id ? 'Completing…' : 'Complete'}
                          </button>
                        )}
                        <button
                          onClick={onOpenGuildBoard}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          Guild
                        </button>
                        <button
                          onClick={() => setSelectedTaskId(task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          View
                        </button>
                        <button
                          onClick={() => copyCommand('Task ID', task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          Copy
                        </button>
                        <button
                          onClick={() => toggleTaskPin(task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          Unpin
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      <section className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
        <div className="p-6 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-white">Active Tasks ({activeTasks.length})</h3>
            <p className="text-xs text-slate-500 mt-1">{filteredTasks.length} tasks match current filters</p>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="text-slate-500">Updated {formatAgeFromMs(panelUpdatedAt.tasks)}</span>
            <button
              onClick={exportTasksView}
              className="text-xs text-slate-300 hover:text-white"
            >
              Export
            </button>
            <button
              onClick={() => refreshTasksOnly()}
              className="text-xs text-slate-300 hover:text-white"
            >
              Retry
            </button>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-800/30">
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>
                  <input
                    type="checkbox"
                    checked={allActiveSelected}
                    onChange={toggleSelectAllActive}
                    className="accent-indigo-500"
                    aria-label="Select all tasks"
                  />
                </th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>ID</th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Task</th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Status</th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Assignee</th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Updated</th>
                <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {isLoading && activeTasks.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-6 py-6 text-sm text-slate-500 italic">
                    Loading tasks...
                  </td>
                </tr>
              )}
              {!isLoading && dataErrors.tasks && activeTasks.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-6 py-6 text-sm text-rose-400">
                    Unable to load tasks: {dataErrors.tasks}
                  </td>
                </tr>
              )}
              {!isLoading && !dataErrors.tasks && activeTasks.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-6 py-6 text-sm text-slate-500 italic">
                    No active tasks.
                  </td>
                </tr>
              )}
              {activeTasks.map(task => (
                <tr key={task.id} className="hover:bg-slate-800/20 transition-colors">
                  <td className={`${taskRowPadding} ${taskRowText}`}>
                    <input
                      type="checkbox"
                      checked={Boolean(selectedTaskIds[task.id])}
                      onChange={() => toggleTaskSelection(task.id)}
                      className="accent-indigo-500"
                      aria-label={`Select task ${task.id}`}
                    />
                  </td>
                  <td className={`${taskRowPadding} ${taskRowText} font-mono text-slate-400`}>{task.id}</td>
                  <td className={`${taskRowPadding}`}>
                    <p className={`${taskRowText} font-medium text-white`}>{task.title}</p>
                    <p className={`${taskSubText} text-slate-500`}>{task.priority} Priority</p>
                    <p className={`${taskSubText} text-slate-600`}>
                      Mode: {formatExecutionMode(task.execution_mode)} | Approvals: {formatApprovalSummary(task.approvals)}
                    </p>
                    <p className={`${taskSubText} text-slate-600`}>
                      Role: {task.preferred_role || '-'} | Domain: {task.domain || '-'}
                    </p>
                  </td>
                  <td className={`${taskRowPadding}`}>
                    <StatusBadge status={task.status} />
                  </td>
                  <td className={`${taskRowPadding} ${taskRowText} text-slate-400`}>{task.assignee}</td>
                  <td className={`${taskRowPadding} ${taskRowText} text-slate-500`}>
                    <div className="flex items-center gap-2">
                      <span>{task.updated}</span>
                      <StaleBadge minutes={minutesSince(task.updated)} />
                    </div>
                  </td>
                  <td className={`${taskRowPadding} ${taskRowText}`}>
                    <div className="flex items-center gap-2">
                      {task.status === 'Queued' && (
                        <button
                          onClick={() => onStartTask(task.id)}
                          disabled={taskActionBusyId === task.id}
                          className="text-xs text-emerald-300 hover:text-emerald-200 disabled:opacity-60"
                        >
                          {taskActionBusyId === task.id ? 'Starting…' : 'Start'}
                        </button>
                      )}
                      {task.status === 'In Progress' && (
                        <button
                          onClick={() => onCompleteTask(task.id)}
                          disabled={taskActionBusyId === task.id}
                          className="text-xs text-emerald-300 hover:text-emerald-200 disabled:opacity-60"
                        >
                          {taskActionBusyId === task.id ? 'Completing…' : 'Complete'}
                        </button>
                      )}
                      <button
                        onClick={onOpenGuildBoard}
                        className="text-xs text-slate-300 hover:text-white"
                      >
                        Guild
                      </button>
                      <button
                        onClick={() => setSelectedTaskId(task.id)}
                        className="text-xs text-slate-300 hover:text-white"
                      >
                        View
                      </button>
                      <button
                        onClick={() => copyCommand('Task ID', task.id)}
                        className="text-xs text-slate-300 hover:text-white"
                      >
                        Copy
                      </button>
                      <button
                        onClick={() => toggleTaskPin(task.id)}
                        className="text-xs text-slate-300 hover:text-white"
                      >
                        {pinnedTaskIds.includes(task.id) ? 'Unpin' : 'Pin'}
                      </button>
                    </div>
                  </td>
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
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>ID</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Task</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Status</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Assignee</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Updated</th>
                  <th className={`${taskHeaderPadding} text-xs font-bold uppercase tracking-wider text-slate-500`}>Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {isLoading && completedTasks.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-6 py-6 text-sm text-slate-500 italic">
                      Loading completed tasks...
                    </td>
                  </tr>
                )}
                {!isLoading && dataErrors.tasks && completedTasks.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-6 py-6 text-sm text-rose-400">
                      Unable to load completed tasks: {dataErrors.tasks}
                    </td>
                  </tr>
                )}
                {!isLoading && !dataErrors.tasks && completedTasks.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-6 py-6 text-sm text-slate-500 italic">
                      No completed tasks yet.
                    </td>
                  </tr>
                )}
                {completedTasks.map(task => (
                  <tr key={task.id} className="hover:bg-slate-800/20 transition-colors opacity-60">
                    <td className={`${taskRowPadding} ${taskRowText} font-mono text-slate-400`}>{task.id}</td>
                    <td className={`${taskRowPadding}`}>
                      <p className={`${taskRowText} font-medium text-white`}>{task.title}</p>
                      <p className={`${taskSubText} text-slate-500`}>{task.priority} Priority</p>
                      <p className={`${taskSubText} text-slate-600`}>
                        Mode: {formatExecutionMode(task.execution_mode)} | Approvals: {formatApprovalSummary(task.approvals)}
                      </p>
                      <p className={`${taskSubText} text-slate-600`}>
                        Role: {task.preferred_role || '-'} | Domain: {task.domain || '-'}
                      </p>
                    </td>
                    <td className={`${taskRowPadding}`}>
                      <StatusBadge status={task.status} />
                    </td>
                    <td className={`${taskRowPadding} ${taskRowText} text-slate-400`}>{task.assignee}</td>
                    <td className={`${taskRowPadding} ${taskRowText} text-slate-500`}>
                      <div className="flex items-center gap-2">
                        <span>{task.updated}</span>
                        <StaleBadge minutes={minutesSince(task.updated)} />
                      </div>
                    </td>
                    <td className={`${taskRowPadding} ${taskRowText}`}>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={onOpenGuildBoard}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          Guild
                        </button>
                        <button
                          onClick={() => setSelectedTaskId(task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          View
                        </button>
                        <button
                          onClick={() => copyCommand('Task ID', task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          Copy
                        </button>
                        <button
                          onClick={() => toggleTaskPin(task.id)}
                          className="text-xs text-slate-300 hover:text-white"
                        >
                          {pinnedTaskIds.includes(task.id) ? 'Unpin' : 'Pin'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};

export default TasksTab;
