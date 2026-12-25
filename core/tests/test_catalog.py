from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from core.models import Agent, Deck, Product, Spread
from core.services.products import PRODUCT_CATALOG


class CatalogTests(TestCase):
    def test_every_price_ends_in_5(self):
        for entry in PRODUCT_CATALOG:
            self.assertEqual(
                Decimal(entry["price"]) % 10,
                5,
                f"{entry['slug']} price ends in 5",
            )

    def test_catalog_prices_are_the_official_ladder(self):
        self.assertEqual(
            [(e["slug"], Decimal(e["price"])) for e in PRODUCT_CATALOG],
            [
                ("una-pregunta", Decimal("45")),
                ("sino", Decimal("125")),
                ("consulta", Decimal("195")),
                ("larga", Decimal("295")),
                ("amor", Decimal("395")),
            ],
        )

    def test_each_entry_has_a_client_description_and_intake(self):
        for entry in PRODUCT_CATALOG:
            self.assertTrue(entry["description"].strip(), entry["slug"])
            self.assertTrue(entry["intake"], entry["slug"])

    def test_each_entry_points_at_its_spread(self):
        self.assertEqual(
            {e["spread_slug"] for e in PRODUCT_CATALOG},
            {"una-pregunta", "sino", "consulta", "larga", "amor"},
        )


class ProductPriceTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
            deck=Deck.objects.get(slug="marsella"),
            slug="tarota",
            name="Tarota",
            persona_prompt="p",
            reading_prompt="r",
        )
        self.consulta = Spread.objects.get(slug="consulta")

    def test_price_must_end_in_5(self):
        bad = Product(
            agent=self.agent,
            slug="consulta",
            name="Consulta",
            kind="questions",
            questions=3,
            spread=self.consulta,
            price="194",
        )
        with self.assertRaises(ValidationError) as caught:
            bad.full_clean()
        self.assertIn("price", caught.exception.message_dict)

    def test_price_ending_in_5_passes(self):
        Product(
            agent=self.agent,
            slug="consulta",
            name="Consulta",
            kind="questions",
            questions=3,
            spread=self.consulta,
            price="195",
        ).full_clean()
