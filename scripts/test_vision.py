"""
Vision analysis test utility.

Usage:
  python scripts/test_vision.py --image path/to/image.png
  python scripts/test_vision.py --image path/to/image.png --ui
  python scripts/test_vision.py --image path/to/image.png --prompt "Describe UI"
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.handoff.vision import VisionClient


async def _run(args: argparse.Namespace) -> None:
    client = VisionClient()
    if args.ui:
        result = await client.detect_ui_elements(args.image, prompt=args.prompt)
    else:
        result = await client.describe_screenshot(args.image, prompt=args.prompt)
    print(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="Test multi-modal vision analysis.")
    parser.add_argument("--image", required=True, help="Path to the image file.")
    parser.add_argument(
        "--prompt",
        default=None,
        help="Optional prompt override for the vision request.",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="Use the UI element detection prompt.",
    )
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.exists():
        print(f"Image not found: {image_path}")
        return 1

    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"Vision test failed: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
