# Research Note: tpl-omni-25F7B2
## Objective: “Teach-back” copilots that explain design decisions

### Concept
A "Teach-back" copilot is an agent that doesn't just write code, but also quizzes the developer on the architecture it just implemented. This ensures that the developer actually understands the design rather than blindly accepting the AI's output.

### Implementation Ideas
1. **Interactive Review**: After a code change, Gemini asks: "I used the `Registry` pattern here instead of a simple dict. Can you tell me why that's better for AAS plugins?"
2. **Design Socratic Method**: The agent provides 3 possible implementation options and asks the dev to choose one and justify it based on the `PHASE_X` guidelines.
3. **Knowledge Retrieval**: Integrating with the `mcp_server_local` to cite specific lines in the architecture docs that justify a decision.

### Next Steps
- Implement `scripts/prompting/teach_back_logic.py`.
- Add a `--quiz` flag to the Gemini CLI for interactive sessions.
