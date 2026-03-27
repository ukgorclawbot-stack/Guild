
import sys
import os
from pathlib import Path

# Add project root to sys.path
project_root = str(Path(__file__).resolve().parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from uaf.orchestrator import UnifiedAgentOrchestrator, AgentRequest
from uaf.protection import IncrementalDelay, RequestBatcher

def test_protection_imports():
    print("Testing protection imports...")
    delay = IncrementalDelay()
    print(f"IncrementalDelay initialized: {delay.current_delay}")
    
    batcher = RequestBatcher(batch_size=2)
    print(f"RequestBatcher initialized with batch_size={batcher.batch_size}")

def test_orchestrator_batch():
    print("Testing Orchestrator batch_execute...")
    # Initialize without cloud to avoid needing keys
    orchestrator = UnifiedAgentOrchestrator(enable_cloud=False)
    
    requests = [
        AgentRequest(task_type="chat", description=f"Test request {i}")
        for i in range(3)
    ]
    
    print(f"Executing {len(requests)} requests in batches...")
    results = orchestrator.batch_execute(requests, batch_size=2, delay_between_batches=0.1)
    
    print(f"Got {len(results)} results.")
    for i, res in enumerate(results):
        print(f"Result {i}: ok={res.ok}")

if __name__ == "__main__":
    try:
        test_protection_imports()
        test_orchestrator_batch()
        print("All basic tests passed!")
    except Exception as e:
        print(f"Tests failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
