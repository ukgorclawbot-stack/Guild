# Codex Steering and Subagent Orchestration (Draft)

This doc defines a workflow for:
- mid-task steering (interrupt and redirect)
- subagent orchestration (parallel workstreams)

The goal is to keep long-range execution reliable without overloading context.

## Mid-task steering

Steering is a controlled interruption that changes direction quickly.

When to steer:
- architecture assumption is wrong
- discovered constraint changes the approach
- output is getting too broad or too slow

How to steer (format)

Use a small steering message:

```
STEER:
- Change: <what to change>
- Keep: <what remains true>
- Reason: <why>
```

Expected agent behavior:
- stop old path
- summarize new plan in 3-5 bullets
- continue with a single micro-batch

## Subagent orchestration

Parallelize when workstreams do not depend on each other.

Recommended subagents:
- Research evaluator:
  - summarize methodology and transferable ideas
  - list non-transferable assumptions
- Repo explorer:
  - find existing patterns and integration points
  - report file paths and key interfaces
- Drafting assistant:
  - draft schema + examples + wrappers for one contract cluster

Subagent output requirements:
- short, actionable bullets
- exact file path references when relevant
- no large dumps

## Context length strategy

Principle:
- prefer small, targeted context in requests

If using very large context windows:
- still chunk work into micro-batches
- do not rely on "everything in context" as the primary mechanism

## Anti-overload rules

- avoid fetching huge pages
- prefer indexes/llms.txt to discover docs before drilling in
- keep each micro-batch to one or two deliverables
