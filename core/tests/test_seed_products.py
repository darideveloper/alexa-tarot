from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from core.models import Agent, Deck, Product, Spread
from core.services.products import PRODUCT_CATALOG


class SeedProductsTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
            deck=Deck.objects.get(slug="marsella"),
            slug="lexa",
            name="Lexa",
            persona_prompt="p",
            reading_prompt="r",
        )
        # The data migrations seed all five spreads, una-pregunta included.
        for slug in ("una-pregunta", "sino", "consulta", "larga", "amor"):
            self.assertTrue(Spread.objects.filter(slug=slug).exists(), slug)

    def test_seeds_the_whole_catalog(self):
        call_command("seed_products")

        self.assertEqual(Product.objects.filter(agent=self.agent).count(), 5)
        for entry in PRODUCT_CATALOG:
            product = Product.objects.get(agent=self.agent, slug=entry["slug"])
            self.assertEqual(product.name, entry["name"])
            self.assertEqual(product.price, Decimal(entry["price"]))
            self.assertEqual(product.description, entry["description"])
            self.assertEqual(product.intake, entry["intake"])
            self.assertEqual(product.spread.slug, entry["spread_slug"])
            self.assertEqual(product.kind, product.spread.kind)
            self.assertEqual(product.questions, product.spread.question_count())
            self.assertEqual(product.pay_link, "")
            self.assertTrue(product.active)

    def test_rerun_is_idempotent_and_keeps_operator_edits(self):
        call_command("seed_products")
        consulta = Product.objects.get(agent=self.agent, slug="consulta")
        consulta.price = Decimal("205")
        consulta.save(update_fields=["price"])

        call_command("seed_products")

        self.assertEqual(Product.objects.filter(agent=self.agent).count(), 5)
        consulta.refresh_from_db()
        self.assertEqual(consulta.price, Decimal("205"))

    def test_force_reseeds_the_catalog(self):
        call_command("seed_products")
        consulta = Product.objects.get(agent=self.agent, slug="consulta")
        consulta.price = Decimal("205")
        consulta.save(update_fields=["price"])

        call_command("seed_products", force=True)

        consulta.refresh_from_db()
        self.assertEqual(consulta.price, Decimal("195"))

    def test_missing_agent_is_an_error(self):
        self.agent.delete()
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("seed_products")

    def test_missing_spread_rolls_everything_back(self):
        Spread.objects.get(slug="amor").delete()

        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("seed_products")
        self.assertEqual(Product.objects.count(), 0)
