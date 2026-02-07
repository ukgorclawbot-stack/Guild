import React from 'react';
import { User } from 'lucide-react';
import type { AgentSummary } from '../types/missionControl';

type AgentCardProps = {
  agent: AgentSummary;
  onSelect: (agent: AgentSummary) => void;
};

const AgentCard: React.FC<AgentCardProps> = ({ agent, onSelect }) => {
  return (
    <button
      onClick={() => onSelect(agent)}
      className="w-full text-left p-4 bg-slate-800/50 rounded-xl border border-slate-700 hover:border-indigo-500/40 transition"
    >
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
        <span className={`px-2 py-1 text-[10px] font-bold rounded uppercase tracking-wider border ${
          agent.active_tasks > 0 || (agent.current_task && agent.current_task !== 'Idle')
            ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
            : 'bg-slate-500/10 text-slate-400 border-slate-600/40'
        }`}>
          {agent.active_tasks > 0 || (agent.current_task && agent.current_task !== 'Idle') ? 'Busy' : 'Idle'}
        </span>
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
        <div className="col-span-2">
          <p className="text-slate-500 text-xs mb-1">Last Activity</p>
          <p className="text-slate-300 text-xs">{agent.last_activity || '—'}</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 text-xs">
        {agent.capabilities?.strengths?.slice(0, 4).map(strength => (
          <span key={`${agent.session_id}-${strength}`} className="px-2 py-1 rounded-full bg-slate-700 text-slate-300">
            {strength}
          </span>
        ))}
      </div>
    </button>
  );
};

export default AgentCard;
