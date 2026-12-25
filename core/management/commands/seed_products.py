"""Seed the sellable product catalog for Lexa from `core.services.products`.

Safe by default: creates what is missing by (agent, slug) and never overwrites
operator edits in the admin. `--force` rewrites the seeded fields (name,
spread, kind, questions, price, description, intake) and reactivates.
`pay_link` is never touched: payment links are created manually per product.
Never run on deploy; run it after `seed_agent` and `seed_deck`.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import Agent, Product, Spread
from core.services.products import PRODUCT_CATALOG


class Command(BaseCommand):
    help = "Siembra el catálogo de productos de Lexa; nunca sobrescribe sin --force."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Reescribe precio, nombre, descripción e intake de cada producto.",
        )

    def handle(self, *args, **options):
        agent = Agent.objects.filter(slug="lexa").first()
        if agent is None:
            raise CommandError("no existe el agente lexa; corre seed_agent primero")
        created = updated = 0
        with transaction.atomic():
            for entry in PRODUCT_CATALOG:
                spread = Spread.objects.filter(slug=entry["spread_slug"]).first()
                if spread is None:
                    raise CommandError(
                        f"falta la tirada {entry['spread_slug']}; "
                        "corre seed_deck primero"
                    )
                values = {
                    "name": entry["name"],
                    "kind": spread.kind,
                    "spread": spread,
                    "questions": spread.question_count(),
                    "price": entry["price"],
                    "description": entry["description"],
                    "intake": entry["intake"],
                }
                product = Product.objects.filter(
                    agent=agent, slug=entry["slug"]
                ).first()
                if product is None:
                    product = Product(agent=agent, slug=entry["slug"], **values)
                    product.full_clean()
                    product.save()
                    created += 1
                elif options["force"]:
                    for field, value in values.items():
                        setattr(product, field, value)
                    product.active = True
                    product.full_clean()
                    product.save()
                    updated += 1
        self.stdout.write(f"productos: {created} nuevos, {updated} actualizados")
