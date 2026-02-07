import { useMemo, useState } from 'react';
import type { AgentSort, AgentSummary } from '../types/missionControl';

const parseDateValue = (value?: string): number | null => {
  if (!value) return null;
  const parsed = Date.parse(value);
  if (Number.isNaN(parsed)) return null;
  return parsed;
};

const useHealth = <T extends AgentSummary>(agents: T[]) => {
  const [agentSearch, setAgentSearch] = useState('');
  const [agentSort, setAgentSort] = useState<AgentSort>('activity');
  const [agentShowIdle, setAgentShowIdle] = useState(true);

  const filteredAgents = useMemo(() => {
    const search = agentSearch.trim().toLowerCase();
    const base = agentShowIdle
      ? agents
      : agents.filter(agent => (agent.active_tasks || 0) > 0 || (agent.current_task && agent.current_task !== 'Idle'));
    const filtered = base.filter(agent => {
      if (!search) return true;
      return [
        agent.agent_name,
        agent.session_id,
        agent.current_task,
      ].some(value => (value || '').toLowerCase().includes(search));
    });
    const sorted = [...filtered];
    if (agentSort === 'name') {
      sorted.sort((a, b) => (a.agent_name || '').localeCompare(b.agent_name || ''));
    } else if (agentSort === 'tasks') {
      sorted.sort((a, b) => (b.active_tasks || 0) - (a.active_tasks || 0));
    } else {
      sorted.sort((a, b) => {
        const aTime = parseDateValue(a.last_activity) || 0;
        const bTime = parseDateValue(b.last_activity) || 0;
        return bTime - aTime;
      });
    }
    return sorted;
  }, [agents, agentSearch, agentShowIdle, agentSort]);

  return {
    agentSearch,
    setAgentSearch,
    agentSort,
    setAgentSort,
    agentShowIdle,
    setAgentShowIdle,
    filteredAgents,
  };
};

export default useHealth;
