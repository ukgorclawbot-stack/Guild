# Parallel Agents Runner

Runs multiple agent tasks in parallel against one or more Local Agent Hosts.

## Modes

### Single host (multiple agents on one host)

Use one local agent host and run multiple logical agents concurrently.

```json
{
  "host": {
    "base_url": "http://127.0.0.1:8031",
    "token": "your-strong-token",
    "max_concurrency": 4
  },
  "agents": [
    { "id": "lmstudio", "kind": "chat", "model": "liquid/lfm2.5-1.2b" },
    { "id": "shell", "kind": "tool" }
  ],
  "tasks": [
    { "id": "t1", "type": "chat", "agent": "lmstudio", "message": "Hello from agent 1" },
    { "id": "t2", "type": "tool", "agent": "shell", "command": "git status -sb" }
  ]
}
```

Run:

```bash
python tools/parallel_agents/parallel_runner.py --config tools/parallel_agents/sample_single.json
```

### Multi-host (agents pinned to different hosts)

```json
{
  "hosts": [
    { "id": "host_a", "base_url": "http://127.0.0.1:8031", "token": "token-a", "max_concurrency": 4 },
    { "id": "host_b", "base_url": "http://127.0.0.1:8032", "token": "token-b", "max_concurrency": 4 }
  ],
  "agents": [
    { "id": "lm_a", "kind": "chat", "host": "host_a", "model": "liquid/lfm2.5-1.2b" },
    { "id": "lm_b", "kind": "chat", "host": "host_b", "model": "zai-org/glm-4.7-flash" }
  ],
  "tasks": [
    { "id": "a1", "type": "chat", "agent": "lm_a", "message": "Host A task" },
    { "id": "b1", "type": "chat", "agent": "lm_b", "message": "Host B task" }
  ]
}
```

Run:

```bash
python tools/parallel_agents/parallel_runner.py --config tools/parallel_agents/sample_multi.json
```

## Supported task types

- `tool`: Shell command via `/tool`
- `chat`: LM Studio via `/chat`
- `openai_responses`: `/lmstudio/openai/responses`
- `openai_chat`: `/lmstudio/openai/chat-completions`
- `anthropic_messages`: `/lmstudio/anthropic/messages`
- `proxy`: `/lmstudio/proxy`
- `opencode`: Runs `tools/opencode_adapter/opencode_adapter.py` via `/tool`
- `fs_read`, `fs_write`, `fs_list`, `fs_stat`, `fs_delete`, `fs_mkdir`
- `plugin`: Shell command wrapper for plugin CLI

Notes:
- `chat` auto-injects the agent model when present.
- `opencode` accepts `contract_path` or an explicit `command`.

