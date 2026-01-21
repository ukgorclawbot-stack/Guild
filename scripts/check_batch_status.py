"""Quick script to check batch status"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import AASConfig
from core.presets import batch_bundle

config = AASConfig()
context = batch_bundle.create_context(config=config)


# Check the active batch
batch_id = "batch_69584040cec481909fc0163f3b46f79e"
print(f"Checking batch: {batch_id}\n")

try:
    status = batch_bundle.get_batch_status(context, batch_id)
    print(f"Status: {status['status']}")
    print(f"Created: {status['created_at']}")
    print(f"Request counts: {status['request_counts']}")

    if status["status"] == "completed":
        print("\n✅ Batch is COMPLETED! Ready to retrieve results.")
    elif status["status"] == "failed":
        print("\n❌ Batch FAILED")
    elif status["status"] in ["validating", "in_progress", "finalizing"]:
        print(f"\n⏳ Batch is {status['status'].upper()}... still processing")
    else:
        print(f"\n📊 Batch status: {status['status']}")


except Exception as e:
    print(f"❌ Error checking batch: {e}")
