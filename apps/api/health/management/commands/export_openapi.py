from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand
from drf_spectacular.generators import SchemaGenerator


class Command(BaseCommand):
    help = "Write the generated OpenAPI document for implemented /api/v1 routes."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--output",
            default="",
            help="Destination path. Defaults to <repo>/contracts/openapi.v1.json.",
        )

    def handle(self, *args, **options) -> None:
        repo_root = Path(__file__).resolve().parents[5]
        output = (
            Path(options["output"])
            if options["output"]
            else repo_root / "contracts" / "openapi.v1.json"
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        schema = SchemaGenerator().get_schema(request=None, public=True)
        output.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.stdout.write(f"Wrote {output}")
