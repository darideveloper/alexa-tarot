from pathlib import Path
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from core.constants import TOTAL_CARDS
from core.models import (
    Agent,
    Conversation,
    Deck,
    DeckCard,
    Reading,
    Spread,
)
from core.services import reading

class DeckAdminTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_superuser(
            "admin", "admin@example.com", "test-pass-123"
        )
        self.client.force_login(get_user_model().objects.get(username="admin"))

    def test_cards_and_spreads_are_in_the_sidebar(self):
        from django.contrib import admin

        html = self.client.get("/admin/").content.decode()
        for text in ("Mazo", "Cartas", "Tiradas"):
            self.assertIn(text, html)
        for model in (DeckCard, Spread):
            self.assertIn(model, admin.site._registry)
            label = f"{model._meta.app_label}_{model._meta.model_name}"
            self.assertEqual(
                self.client.get(reverse(f"admin:{label}_changelist")).status_code, 200
            )
            self.assertEqual(
                self.client.get(reverse(f"admin:{label}_add")).status_code, 200
            )

    def test_card_changelist_lists_the_seeded_deck(self):
        response = self.client.get(reverse("admin:core_deckcard_changelist"))

        self.assertContains(response, "El Loco")
        self.assertContains(response, "Arcano mayor")

    def test_delete_is_disabled(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        self.assertFalse(admin.site._registry[DeckCard].has_delete_permission(request))
        self.assertFalse(admin.site._registry[Spread].has_delete_permission(request))

    def test_slug_is_readonly_only_on_change(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[DeckCard]
        card = DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco")
        self.assertNotIn("slug", model_admin.get_readonly_fields(request))
        self.assertEqual(
            model_admin.get_readonly_fields(request, card),
            ("deck", "slug", "image_preview"),
        )

        html = self.client.get(
            reverse("admin:core_deckcard_change", args=[card.pk])
        ).content.decode()
        self.assertNotIn('name="slug"', html)

    def test_spread_slug_is_readonly_only_on_change(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[Spread]
        spread = Spread.objects.get(slug="sino")
        self.assertNotIn("slug", model_admin.get_readonly_fields(request))
        self.assertEqual(
            model_admin.get_readonly_fields(request, spread),
            ("slug", "layout_preview", "last_reading_preview"),
        )

        html = self.client.get(
            reverse("admin:core_spread_change", args=[spread.pk])
        ).content.decode()
        self.assertNotIn('name="slug"', html)

    def test_card_actions_toggle_active(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[DeckCard]
        cards = DeckCard.objects.filter(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco")

        model_admin.deactivate(request, cards)
        self.assertFalse(DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").active)
        model_admin.reactivate(request, cards)
        self.assertTrue(DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco").active)

    def test_spread_list_shows_the_position_count(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[Spread]
        queryset = model_admin.get_queryset(request)
        spread = queryset.get(slug="consulta")

        self.assertEqual(model_admin.position_count(spread), 6)

    def post_spread(self, positions, **overrides):
        data = {
            "slug": "qa-tirada",
            "name": "QA",
            "kind": "questions",
            "description": "",
            "active": "on",
            "positions-TOTAL_FORMS": str(len(positions)),
            "positions-INITIAL_FORMS": "0",
            "positions-MIN_NUM_FORMS": "0",
            "positions-MAX_NUM_FORMS": "1000",
            "_save": "",
        }
        for index, (label, question_index) in enumerate(positions):
            data[f"positions-{index}-order"] = str(index + 1)
            data[f"positions-{index}-label"] = label
            data[f"positions-{index}-question_index"] = str(question_index)
        data.update(overrides)
        return self.client.post(reverse("admin:core_spread_add"), data)

    def test_inline_saves_the_positions(self):
        response = self.post_spread([("pasado", 1), ("respuesta", 2)])

        self.assertEqual(response.status_code, 302)
        spread = Spread.objects.get(slug="qa-tirada")
        self.assertEqual(
            list(spread.positions.values_list("order", "label", "question_index")),
            [(1, "pasado", 1), (2, "respuesta", 2)],
        )

    def test_inline_saves_a_time_group_before_the_questions(self):
        response = self.post_spread([("pasado", 0), ("respuesta", 1)])

        self.assertEqual(response.status_code, 302)
        spread = Spread.objects.get(slug="qa-tirada")
        self.assertEqual(
            list(spread.positions.values_list("order", "label", "question_index")),
            [(1, "pasado", 0), (2, "respuesta", 1)],
        )

    def test_inline_refuses_a_time_group_after_a_question(self):
        response = self.post_spread([("respuesta", 1), ("pasado", 0)])

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "van antes de la pregunta 1")

    def test_inline_refuses_a_narrative_with_a_question_slot(self):
        response = self.post_spread([("El vínculo", 1)], kind="narrative")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "Una tirada narrativa no tiene preguntas")

    def test_inline_refuses_an_empty_active_spread(self):
        response = self.post_spread([])

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "al menos una posición")


class CardImageTests(TestCase):
    CARDS = Path(__file__).resolve().parents[2] / "static" / "cards"

    def test_every_active_card_has_an_image(self):
        for deck in Deck.objects.all():
            active = list(DeckCard.objects.filter(deck=deck, active=True))
            self.assertEqual(len(active), TOTAL_CARDS, deck.slug)
            for card in active:
                path = self.CARDS / deck.slug / f"{card.slug}.webp"
                self.assertTrue(path.exists(), f"{deck.slug}/{card.slug}")
                self.assertGreater(path.stat().st_size, 0, card.slug)
                header = path.read_bytes()[:12]
                self.assertEqual(header[:4], b"RIFF", card.slug)
                self.assertEqual(header[8:12], b"WEBP", card.slug)

    def test_each_deck_has_exactly_its_active_cards(self):
        for deck in Deck.objects.all():
            files = {path.stem for path in (self.CARDS / deck.slug).glob("*.webp")}
            expected = set(
                DeckCard.objects.filter(deck=deck, active=True).values_list(
                    "slug", flat=True
                )
            )
            self.assertEqual(files, expected, deck.slug)

    def test_sources_name_the_license(self):
        marsella = (self.CARDS / "marsella" / "SOURCES.md").read_text(encoding="utf-8")
        for needle in ("Lequart", "1890", "Public domain", "Wikimedia Commons"):
            self.assertIn(needle, marsella)
        rws = (self.CARDS / "rws" / "SOURCES.md").read_text(encoding="utf-8")
        for needle in ("Rider-Waite-Smith", "1909", "Public domain"):
            self.assertIn(needle, rws)


class CardPreviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "preview", "preview@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.card = DeckCard.objects.get(deck=Deck.objects.get(slug="marsella"), slug="mayor-00-loco")
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="preview-agent",
            name="Preview",
            persona_prompt="p",
            reading_prompt="r",
        )
        self.conversation = Conversation.objects.create(
            agent=agent, phone="5215512345678"
        )
        self.reading = Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            conversation=self.conversation,
            cards=[
                {
                    "id": "mayor-00-loco",
                    "name": "El Loco",
                    "position": "la situación",
                    "reversed": True,
                }
            ],
            bubbles=["ok"],
        )

    def test_deckcard_list_shows_the_thumbnail(self):
        response = self.client.get(reverse("admin:core_deckcard_changelist"))
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_deckcard_change_shows_the_preview(self):
        response = self.client.get(
            reverse("admin:core_deckcard_change", args=[self.card.pk])
        )
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_reading_change_shows_the_drawn_cards(self):
        response = self.client.get(
            reverse("admin:core_reading_change", args=[self.reading.pk])
        )
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")
        self.assertContains(response, "invertida")

    def test_reading_from_the_rws_deck_shows_its_own_images(self):
        reading = Reading.objects.create(
            deck=Deck.objects.get(slug="rws"),
            conversation=self.conversation,
            cards=[
                {
                    "id": "mayor-00-loco",
                    "name": "El Loco",
                    "position": "la situación",
                    "reversed": False,
                }
            ],
            bubbles=["ok"],
        )
        response = self.client.get(
            reverse("admin:core_reading_change", args=[reading.pk])
        )

        self.assertContains(response, "/static/cards/rws/mayor-00-loco.webp")

    def test_an_rws_card_thumbnail_uses_its_deck_folder(self):
        rws_card = DeckCard.objects.get(
            deck=Deck.objects.get(slug="rws"), slug="mayor-00-loco"
        )
        response = self.client.get(
            reverse("admin:core_deckcard_change", args=[rws_card.pk])
        )

        self.assertContains(response, "/static/cards/rws/mayor-00-loco.webp")

    def test_conversation_inline_shows_the_drawn_cards(self):
        response = self.client.get(
            reverse("admin:core_conversation_change", args=[self.conversation.pk])
        )
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_reading_without_cards_shows_a_dash(self):
        reading = Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            conversation=self.conversation, cards=[], bubbles=[]
        )
        response = self.client.get(
            reverse("admin:core_reading_change", args=[reading.pk])
        )
        self.assertContains(response, "—")


class SpreadPositionAdminTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "positions", "positions@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.spread = Spread.objects.get(slug="una-pregunta")

    def test_positions_are_in_the_sidebar(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(
            response, reverse("admin:core_spreadposition_changelist")
        )

    def test_positions_list_links_to_the_spread(self):
        response = self.client.get(
            reverse("admin:core_spreadposition_changelist")
        )
        self.assertContains(response, "la situación")
        self.assertContains(
            response,
            reverse("admin:core_spread_change", args=[self.spread.pk]),
        )

    def test_positions_list_is_read_only(self):
        response = self.client.get(
            reverse("admin:core_spreadposition_changelist")
        )
        self.assertNotContains(
            response, reverse("admin:core_spreadposition_add")
        )

    def test_spread_change_shows_the_layout(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Layout")
        self.assertContains(response, "Posiciones")
        self.assertContains(response, "la situación")

    def test_inline_is_editable(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "positions-0-label")

    def test_spread_change_shows_the_last_reading_cards(self):
        Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            spread=self.spread,
            question="¿Me quiere?",
            cards=[
                {
                    "id": "mayor-00-loco",
                    "name": "El Loco",
                    "position": "la situación",
                    "reversed": False,
                }
            ],
            bubbles=["ok"],
        )
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Última lectura")
        self.assertContains(response, "¿Me quiere?")
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_spread_change_without_readings_says_so(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Sin lecturas todavía.")

    def test_spread_list_shows_the_last_reading_cards(self):
        Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            spread=self.spread,
            cards=[{"id": "mayor-00-loco", "name": "El Loco", "position": "la situación"}],
            bubbles=["ok"],
        )
        response = self.client.get(reverse("admin:core_spread_changelist"))
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_reading_list_shows_the_cards(self):
        Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            spread=self.spread,
            cards=[{"id": "mayor-00-loco", "name": "El Loco", "position": "la situación"}],
            bubbles=["ok"],
        )
        response = self.client.get(reverse("admin:core_reading_changelist"))
        self.assertContains(response, "/static/cards/marsella/mayor-00-loco.webp")

    def test_inlines_use_unfold(self):
        from unfold.admin import StackedInline, TabularInline

        from core.admin import PromptVersionInline, ReadingInline, SpreadPositionInline

        self.assertTrue(issubclass(SpreadPositionInline, TabularInline))
        self.assertTrue(issubclass(ReadingInline, TabularInline))
        self.assertTrue(issubclass(PromptVersionInline, StackedInline))


