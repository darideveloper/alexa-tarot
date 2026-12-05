import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

DENY = re.compile(r"sk_(?:live|test)_|AKIA|BEGIN PRIVATE|xoxb-")
READER = re.compile(r'os\.(?:getenv|environ\.get)\(\s*["\']([A-Z_][A-Z0-9_]*)["\']')
SUBSCRIPT = re.compile(r'os\.environ\[\s*["\']([A-Z_][A-Z0-9_]*)["\']\s*\]')


class Command(BaseCommand):
    help = "Fail if settings env readers drift from .env.*.example (no real values)."

    def handle(self, *args, **opts):
        base = Path(__file__).resolve().parents[3]
        settings_src = (base / "project" / "settings.py").read_text()
        # ENV comes from .env (the selector), not from the per-environment files.
        # Parentheses matter: `-` binds tighter than `|`.
        code = (set(READER.findall(settings_src)) | set(SUBSCRIPT.findall(settings_src))) - {"ENV"}
        failures = []
        for example in (".env.dev.example", ".env.prod.example"):
            p = base / example
            if not p.exists():
                failures.append(f"missing {example}")
                continue
            keys = set()
            for line in p.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                keys.add(line.split("=")[0].strip())
            for k in sorted(code - keys):
                failures.append(f"{example}: missing {k}")
            for k in sorted(keys - code):
                failures.append(f"{example}: stale {k}")
            if DENY.search(p.read_text()):
                failures.append(f"{example}: denylist hit (real secret?)")
        if failures:
            raise CommandError("\n".join(failures))
        self.stdout.write("check_env OK")
