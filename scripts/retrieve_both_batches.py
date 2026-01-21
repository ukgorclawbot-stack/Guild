"""Retrieve and save results from both completed batches"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json
from core.config import load_config
from core.presets import batch_bundle
from datetime import datetime, timezone
from loguru import logger

config = load_config()
context = batch_bundle.create_context(config=config)

# Both completed batches
batches = [
    "batch_6959bf81f4588190ba2f533dffd5005e",  # 6 tasks
    "batch_6959c7f462008190ac8888fda6d28d7c",  # 3 tasks
]


def retrieve_batch(batch_id: str):
    """Retrieve and save results for a single batch"""
    try:
        logger.info(f"🔍 Retrieving batch: {batch_id}")

        # Get batch details
        details = batch_bundle.get_batch_details(context, batch_id)

        if details["status"] != "completed":
            logger.warning(f"Batch {batch_id} not completed yet: {details['status']}")
            return None

        logger.success("✅ Batch completed! Downloading results...")

        output_file_id = details.get("output_file_id")
        if not output_file_id:
            raise ValueError("Batch has no output file ID")

        results = batch_bundle.download_batch_results(context, output_file_id)
        logger.info(f"📊 Retrieved {len(results)} result(s)")

        # Save to file
        output_path = Path("artifacts/batch/results") / f"{batch_id}_results.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            payload = batch_bundle.build_results_payload(details, results)
            json.dump(payload, f, indent=2)

        logger.success(f"💾 Saved to: {output_path}")

        # Display summary
        print(f"\n{'=' * 70}")
        print(f"Batch: {batch_id}")
        print(f"Results: {len(results)}")
        print(f"{'=' * 70}")

        for i, result in enumerate(results, 1):
            custom_id = result.get("custom_id", "N/A")

            if result.get("response"):
                response = result["response"]
                if response.get("body"):
                    body = response["body"]
                    if "choices" in body:
                        content = body["choices"][0]["message"]["content"]
                        print(f"\n{i}. Task: {custom_id}")
                        print(f"   Length: {len(content)} characters")
                        print(f"   Preview: {content[:150]}...")
            elif result.get("error"):
                print(f"\n{i}. ❌ Task {custom_id} - Error: {result['error']}")

        return output_path

    except Exception as e:
        logger.error(f"Failed to retrieve batch {batch_id}: {e}")
        return None


if __name__ == "__main__":
    print("🚀 Retrieving results from completed batches...\n")

    saved_files = []
    for batch_id in batches:
        output_file = retrieve_batch(batch_id)
        if output_file:
            saved_files.append(output_file)
        print()  # Blank line between batches

    print(f"\n{'=' * 70}")
    print(f"✅ Retrieved {len(saved_files)} batch(es)")
    for file in saved_files:
        print(f"   📄 {file}")
    print(f"{'=' * 70}")
