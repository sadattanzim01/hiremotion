"""Export the OpenAPI schema without running the server.

Usage: uv run python -m hiremotion_api.openapi [--out PATH]
"""

import argparse
import json
from pathlib import Path
from typing import Any

from hiremotion_api.config import Settings
from hiremotion_api.main import create_app

DEFAULT_OUT = Path(__file__).resolve().parents[2] / "openapi.json"


def build_schema() -> dict[str, Any]:
    # Defaults only, so the output does not depend on the local .env.
    return create_app(Settings(_env_file=None)).openapi()


def render_schema(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Write the HireMotion OpenAPI schema as JSON.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    out: Path = args.out
    out.write_text(render_schema(build_schema()), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
