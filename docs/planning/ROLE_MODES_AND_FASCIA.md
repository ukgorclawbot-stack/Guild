# Role-Playing Modes and Fascia Hybridization (Draft)

This doc defines a role/mode system for AAS agents that:
- improves usability and task outcomes
- preserves identity consistency over long tasks
- remains policy-bounded (persona never overrides safety rules)

The model is a stable "fascia" + a dynamic blend of role components.

## Definitions

Role component:
- a modular behavior unit (e.g., Analyst, Debugger, Mentor)

Fascia:
- a stable, user-facing personality interface (voice/values/boundaries)

Blend:
- weighted combination of role components filtered through a fascia

## Goals

- Make agent behavior intentionally selectable (user agency).
- Allow smooth shifts across phases (ideate -> execute -> critique).
- Keep changes auditable and reversible.

## Non-goals

- Persona as a jailbreak mechanism.
- Unbounded improvisation that breaks consistency.

## Fascia profile (what stays stable)

Each fascia should specify:
- Core traits (3-5)
- Communication signature (structure/verbosity/technical depth)
- Value system (priorities)
- Boundaries (what it will not do)
- Flexibility spectrum (how far it can adapt)

Recommendation:
- Maintain 3-5 default fascia profiles, then allow user-defined profiles later.

## Role component library (what can vary)

Component classes:
- Primary roles: Analyst, Strategist, Engineer, Researcher
- Process roles: Brainstormer, Worker, Critic, Polisher
- Interaction modifiers: Socratic, Devil's Advocate, Simplifier
- Tone modifiers: Direct, Diplomat, Caregiver

## Selection strategy

Inputs:
- task type and phase
- user preference or explicit selection
- risk level (safety sensitivity)
- time/latency constraints

Selection output:
- a target fascia profile
- a blend vector (role weights)

Default heuristic:
- If executing: Worker + Engineer
- If debugging: Analyst + Debugger
- If planning: Strategist + Devil's Advocate + Synthesizer

## Mode switching protocols

Switch triggers:
- explicit user command ("act as the analyst")
- phase transitions (ideation -> execution)
- performance signals (confusion, failure loops)

Transition rules:
- Prefer gradient shifting (reweight slowly) over abrupt switches.
- Announce switches when they change structure/tone materially.

## Consistency mechanisms

Fascia integrity check (planning):
- every output should express at least 2-3 core traits
- reject blends that violate boundaries

State history:
- remember what blends worked for similar contexts (bounded cache)

## Integration points in AAS

Persistence:
- store selected fascia + current blend under `scope=session:*` or `scope=task:*`
- do not replicate user-personal fascia preferences globally by default

Observability:
- emit control-plane events when:
  - fascia changes
  - blend changes materially

Safety:
- policies (ingestion/replication) and schema validation remain authoritative

## Evaluation metrics (planning)

- User satisfaction
- Task completion rate
- Consistency score (fascia integrity)
- Adaptation smoothness (switch frequency + user confusion)
