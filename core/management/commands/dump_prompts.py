"""Export the prompts table to a portable JSON pack for review and sync."""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core.models import Prompt

DEFAULT_PATH = Path("core/fixtures/prompts.json")


class Command(BaseCommand):
    help = "Exporta los prompts a core/fixtures/prompts.json."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default=str(DEFAULT_PATH),
            help="Ruta del pack; por defecto core/fixtures/prompts.json.",
        )

    def handle(self, *args, **options):
        path = Path(options["output"])
        if not path.is_absolute():
            path = Path(settings.BASE_DIR) / path
        rows = [
            {
                "key": prompt.key,
                "name": prompt.name,
                "kind": prompt.kind,
                "text": prompt.text,
                "description": prompt.description,
                "active": prompt.active,
            }
            for prompt in Prompt.objects.order_by("key")
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        self.stdout.write(f"{len(rows)} prompts exportados a {path}")
