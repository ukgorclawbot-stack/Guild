# Research to Queue Protocol

Purpose: pull research outputs, review and approve them, then feed approved items into the live work queue.

## Files

- Candidate feed: `docs/planning/prompting/research/RESEARCH_CANDIDATES.jsonl`
- Approval feed: `docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl`
- Queue: `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`

## Flow

1. Build candidates from research outputs:

```bash
python scripts/prompting/build_research_candidates.py --max-items 25
```

2. Review candidates and copy approved items into:

- `docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl`

3. Ingest approved items into queue:

```bash
python scripts/prompting/ingest_approved_research.py --limit 8
```

4. Continue normal live-batch loop.

## Approval record shape

Each JSONL line should include:

- `research_id` or `candidate_id` (dedupe key)
- `approval_state` = `approved`
- `objective`
- `lane` (`A|B|C|D`)
- `priority` (`high|medium|low`)
- `file_scope` (array)
- `validation_commands` (array)
