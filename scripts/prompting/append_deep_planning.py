import json
from pathlib import Path
from datetime import datetime, timezone

REPO_ROOT = Path(__file__).parent.parent.parent
BACKLOG_PATH = REPO_ROOT / "docs/planning/prompting/queue/BACKLOG_POOL_V1.json"

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None

def save_json(path: Path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def append_deep_planning():
    backlog = load_json(BACKLOG_PATH)
    if not backlog:
        print("Backlog pool not found. Cannot append.")
        return

    deep_tasks = [
        # Phase Block 1: Context & API Preservation (MCP & Summarization)
        {
            "template_id": "tpl-phasex-025",
            "state": "scheduled",
            "priority": "high",
            "lane": "A",
            "objective": "Enhance Local MCP with an AST-based 'get_file_signatures' tool for context-light viewing to drastically cut token costs on file reads.",
            "file_scope": ["mcp_server_local/server.py"],
            "validation_commands": ["python -m py_compile mcp_server_local/server.py"]
        },
        {
            "template_id": "tpl-phasex-026",
            "state": "scheduled",
            "priority": "high",
            "lane": "C",
            "objective": "Build a Local MCP memory cache (TTL-based) to prevent re-querying the same large markdown roadmaps repeatedly.",
            "file_scope": ["mcp_server_local/server.py", "core/integrations/mcp_client.py"],
            "validation_commands": ["python -m py_compile mcp_server_local/server.py"]
        },
        {
            "template_id": "tpl-phasex-027",
            "state": "scheduled",
            "priority": "medium",
            "lane": "A",
            "objective": "Add an offline Summarizer utility in scripts/prompting/summarize_docs.py to condense 20+ page docs into 5-line semantic index updates.",
            "file_scope": ["scripts/prompting/summarize_docs.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/summarize_docs.py"]
        },
        {
            "template_id": "tpl-phasex-028",
            "state": "scheduled",
            "priority": "high",
            "lane": "D",
            "objective": "Integrate Local MCP as a standard dynamic context injection provider for the Prompt Pack builder, replacing static file dumping.",
            "file_scope": ["scripts/prompting/build_prompt_packet.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/build_prompt_packet.py"]
        },
        
        # Phase Block 2: Omni-Map Task Extraction Pipeline
        {
            "template_id": "tpl-phasex-029",
            "state": "scheduled",
            "priority": "high",
            "lane": "B",
            "objective": "Implement Markdown parser (scripts/prompting/omni_to_tasks.py) that reads unchecked vector items in OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md and produces JSON backlog candidates.",
            "file_scope": ["scripts/prompting/omni_to_tasks.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/omni_to_tasks.py"]
        },
        {
            "template_id": "tpl-phasex-030",
            "state": "scheduled",
            "priority": "medium",
            "lane": "B",
            "objective": "Add interactive CLI approval gate (scripts/prompting/approve_tasks.py) for new Omni-Map tasks before committing them to BACKLOG_POOL_V1.json.",
            "file_scope": ["scripts/prompting/approve_tasks.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/approve_tasks.py"]
        },
        {
            "template_id": "tpl-phasex-031",
            "state": "scheduled",
            "priority": "high",
            "lane": "C",
            "objective": "Add automated bidirectional sync script linking queue 'done' state to Omni-Map markdown checkbox completion and achievements.",
            "file_scope": ["scripts/prompting/sync_omni_state.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/sync_omni_state.py"]
        },

        # Phase Block 3: Recursive Verification and Self-Healing
        {
            "template_id": "tpl-phasex-032",
            "state": "scheduled",
            "priority": "medium",
            "lane": "D",
            "objective": "Modify run_queue_cycle.py to capture validation stdout/stderr to Outcome records instead of just pass/fail boolean.",
            "file_scope": ["scripts/prompting/run_queue_cycle.py", "docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json"],
            "validation_commands": ["python -m py_compile scripts/prompting/run_queue_cycle.py"]
        },
        {
            "template_id": "tpl-phasex-033",
            "state": "scheduled",
            "priority": "high",
            "lane": "A",
            "objective": "Add self-healing protocol: If a task blocks, watchdog auto-generates a 'wpk-heal-xxx' pending task with the stderr log to fix the code on the next cycle.",
            "file_scope": ["scripts/prompting/run_queue_cycle.py", "docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md"],
            "validation_commands": ["python -m py_compile scripts/prompting/run_queue_cycle.py"]
        },
        {
            "template_id": "tpl-phasex-034",
            "state": "scheduled",
            "priority": "high",
            "lane": "D",
            "objective": "Add git-diff drift detection to verify_prompt_ops.py to immediately fail operations if Gemini edits out-of-scope files.",
            "file_scope": ["scripts/prompting/verify_prompt_ops.py"],
            "validation_commands": ["python scripts/prompting/verify_prompt_ops.py"]
        },

        # Phase Block 4: Guild Parallel Execution Capabilities
        {
            "template_id": "tpl-phasex-035",
            "state": "scheduled",
            "priority": "medium",
            "lane": "B",
            "objective": "Expand Live Batch Loop to query available Local Agents via Guild IPC and dispatch multiple non-overlapping tasks concurrently.",
            "file_scope": ["scripts/prompting/run_queue_cycle.py", "core/managers/tasks.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/run_queue_cycle.py"]
        },
        {
            "template_id": "tpl-phasex-036",
            "state": "scheduled",
            "priority": "medium",
            "lane": "C",
            "objective": "Implement collision checker in refill_queue.py to ensure concurrently pending tasks do not share identical 'file_scope' globs.",
            "file_scope": ["scripts/prompting/refill_queue.py"],
            "validation_commands": ["python scripts/prompting/refill_queue.py --help"]
        },
        {
            "template_id": "tpl-phasex-037",
            "state": "scheduled",
            "priority": "low",
            "lane": "A",
            "objective": "Create docs/planning/prompting/GEMINI_ORDER_PARALLEL_BUILD.md defining rules for autonomous multi-agent orchestration.",
            "file_scope": ["docs/planning/prompting/GEMINI_ORDER_PARALLEL_BUILD.md"],
            "validation_commands": ["python scripts/validate_index_paths.py --index docs/INDEX.md"]
        },

        # Phase Block 5: Machine Learning & Capability Optimization
        {
            "template_id": "tpl-phasex-038",
            "state": "scheduled",
            "priority": "low",
            "lane": "B",
            "objective": "Analyze past SESSION_LOG.md success rates to assign automated priority weights to new Omni-Map tasks.",
            "file_scope": ["scripts/prompting/analyze_success_rates.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/analyze_success_rates.py"]
        },
        {
            "template_id": "tpl-phasex-039",
            "state": "scheduled",
            "priority": "low",
            "lane": "B",
            "objective": "Train a local lightweight Naive Bayes or heuristic classifier to automatically route refilled tasks to Lanes A/B/C/D based on file paths.",
            "file_scope": ["scripts/prompting/lane_router.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/lane_router.py"]
        },
        {
            "template_id": "tpl-phasex-040",
            "state": "scheduled",
            "priority": "medium",
            "lane": "D",
            "objective": "Periodically sweep ARCHIVE_DONE_V1.json to extract 'Strategy Context Packs' (lessons learned) and inject them into future prompt templates.",
            "file_scope": ["scripts/prompting/extract_lessons.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/extract_lessons.py"]
        },

        # Phase Block 6: Deep System & Architectural Stability
        {
            "template_id": "tpl-phasex-041",
            "state": "scheduled",
            "priority": "high",
            "lane": "C",
            "objective": "Add a background integration test runner that executes automatically every 10 queue cycles to catch delayed regressions.",
            "file_scope": ["scripts/prompting/watchdog_loop.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/watchdog_loop.py"]
        },
        {
            "template_id": "tpl-phasex-042",
            "state": "scheduled",
            "priority": "high",
            "lane": "D",
            "objective": "Implement offline token-budget dry runs using `tiktoken` inside build_prompt_packet.py to guarantee strict token limits before sending to API.",
            "file_scope": ["scripts/prompting/build_prompt_packet.py", "requirements.txt"],
            "validation_commands": ["python -m py_compile scripts/prompting/build_prompt_packet.py"]
        },
        {
            "template_id": "tpl-phasex-043",
            "state": "scheduled",
            "priority": "high",
            "lane": "D",
            "objective": "Establish a 'budget drain' circuit breaker in run_queue_cycle.py that pauses the watchdog if daily token/API limits are nearing exhaustion.",
            "file_scope": ["scripts/prompting/run_queue_cycle.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/run_queue_cycle.py"]
        },
        {
            "template_id": "tpl-phasex-044",
            "state": "scheduled",
            "priority": "medium",
            "lane": "B",
            "objective": "Refactor core/managers/tasks.py orchestration logic to use the new JSON Live Batch queues as its native FCFS backing store.",
            "file_scope": ["core/managers/tasks.py"],
            "validation_commands": ["python -m py_compile core/managers/tasks.py"]
        },
        {
            "template_id": "tpl-phasex-045",
            "state": "scheduled",
            "priority": "high",
            "lane": "C",
            "objective": "Enable MCP Server to serve WORK_ORDER_QUEUE_V1.json dynamically as an MCP Resource to standard generic AI clients.",
            "file_scope": ["mcp_server_local/server.py"],
            "validation_commands": ["python -m py_compile mcp_server_local/server.py"]
        },

        # Phase Block 7: Complete the Infinite Loop
        {
            "template_id": "tpl-phasex-046",
            "state": "scheduled",
            "priority": "low",
            "lane": "A",
            "objective": "Implement continuous cleanup worker that converts legacy markdown handoff docs into schema-valid backlog queue items.",
            "file_scope": ["scripts/prompting/convert_legacy_handoffs.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/convert_legacy_handoffs.py"]
        },
        {
            "template_id": "tpl-phasex-047",
            "state": "scheduled",
            "priority": "medium",
            "lane": "D",
            "objective": "Add CLI dashboard (scripts/prompting/dashboard.py) to visualize live Token Cost vs. Task Completion rate metrics via rich console output.",
            "file_scope": ["scripts/prompting/dashboard.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/dashboard.py"]
        },
        {
            "template_id": "tpl-phasex-048",
            "state": "scheduled",
            "priority": "high",
            "lane": "B",
            "objective": "Finalize 'Autonomous Dev' executive status report generator to automatically aggregate daily achievements, bugs healed, and API costs.",
            "file_scope": ["scripts/prompting/generate_exec_report.py"],
            "validation_commands": ["python -m py_compile scripts/prompting/generate_exec_report.py"]
        }
    ]

    existing_ids = {item.get("template_id") for item in backlog.get("items", [])}
    added = 0
    for task in deep_tasks:
        if task["template_id"] not in existing_ids:
            backlog["items"].append(task)
            added += 1

    if added > 0:
        backlog["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        save_json(BACKLOG_PATH, backlog)
        print(f"Successfully appended {added} deep planning phases to the backlog pool.")
    else:
        print("All deep planning phases are already in the backlog.")

if __name__ == "__main__":
    append_deep_planning()
