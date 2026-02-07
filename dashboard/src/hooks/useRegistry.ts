import { useCallback, useState } from 'react';
import { fetchWithTimeout } from '../data/api';

export type RegistryNode = {
  id: string;
  name?: string;
  type?: string;
  version?: string;
  source?: string;
  installed?: boolean;
  running?: boolean;
  mesh_registered?: boolean;
  health?: string;
  last_seen?: string | null;
  capabilities?: string[];
  interfaces?: Array<{ endpoint?: string | null }>;
};

export type RegistryStatus = {
  total?: number;
  installed?: number;
  running?: number;
  mesh_registered?: number;
  services?: number;
};

export type RegistryCapabilities = Record<string, Array<{ plugin?: string; version?: string }>>;
export type CapabilityProviderEntry = {
  id?: string;
  type?: string;
  source?: string;
  display_name?: string;
  module_id?: string;
  hive?: string;
};
export type CapabilityProviderMap = Record<string, CapabilityProviderEntry[]>;
export type CapabilityProviderSummary = {
  modules?: number;
  plugin_local?: number;
  plugin_runtime?: number;
  capabilities?: number;
};

const getErrorMessage = (err: unknown): string => {
  if (err instanceof Error) return err.message;
  if (typeof err === 'string') return err;
  return 'Unexpected error';
};

export const useRegistry = (apiBase: string) => {
  const [nodes, setNodes] = useState<RegistryNode[]>([]);
  const [status, setStatus] = useState<RegistryStatus | null>(null);
  const [capabilities, setCapabilities] = useState<RegistryCapabilities>({});
  const [providerMap, setProviderMap] = useState<CapabilityProviderMap>({});
  const [providerSummary, setProviderSummary] = useState<CapabilityProviderSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setError(null);

    try {
      const registryRes = await fetchWithTimeout(`${apiBase}/plugins/inventory`);
      if (!registryRes.ok) {
        throw new Error(`Plugin inventory ${registryRes.status}`);
      }
      const registryData = await registryRes.json();
      const list = registryData.nodes || registryData.plugins || [];
      setNodes(Array.isArray(list) ? list : []);
    } catch (err) {
      setNodes([]);
      setError(getErrorMessage(err));
    }

    try {
      let statusRes = await fetchWithTimeout(`${apiBase}/plugins/status`);
      if (!statusRes.ok) {
        statusRes = await fetchWithTimeout(`${apiBase}/registry/status`);
      }
      if (!statusRes.ok) {
        throw new Error(`Registry status ${statusRes.status}`);
      }
      const statusData = await statusRes.json();
      setStatus(statusData.status || null);
    } catch (err) {
      setStatus(null);
      setError(prev => prev || getErrorMessage(err));
    }

    try {
      let capsRes = await fetchWithTimeout(`${apiBase}/capabilities`);
      if (!capsRes.ok) {
        capsRes = await fetchWithTimeout(`${apiBase}/registry/capabilities`);
      }
      if (!capsRes.ok) {
        throw new Error(`Capabilities ${capsRes.status}`);
      }
      const capsData = await capsRes.json();
      setCapabilities(capsData.capabilities || {});
    } catch (err) {
      setCapabilities({});
      setError(prev => prev || getErrorMessage(err));
    }

    try {
      const providersRes = await fetchWithTimeout(`${apiBase}/capabilities/providers`);
      if (!providersRes.ok) {
        throw new Error(`Capability providers ${providersRes.status}`);
      }
      const providersData = await providersRes.json();
      setProviderMap(providersData.providers || {});
      setProviderSummary(providersData.summary || null);
    } catch (err) {
      setProviderMap({});
      setProviderSummary(null);
      setError(prev => prev || getErrorMessage(err));
    }
  }, [apiBase]);

  return {
    nodes,
    status,
    capabilities,
    providerMap,
    providerSummary,
    error,
    refresh,
  };
};
