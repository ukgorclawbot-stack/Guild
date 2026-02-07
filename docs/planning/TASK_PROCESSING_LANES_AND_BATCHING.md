# Task Processing: Lanes and Batching (Draft)

This doc captures a scheduling model for AI inference workloads that need:
- low latency (interactive)
- high throughput (batch)
- predictable tail latency (p95)

The model is:
- sequential batching *within* lanes
- parallel lanes *across* lanes

This is written to be compatible with both:
- self-hosted GPU runtimes (vLLM, SGLang)
- local servers (LM Studio, Ollama)

## Definitions

Lane:
- an independent request stream with its own queue and latency budget

Micro-batch:
- a small batch (often 1-10 requests) formed dynamically

Continuous batching:
- new requests can be inserted as soon as capacity frees up, rather than waiting
  for a full static batch to finish

Prefill vs decode:
- prefill: initial prompt processing
- decode: token generation step-by-step

## Goals

- Keep interactive latency low while maintaining GPU saturation.
- Prevent one workload from monopolizing shared compute.
- Preserve streaming output for UX and early cancellation.

## Key strategies (provider-agnostic)

### 1) Continuous batching and iteration-level scheduling

If the runtime supports it (vLLM/SGLang):
- allow requests to enter the batch as soon as slots free
- avoids GPU bubbles

If not supported:
- approximate with micro-batches + short max-wait timers

### 2) Parallel lanes (independent streams)

Maintain multiple lanes for different classes of work:
- `interactive`: chat/tool-calls, strict latency budget
- `background`: summarization/consolidation, relaxed latency
- `batch`: evaluation runs, large throughput

Each lane has:
- its own queue
- max wait time to form a micro-batch
- token budget

### 3) Chunked prefill (latency smoothing)

If runtime supports chunked prefill:
- split large prompts into chunks
- interleave with decoding to reduce latency spikes

If not supported:
- enforce prompt size budgets per lane
- spill large prefill to background lane

### 4) Async/non-blocking execution

Rule:
- CPU orchestration should not block on GPU work.

Practices:
- async request submission
- streaming token callbacks
- cancellation propagation

## Scheduling knobs

### Token budget

Use fixed token budgets per lane to bound tail latency:
- max input tokens
- max output tokens
- max concurrent decode steps

### Wait-time constraint

To prevent queueing delay:
- execute micro-batch when:
  - batch size reaches `N`, or
  - oldest request waited `max_wait_ms`

### Reordering

Streaming responses can arrive out-of-order.

Downstream options:
- allow out-of-order completion (preferred)
- if FIFO required, reorder by `sequence` before emitting final results

## Isolation (multi-tenant)

If supported:
- GPU partitioning (MIG) for strong isolation

If not:
- enforce lane quotas
- enforce per-tenant concurrency limits

## Where this fits in AAS

Candidate component:
- an inference gateway/scheduler inside the hive control plane

Interfaces:
- callers submit inference requests with:
  - `lane`
  - `priority`
  - `token budgets`
  - `streaming=true/false`
- provider emits:
  - streaming chunks
  - final result
  - telemetry (latency, tokens, queue wait)

This scheduling concept also applies to memory semantic search (Phase 3.6):
- semantic embedding jobs belong to `background` lane

## Monitoring (minimum)

Per lane:
- queue length
- oldest wait time
- batch sizes
- p50/p95 latency
- tokens/sec
- cancellation rate

Global:
- GPU utilization (if available)
- OOM/eviction events

## Acceptance (Planning)

- Interactive lane p95 latency stays under target during background load.
- Background tasks make progress without starving.
- System degrades by reducing batch sizes rather than timing out.
