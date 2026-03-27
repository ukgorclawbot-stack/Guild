# Verification Plan (post-triage)

Purpose: Track follow-up validation for recent changes kept as-is during triage.

1) Merlin proxy/auth
   - Verify `/merlin/operations/*` proxy requests with `MERLIN_API_URL` and `MERLIN_API_KEY` set.
   - Confirm default key is overridden in env; check headers propagated correctly.
   - Exercise auth exemptions (`/merlin/status`, `/merlin/operations/capabilities`) to ensure no unintended exposure.

2) Research defaults and ingestion
   - Validate `store_to_knowledge=True` default and psutil-based resource gating (skip non-high when CPU/MEM >90%).
   - Ensure background ingestion task completes and does not leak tasks or block response.

3) Workspace quarantine behavior
   - Run cleanup paths (temp/duplicate/cache) and confirm items are quarantined under `artifacts/quarantine` with expected structure.
   - Verify "shortest_path" duplicate keep-strategy yields expected retained files.

4) Alertmanager templates
   - Decide whether to restore `monitoring/alertmanager/templates/pagerduty.tmpl` and `slack.tmpl` or keep them removed.

5) Startup scripts adjustments
   - `aas_boot_all.py` / `aas_orchestrator.py`: confirm `X-AAS-Token` header use and host normalization (`0.0.0.0` -> `127.0.0.1`) work with real runtime.
   - `aas_launcher.py`: confirm new boot logs (`hub_boot_stdout.log`, `hub_boot_stderr.log`, `hub_boot_diagnostic.log`) capture output and don’t break launch on Windows/Unix.

6) Core routing changes
   - Confirm ACK listener deferred init in `core/agent_gateway.py` does not drop ACKs during startup.
   - Confirm auth middleware JSON responses behave as expected for failed auth.

Notes
- No commits made; this plan is a reminder checklist.
