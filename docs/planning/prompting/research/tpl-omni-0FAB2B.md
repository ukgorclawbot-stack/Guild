# Research Note: tpl-omni-0FAB2B
## Objective: Personalized learning plans derived from task history

### Concept
Every developer (or AI agent) has a unique history of successes and failures in the AAS codebase. By analyzing this history, Gemini can generate "Personalized Learning Plans" (PLPs) that suggest specific areas of the roadmap or contracts to study.

### Implementation Ideas
1. **History Analysis**: Run a periodic sweep of `ARCHIVE_DONE_V1.json` and `SESSION_LOG.md` to identify files where a specific `author_id` (or agent) frequently encounters validation errors.
2. **Curriculum Generation**: Mapping those error patterns to "AAS Mastery Modules" (e.g., "Contract Versioning 101", "Memory Scoping").
3. **Adaptive Onboarding**: New developers are assigned tasks based on their PLP, gradually increasing complexity as they master core AAS concepts.

### Next Steps
- Implement `scripts/prompting/analyze_dev_history.py` to extract error clusters.
- Create the initial `docs/curriculum/` directory with basic mastery modules.
