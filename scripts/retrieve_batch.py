"""Retrieve completed batch results"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json
from core.config import AASConfig
from core.presets import batch_bundle
from datetime import datetime, timezone

config = AASConfig()
context = batch_bundle.create_context(config=config)

# Batch info
batch_id = "batch_69584040cec481909fc0163f3b46f79e"
task_id = "AAS-113"  # From monitor_state.json

print(f"🔍 Retrieving batch: {batch_id}")
print(f"   Task: {task_id}\n")

try:
    # Get batch details
    details = batch_bundle.get_batch_details(context, batch_id)
    print(f"Status: {details['status']}")
    print(f"Request counts: {details['request_counts']}")
    print(f"Created: {details['created_at']}")

    if details["status"] == "completed":
        print("\n✅ Batch completed! Downloading results...\n")

        output_file_id = details.get("output_file_id")
        if not output_file_id:
            raise ValueError("Batch has no output file ID")
        results = batch_bundle.download_batch_results(
            context,
            output_file_id,
        )

        print(f"\n📊 Results ({len(results)} response(s)):\n")

        # Save to file
        output_path = Path("artifacts/batch/results") / f"{batch_id}_processed.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        payload = batch_bundle.build_results_payload(
            details,
            results,
            task_id=task_id,
        )

        with open(output_path, "w") as f:
            json.dump(payload, f, indent=2)

        print(f"💾 Saved to: {output_path}")

        # Display summary
        print("\n" + "=" * 70)
        for i, result in enumerate(results, 1):
            if result.get("response"):
                response = result["response"]
                if response.get("body"):
                    body = response["body"]
                    if "choices" in body:
                        content = body["choices"][0]["message"]["content"]
                        print(f"\nResult {i}:")
                        print(f"  Custom ID: {result.get('custom_id', 'N/A')}")
                        print(f"  Content preview: {content[:200]}...")
                        print(f"  Full length: {len(content)} characters")
            elif result.get("error"):
                print(f"\n❌ Error in result {i}: {result['error']}")

        print("\n" + "=" * 70)
        print(f"\n✅ Batch {batch_id} processed successfully!")
        print(f"   Task: {task_id}")
        print(f"   Results file: {output_path}")

    else:
        print(f"\n⏳ Batch not ready yet (status: {details['status']})")

except Exception as e:
    print(f"\n❌ Error retrieving batch: {e}")
    import traceback

    traceback.print_exc()
