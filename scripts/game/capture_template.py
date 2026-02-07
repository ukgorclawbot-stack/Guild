"""Capture a template image via Maelstrom gRPC."""

import argparse
import asyncio
import json
import os
import sys

try:
    from plugins.maelstrom.grpc_client import MaelstromClient
except Exception as exc:  # pragma: no cover - import guard
    print(f"Maelstrom gRPC client unavailable: {exc}")
    sys.exit(1)


async def main() -> int:
    parser = argparse.ArgumentParser(description="Capture template via Maelstrom gRPC")
    parser.add_argument(
        "--address",
        default=os.getenv("MAELSTROM_GRPC_ADDRESS", "localhost:50052"),
        help="Maelstrom gRPC address",
    )
    parser.add_argument("--template", required=True, help="Template key/name to save")
    parser.add_argument("--cursor", action="store_true", help="Capture around cursor")
    parser.add_argument(
        "--x", type=int, help="Left X (window-relative unless --source screen)"
    )
    parser.add_argument(
        "--y", type=int, help="Top Y (window-relative unless --source screen)"
    )
    parser.add_argument("--width", type=int, help="Capture width")
    parser.add_argument("--height", type=int, help="Capture height")
    parser.add_argument("--size", type=int, help="Square size (cursor mode)")
    parser.add_argument(
        "--padding", type=int, default=0, help="Padding around capture region"
    )
    parser.add_argument(
        "--source",
        choices=["window", "screen", "desktop", "absolute"],
        default="window",
        help="Capture source reference",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Overwrite existing template"
    )
    parser.add_argument("--no-reload", action="store_true", help="Skip template reload")
    parser.add_argument("--no-focus", action="store_true", help="Skip focus attempt")

    args = parser.parse_args()

    async with MaelstromClient.connect(args.address) as client:
        if args.cursor:
            payload = {
                "template": args.template,
                "padding": args.padding,
                "overwrite": args.overwrite,
            }
            if args.size:
                payload["size"] = args.size
            if args.width:
                payload["width"] = args.width
            if args.height:
                payload["height"] = args.height
            if args.no_reload:
                payload["reload"] = False
            result = await client.execute_command("capture_template_cursor", payload)
        else:
            if (
                args.x is None
                or args.y is None
                or args.width is None
                or args.height is None
            ):
                parser.error(
                    "--x/--y/--width/--height are required unless --cursor is set"
                )
            payload = {
                "template": args.template,
                "x": args.x,
                "y": args.y,
                "width": args.width,
                "height": args.height,
                "padding": args.padding,
                "source": args.source,
                "overwrite": args.overwrite,
            }
            if args.no_reload:
                payload["reload"] = False
            if args.no_focus:
                payload["ensure_foreground"] = False
            result = await client.execute_command("capture_template", payload)

    try:
        output = json.loads(result.output) if result.output else {}
    except json.JSONDecodeError:
        output = result.output

    print(
        json.dumps(
            {"success": result.success, "output": output, "error": result.error},
            indent=2,
        )
    )
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
