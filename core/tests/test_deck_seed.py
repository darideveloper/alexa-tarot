from io import StringIO
from django.core.management import call_command
from django.test import TestCase
from core.management.commands import seed_deck
from core.models import (
    Agent,
    Deck,
    DeckCard,
    Product,
    Reading,
    Spread,
    SpreadPosition,
)

class DeckSeedTests(TestCase):
    def seed(self, force=False):
        out = StringIO()
        call_command("seed_deck", force=force, stdout=out)
        return out.getvalue()

    def wipe(self):
        Spread.objects.all().delete()
        DeckCard.objects.all().delete()

    def test_seed_creates_the_deck_and_the_spreads(self):
        self.wipe()
        output = self.seed()

        self.assertIn("78", output)
        marsella = Deck.objects.get(slug="marsella")
        rws = Deck.objects.get(slug="rws")
        self.assertEqual(DeckCard.objects.filter(deck=marsella).count(), 78)
        self.assertEqual(DeckCard.objects.filter(deck=rws).count(), 78)
        self.assertEqual(
            DeckCard.objects.filter(deck=marsella, arcana="mayor").count(), 22
        )
        self.assertEqual(Spread.objects.count(), 5)
        self.assertEqual(Spread.objects.get(is_sample=True).slug, "muestra")

        layouts = {
            spread.slug: (
                spread.kind,
                [
                    (position.order, position.label, position.question_index)
                    for position in spread.positions.all()
                ],
            )
            for spread in Spread.objects.all()
        }
        self.assertEqual(
            {slug: (kind, len(positions)) for slug, (kind, positions) in layouts.items()},
            {
                "muestra": ("questions", 1),
                "sino": ("binary", 3),
                "consulta": ("questions", 6),
                "larga": ("questions", 8),
                "amor": ("narrative", 6),
            },
        )
        self.assertEqual(
            layouts["consulta"][1],
            [
                (1, "pasado", 0),
                (2, "presente", 0),
                (3, "futuro", 0),
                (4, "respuesta", 1),
                (5, "respuesta", 2),
                (6, "respuesta", 3),
            ],
        )
        self.assertEqual(
            layouts["muestra"][1], [(1, "la situación", 1)]
        )
        self.assertEqual(
            [slot for _, _, slot in layouts["amor"][1]], [0] * 6
        )
        for spread in Spread.objects.all():
            spread.full_clean()

    def test_seed_is_idempotent(self):
        output = self.seed()

        self.assertIn("marsella: 0 nuevas, 0 actualizadas", output)
        self.assertIn("rws: 0 nuevas, 0 actualizadas", output)
        self.assertIn("tiradas: 0 nuevas, 0 actualizadas", output)
        self.assertEqual(Spread.objects.count(), 5)
        self.assertEqual(SpreadPosition.objects.count(), 24)

    def test_seed_keeps_edited_content(self):
        DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").update(name="El Loco editado")

        output = self.seed()

        self.assertIn("marsella: 0 nuevas, 0 actualizadas", output)
        self.assertEqual(
            DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").name, "El Loco editado"
        )

    def test_force_overwrites_the_rows_and_the_layout(self):
        DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").update(
            name="Editado", active=False
        )
        spread = Spread.objects.get(slug="consulta")
        spread.positions.filter(order=1).update(label="ayer")

        output = self.seed(force=True)

        self.assertIn("marsella: 0 nuevas, 78 actualizadas", output)
        card = DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco")
        self.assertEqual(card.name, "El Loco")
        self.assertTrue(card.active)
        spread.refresh_from_db()
        self.assertEqual(spread.positions.count(), 6)
        self.assertEqual(spread.positions.get(order=1).label, "pasado")

    def test_seed_counts_match_the_fixture(self):
        fixture = seed_deck.load_fixture(seed_deck.fixture_path("deck.json"))
        marsella = Deck.objects.get(slug="marsella")

        self.assertEqual(len(fixture), 78)
        self.assertEqual(
            DeckCard.objects.filter(deck=marsella, slug__in=fixture).count(), 78
        )

    def test_seeded_spreads_match_the_plan(self):
        specs = {
            spread.slug: (
                spread.kind,
                spread.question_count(),
                [(position.label, position.question_index) for position in spread.positions.all()],
            )
            for spread in Spread.objects.all()
        }

        self.assertEqual(
            {slug: (kind, questions, len(positions)) for slug, (kind, questions, positions) in specs.items()},
            {
                "muestra": ("questions", 1, 1),
                "sino": ("binary", 3, 3),
                "consulta": ("questions", 3, 6),
                "larga": ("questions", 5, 8),
                "amor": ("narrative", 0, 6),
            },
        )
        self.assertEqual(
            [label for label, _ in specs["consulta"][2]],
            ["pasado", "presente", "futuro", "respuesta", "respuesta", "respuesta"],
        )
        self.assertEqual(
            [slot for _, slot in specs["consulta"][2]], [0, 0, 0, 1, 2, 3]
        )
        self.assertEqual(
            [slot for _, slot in specs["sino"][2]], [1, 2, 3]
        )
        self.assertEqual(
            [slot for _, slot in specs["amor"][2]], [0, 0, 0, 0, 0, 0]
        )


class DeckCommandsTests(TestCase):
    def test_check_deck_passes_on_the_seeded_database(self):
        out = StringIO()

        call_command("check_deck", stdout=out)

        text = out.getvalue()
        self.assertIn("78 cartas", text)
        self.assertIn("5 tiradas", text)

    def test_an_inactive_card_is_only_a_warning(self):
        DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").update(active=False)
        out = StringIO()

        call_command("check_deck", stdout=out)

        self.assertIn("77 cartas activas", out.getvalue())

    def test_a_missing_card_is_an_error(self):
        from django.core.management.base import CommandError

        DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").delete()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_an_incoherent_card_is_an_error(self):
        from django.core.management.base import CommandError

        DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").update(meaning="")
        err = StringIO()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=err)
        self.assertIn("mayor-00-loco", err.getvalue())

    def test_a_spread_without_positions_is_an_error(self):
        from django.core.management.base import CommandError

        Spread.objects.get(slug="consulta").positions.all().delete()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_a_missing_sample_is_an_error(self):
        from django.core.management.base import CommandError

        Spread.objects.filter(is_sample=True).update(is_sample=False)

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_an_active_product_without_a_spread_is_an_error(self):
        from django.core.management.base import CommandError

        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        Product.objects.create(
            agent=agent, slug="suelto", name="Suelto", questions=1, price="1"
        )
        err = StringIO()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=err)
        self.assertIn("suelto", err.getvalue())

    def test_reading_cards_help_text_names_the_orientation(self):
        help_text = Reading._meta.get_field("cards").help_text

        self.assertIn("reversed", help_text)

    def test_audit_of_rws_does_not_apply_marsella_labels(self):
        out = StringIO()

        call_command("check_deck", deck="rws", audit=True, stdout=out)

        text = out.getvalue()
        self.assertNotIn("LA MAISON DIEU", text)
        self.assertNotIn("variante asumida", text)
        self.assertIn(
            "auditoría rws: 78 cartas · 0 sin imagen · 0 variantes", text
        )

    def test_audit_of_marsella_still_reports_the_lequart_variant(self):
        out = StringIO()

        call_command("check_deck", deck="marsella", audit=True, stdout=out)

        text = out.getvalue()
        self.assertIn("variante asumida: mayor-16-torre", text)
        self.assertIn("LA MAISON DIEU", text)


