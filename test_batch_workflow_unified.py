"""Regression test for scripts.batch_workflow using UnifiedBatch backend."""

from scripts.batch_workflow import BatchWorkflowOrchestrator


class MockUnifiedBatch:
    def run_workflow(self, dry_run: bool = False, force_recycle: bool = False):
        _ = force_recycle
        return {
            "cleared": {
                "stats": {
                    "batches_checked": 3,
                    "batches_completed": 2,
                    "batches_retrieved": 2,
                    "batches_failed": 0,
                    "results_archived": 1,
                }
            },
            "recycled": {
                "processed": 2,
                "tasks_created": 5,
                "skipped": 0,
                "errors": 0,
            },
            "dry_run": dry_run,
        }


def test_batch_workflow_uses_unified_backend():
    orchestrator = BatchWorkflowOrchestrator(unified_batch=MockUnifiedBatch())
    result = orchestrator.run_full_workflow(dry_run=True)

    assert "duration" in result
    assert result["clear_result"]["stats"]["batches_completed"] == 2
    assert result["recycle_stats"]["tasks_created"] == 5

    print("✅ batch_workflow orchestrator uses UnifiedBatch backend")


if __name__ == "__main__":
    test_batch_workflow_uses_unified_backend()
    print("\n✅ Batch workflow unified backend test passed!\n")
