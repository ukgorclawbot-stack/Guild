from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export AAS Hub OpenAPI schema from core.web_server."
    )
    parser.add_argument(
        "--output",
        default="artifacts/openapi.json",
        help="Output path for the OpenAPI JSON file.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Write compact JSON instead of pretty-printed output.",
    )
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("AAS_DB_PATH", str(Path("artifacts") / "openapi.db"))

    from core.managers import ManagerHub
    from core.web_server import create_app

    hub = ManagerHub.create()
    app = create_app(hub)
    schema = app.openapi()

    indent = None if args.compact else 2
    output_path.write_text(json.dumps(schema, indent=indent), encoding="utf-8")
    print(f"OpenAPI schema written to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
