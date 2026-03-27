# Research Note: tpl-omni-D40080
## Objective: Contextual tutoring surfaces embedded in dev workflows

### Concept
Developer education is a critical bottleneck in AAS due to its strict contract-first architecture. Instead of relying on static documentation, we propose "Contextual Tutoring" where the AAS agent (Gemini) proactively suggests educational snippets based on the current file being edited.

### Implementation Ideas
1. **Gemini CLI Tool**: `gemini-cli tutor <file_path>` - analyzes the file and provides a summary of the architectural patterns used.
2. **VSCode Integration**: A decoration provider that adds "Why?" buttons next to complex contracts or core manager calls.
3. **Automated Explanatory Commits**: When Gemini makes a change, it includes a `TUTORING.md` file in the PR explaining the architectural rationale for the new developer.

### Next Steps
- Implement `scripts/prompting/tutor_context.py` to extract semantic meanings from contract usage.
- Integrate with the existing `mcp_server_local` to provide this via the `get_context_brief` tool.
