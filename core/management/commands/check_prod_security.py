from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

BAD_HOSTS = {"*", ""}
DEV_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}
PLACEHOLDER_PREFIXES = ("change-me", "django-insecure-", "dev-")


class Command(BaseCommand):
    help = "Fail when production settings are dev-unsafe. Run it inside the container."

    def handle(self, *args, **opts):
        failures, warnings = [], []
        if settings.DEBUG:
            failures.append("DEBUG is True in production")

        key = settings.SECRET_KEY or ""
        if len(key) < 50:
            failures.append("SECRET_KEY is missing or shorter than 50 chars")
        if key.lower().startswith(PLACEHOLDER_PREFIXES):
            failures.append("SECRET_KEY is still the placeholder value")

        hosts = settings.ALLOWED_HOSTS
        if not hosts:
            failures.append("ALLOWED_HOSTS is empty")
        if BAD_HOSTS.intersection(hosts):
            failures.append(f"ALLOWED_HOSTS contains a wildcard/empty entry: {hosts}")
        warnings += [f"ALLOWED_HOSTS dev entry: {h}" for h in hosts if h in DEV_HOSTS]

        if not settings.GOWA_BASE_URL:
            failures.append("GOWA_BASE_URL is empty: the bot would never send")
        if not settings.GOWA_WEBHOOK_SECRET:
            failures.append("GOWA_WEBHOOK_SECRET is empty: every webhook is rejected")

        for name in ("CSRF_TRUSTED_ORIGINS", "CORS_ALLOWED_ORIGINS"):
            for origin in getattr(settings, name, []):
                if not origin.startswith("https://"):
                    failures.append(f"{name} has a non-https origin: {origin}")

        for warning in warnings:
            self.stderr.write(f"WARN: {warning}")
        if failures:
            raise CommandError("\n".join(failures))
        self.stdout.write("check_prod_security OK")
