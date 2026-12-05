from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

BAD_HOSTS = {"*", ""}
DEV_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


class Command(BaseCommand):
    help = "Fail when production settings are dev-unsafe. Run it inside the container."

    def handle(self, *args, **opts):
        failures, warnings = [], []
        if settings.DEBUG:
            failures.append("DEBUG is True in production")
        if len(settings.SECRET_KEY or "") < 50:
            failures.append("SECRET_KEY is missing or shorter than 50 chars")

        hosts = settings.ALLOWED_HOSTS
        if BAD_HOSTS.intersection(hosts):
            failures.append(f"ALLOWED_HOSTS contains a wildcard/empty entry: {hosts}")
        warnings += [f"ALLOWED_HOSTS dev entry: {h}" for h in hosts if h in DEV_HOSTS]

        for name in ("CSRF_TRUSTED_ORIGINS", "CORS_ALLOWED_ORIGINS"):
            for origin in getattr(settings, name, []):
                if not origin.startswith("https://"):
                    failures.append(f"{name} has a non-https origin: {origin}")

        for warning in warnings:
            self.stderr.write(f"WARN: {warning}")
        if failures:
            raise CommandError("\n".join(failures))
        self.stdout.write("check_prod_security OK")
