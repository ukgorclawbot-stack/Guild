# Open Questions: AutoML / "AI Builds AI"

This list captures open questions for the Self-AI building AI program.

## Objectives

1) What is the objective source of truth?
- eval suites only?
- user feedback signals?

2) Multi-objective optimization
- how to trade off quality vs latency vs cost vs safety?

## Data governance

1) Data sources
- which datasets are allowed?
- how is consent handled?

2) Lineage
- what minimum lineage fields are required to reproduce a run?

3) Personalization data
- what personal sources are allowed (docs, code, chats)?
- how do we dedupe and redact?

## Safety and verification

1) Sandboxing
- how to isolate training and evaluation execution?

2) Deployment gates
- who approves promotions?
- what regression thresholds block promotion?

3) Training vs retrieval
- when should we prefer external memory + retrieval over fine-tuning?
- what is the decision checklist to avoid unnecessary training?

## Compute budgets

1) Budget enforcement
- per task, per hive, per day?

2) Scheduling
- how to ensure training never starves interactive lanes?

3) Tiering
- should we formalize LITE (LoRA/QLoRA) vs MAX (full pipeline) budgets?

## Scope

1) Eligible workloads
- which tasks can be trained automatically?
- which must be curated/human?
