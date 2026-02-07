import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, beforeEach, afterEach, expect, vi } from 'vitest';

import OptimizationPanel from '../src/components/OptimizationPanel';

const makeResponse = (data: unknown) => ({
  ok: true,
  json: async () => data
});

describe('OptimizationPanel', () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it('renders local agent and tool catalog sections', async () => {
    const fetchMock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
    fetchMock
      .mockResolvedValueOnce(makeResponse({
        success: true,
        metrics: {
          core: {
            timestamp: new Date().toISOString(),
            cpu_usage: 10,
            memory_usage: 20,
            network_latency: 5,
            throughput: 3,
            error_rate: 0,
            cache_hit_rate: 0.5,
            custom_metrics: {}
          }
        }
      }))
      .mockResolvedValueOnce(makeResponse({
        success: true,
        monitoring: {
          active: true,
          components: ['core'],
          collection_interval: 5
        },
        configuration: {
          loaded: true,
          communication_protocol: 'grpc',
          cache_enabled: true,
          batch_processing_enabled: true
        },
        recent_events: []
      }))
      .mockResolvedValueOnce(makeResponse({
        success: true,
        improvements: {}
      }))
      .mockResolvedValueOnce(makeResponse({
        generated_at: new Date().toISOString(),
        components: {}
      }))
      .mockResolvedValueOnce(makeResponse({
        status: 'ok'
      }))
      .mockResolvedValueOnce(makeResponse({
        host: '127.0.0.1',
        port: 8031,
        status: 'running',
        reachable: true,
        process_running: true,
        available: true,
        last_tunnel_status: {
          provider: 'ngrok',
          status: 'active',
          url: 'http://example'
        }
      }))
      .mockResolvedValueOnce(makeResponse({
        tools: [
          {
            tool_id: 'tool_1',
            name: 'Tool One',
            owner: 'ops',
            status: 'proposed',
            metadata: {}
          }
        ]
      }));

    render(<OptimizationPanel apiBase="http://localhost" />);

    await waitFor(() => {
      expect(screen.getByText('Local Agent')).toBeInTheDocument();
    });

    expect(screen.getByText('Tool Catalog')).toBeInTheDocument();
    expect(screen.getByText('Tool One')).toBeInTheDocument();
  });
});
