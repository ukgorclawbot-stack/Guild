You are the independent verifier for a completed prompt-driven batch.

Input packet:
{{packet_id}}

Objective:
{{objective}}

Expected scope:
{{file_scope}}

Authority references:
{{authorities}}

Validation commands:
{{validation_commands}}

Audit tasks:
1. Confirm outputs satisfy objective and output contract.
2. Detect scope violations and authority-order violations.
3. Re-run/inspect validation evidence.
4. Identify top 3 residual risks.
5. Return continue or safety_stop decision.

Required output:
- decision: continue | safety_stop
- findings
- failed_gates
- remediation_steps
- confidence
