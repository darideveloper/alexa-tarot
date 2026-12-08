"""Apply a prompt pack to the database with a dry-run, validation and versions."""

import json
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.models import Prompt
from core.services import prompts

DEFAULT_PATH = Path("core/fixtures/prompts.json")
FIELDS = ("name", "kind", "text", "description", "active")


def _short(value):
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


class Command(BaseCommand):
    help = "Sincroniza un pack de prompts; sin --apply solo muestra el diff."

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            nargs="?",
            default=str(DEFAULT_PATH),
            help="Pack a aplicar; por defecto core/fixtures/prompts.json.",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Escribe los cambios; sin esta bandera es dry-run.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Solo muestra el diff (comportamiento por defecto).",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.is_absolute():
            path = Path(settings.BASE_DIR) / path
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CommandError(f"No existe el pack: {path}")
        except json.JSONDecodeError as exc:
            raise CommandError(f"JSON inválido: {exc}")
        if not isinstance(entries, list):
            raise CommandError("El pack debe ser una lista de prompts.")

        changes = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise CommandError("Cada prompt debe ser un objeto.")
            key = entry.get("key")
            rule = prompts.PROMPT_RULES.get(key)
            if rule is None:
                raise CommandError(f"Clave desconocida: {key!r}.")
            kind = entry.get("kind", rule.kind)
            if kind != rule.kind:
                raise CommandError(f"{key}: el tipo debe ser {rule.kind!r}.")

            current = Prompt.objects.filter(key=key).first()
            values = {
                "name": entry.get("name")
                or (current.name if current else rule.name),
                "kind": rule.kind,
                "text": entry.get("text")
                or (current.text if current else ""),
                "description": entry.get(
                    "description", current.description if current else ""
                ),
                "active": entry.get(
                    "active", current.active if current else True
                ),
            }
            if current is None:
                target = Prompt(key=key, **values)
                diff = None
            else:
                target = current
                diff = {
                    field: (getattr(current, field), value)
                    for field, value in values.items()
                    if getattr(current, field) != value
                }
                for field, value in values.items():
                    setattr(target, field, value)
            try:
                target.full_clean()
            except ValidationError as exc:
                raise CommandError(f"{key}: {exc}")

            if diff is None:
                changes.append(("crear", key, target, None))
            elif diff:
                changes.append(("actualizar", key, target, diff))

        if not changes:
            self.stdout.write("Sin cambios.")
            return

        for action, key, target, diff in changes:
            if action == "crear":
                self.stdout.write(f"crear {key}")
            else:
                self.stdout.write(f"actualizar {key}")
                for field, (old, new) in diff.items():
                    self.stdout.write(f"  {field}: {_short(old)} -> {_short(new)}")

        if not options["apply"]:
            self.stdout.write("Dry-run: no se escribió nada. Usa --apply.")
            return

        for action, key, target, diff in changes:
            if action == "crear":
                target.save()
                self.stdout.write(f"creado {key}")
            else:
                current = Prompt.objects.get(key=key)
                for field in FIELDS:
                    setattr(current, field, getattr(target, field))
                current.full_clean()
                current.save()
                self.stdout.write(f"actualizado {key}")
