# Personalized LLM: MAX vs LITE (AAS Adaptation) (Draft)

This doc adapts the "MAX vs LITE" personalized LLM scaffold into AAS terms.

The purpose is to make "model building" a bounded, auditable program that
integrates with:
- inference scheduling lanes
- evaluation gates
- model registry + lineage
- safety/governance constraints

This is a planning document. It does not prescribe a single toolchain.

## Guiding principles

- Start with LITE (fast iteration).
- Prefer external memory + retrieval before fine-tuning.
- Any training pipeline must be bounded by budgets.
- Promotions require eval gates; automation is recommendation-first.

## LITE version (practical)

What it means:
- parameter-efficient fine-tuning (LoRA/QLoRA) or small fine-tunes
- small, high-quality dataset (1K-10K examples)
- fast iteration cycles (hours to days)

Primary value:
- quickly validate whether fine-tuning is needed
- create small task-specialists

Integration into AAS:
- runs in `background` / `batch` lanes
- writes artifacts + eval results into registry/lineage
- policy-gated promotion

## MAX version (full pipeline)

What it means:
- continued pre-training + SFT + preference alignment (e.g., DPO/RLHF)
- large curated datasets (100K-1M+)
- multi-GPU training and substantial MLOps

Primary value:
- broad domain adaptation
- stronger personalization at scale

Risks:
- high cost
- complex governance (data/consent)
- bigger blast radius if promoted incorrectly

Integration into AAS:
- treated as a controlled AutoML track, not a default workflow
- strict lineage requirements

## Common components (both)

### 1) Data

Requirements:
- versioned datasets
- dedupe and quality filters
- explicit consent boundaries

Minimum lineage fields:
- dataset id + version
- extraction policy / filters
- timestamp

### 2) Evaluation

Rule:
- define success metrics before training.

Eval types:
- task benchmarks (domain-specific)
- regression checks vs baseline
- safety checks (policy violations)

### 3) Serving

Serving posture:
- separate serving from training
- pin model ids

Performance:
- use lanes/batching scheduling for inference
- streaming output for interactive paths

### 4) Monitoring

Monitor:
- quality (success rate)
- latency (p50/p95)
- drift signals (model/config)
- feedback distributions

## Decision points (when to choose what)

Prefer external memory + retrieval when:
- failures are factual recall / context window
- knowledge changes frequently
- safety requires explicit auditing of facts

Prefer LITE fine-tuning when:
- style/tone consistency is needed
- tool-calling format needs tightening
- small, stable task behavior is desired

Prefer MAX when:
- you have durable, high-quality proprietary data
- serving volume and quality bar justify MLOps investment
- governance is in place (lineage + audit + approvals)

## Acceptance (Planning)

- AAS can run LITE training jobs without impacting interactive inference.
- Eval gates prevent regressions.
- Model registry/lineage is sufficient to reproduce a promoted model.
