# Prompt Quality Checklist (AAS)

This checklist ensures that all Gemini prompts and work packets meet the required standards for reliability and contract adherence.

## 1. Scope Hard-Limits
- [ ] Does the prompt explicitly define a `file_scope`?
- [ ] Are the changes restricted ONLY to the defined scope?
- [ ] Does the prompt include a "Fail closed on scope violation" instruction?

## 2. Contract Adherence
- [ ] Does the output follow the required JSON schema?
- [ ] Are all universal envelope fields present (`kind`, `topic`, `message_id`, etc.)?
- [ ] Is the terminology consistent with existing AAS contracts?

## 3. Operability
- [ ] Does the prompt include concrete `validation_commands`?
- [ ] Are the commands non-destructive and suitable for CI?
- [ ] Is the expected output concise and deterministic?

## 4. Safety & Governance
- [ ] Does the prompt avoid accessing secrets or API keys?
- [ ] Is the plan approved before implementation?
- [ ] Are all critical shell commands explained before execution?
