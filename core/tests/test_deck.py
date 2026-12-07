import random
import re
import tempfile
from io import StringIO
from pathlib import Path
from django.core.management import call_command
from django.test import TestCase
from core.constants import LEANS, RANKS, SUITS, TOTAL_CARDS
from core.management.commands import seed_deck
from core.models import (
    Agent,
    Conversation,
    DeckCard,
    Product,
    Reading,
    Spread,
    SpreadPosition,
)
from core.services import deck

class DeckModelTests(TestCase):
    def card(self, **overrides):
        data = {
            "slug": "qa-mayor-00",
            "name": "El Loco",
            "arcana": "mayor",
            "number": 0,
            "keywords": "comienzo, libertad",
            "reversed_keywords": "miedo",
            "meaning": "Un comienzo.",
            "reversed_meaning": "Un aviso.",
            "lean": "depende",
            "reversed_lean": "no",
        }
        data.update(overrides)
        return DeckCard(**data)

    def spread(self, slug="qa-consulta", kind="questions", **overrides):
        return Spread.objects.create(slug=slug, name=slug.title(), kind=kind, **overrides)

    def test_major_and_minor_are_coherent(self):
        self.card().full_clean()
        minor = self.card(
            slug="qa-copas-01", name="As de Copas", arcana="menor", number=None,
            suit="copas", rank="01",
        )
        minor.full_clean()

    def test_major_needs_a_number_and_no_suit_or_rank(self):
        from django.core.exceptions import ValidationError

        for overrides in (
            {"number": None},
            {"number": 22},
            {"suit": "copas"},
            {"rank": "01"},
            {"arcana": "otro"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**overrides).full_clean()

    def test_minor_needs_suit_and_rank_and_no_number(self):
        from django.core.exceptions import ValidationError

        minor = {
            "slug": "qa-copas-01", "name": "As de Copas", "arcana": "menor",
            "suit": "copas", "rank": "01", "number": None,
        }
        self.card(**minor).full_clean()
        for overrides in (
            {"number": 1},
            {"suit": ""},
            {"rank": "as"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**{**minor, **overrides}).full_clean()

    def test_lean_must_be_in_the_closed_set(self):
        from django.core.exceptions import ValidationError

        for overrides in ({"lean": "quizá"}, {"reversed_lean": ""}):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**overrides).full_clean()

    def test_empty_text_is_rejected(self):
        from django.core.exceptions import ValidationError

        for field in ("name", "meaning", "reversed_meaning"):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    self.card(**{field: "  "}).full_clean()

    def test_keywords_split_on_commas(self):
        card = self.card(keywords=" comienzo , libertad,, fe ", reversed_keywords="")
        self.assertEqual(card.keyword_list, ["comienzo", "libertad", "fe"])
        self.assertEqual(card.reversed_keyword_list, [])

    def test_dead_card_counts_are_gone(self):
        fields = {field.name for field in Product._meta.get_fields()}
        self.assertNotIn("cards_main", fields)
        self.assertNotIn("cards_other", fields)
        self.assertIn("spread", fields)

    def test_a_spread_without_positions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread(slug="qa-vacia")
        with self.assertRaises(ValidationError):
            spread.full_clean()

        Spread.objects.filter(pk=spread.pk).update(active=False)
        spread.refresh_from_db()
        spread.full_clean()

    def test_time_group_goes_before_the_questions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="respuesta", question_index=1)
        SpreadPosition.objects.create(spread=spread, order=2, label="pasado", question_index=0)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread, order=1).update(question_index=0)
        SpreadPosition.objects.filter(spread=spread, order=2).update(question_index=1)
        spread.full_clean()

    def test_spread_question_slots_are_contiguous(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="pasado", question_index=1)
        SpreadPosition.objects.create(spread=spread, order=2, label="respuesta", question_index=3)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread, order=2).update(question_index=2)
        spread.full_clean()

    def test_narrative_has_no_questions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread(slug="qa-amor", kind="narrative")
        SpreadPosition.objects.create(spread=spread, order=1, label="El vínculo", question_index=1)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread).update(question_index=0)
        spread.full_clean()

    def test_questions_spread_needs_slots(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="El vínculo", question_index=0)
        with self.assertRaises(ValidationError):
            spread.full_clean()

    def test_sample_is_one_position_in_slot_one(self):
        from django.core.exceptions import ValidationError

        Spread.objects.filter(is_sample=True).update(is_sample=False)
        sample = self.spread(slug="qa-muestra", is_sample=True)
        SpreadPosition.objects.create(spread=sample, order=1, label="la situación", question_index=1)
        sample.full_clean()

        SpreadPosition.objects.create(spread=sample, order=2, label="respuesta", question_index=1)
        with self.assertRaises(ValidationError):
            sample.full_clean()

    def test_sample_must_ask_questions(self):
        from django.core.exceptions import ValidationError

        sample = Spread(
            slug="qa-muestra", name="Muestra", kind="binary", is_sample=True
        )
        with self.assertRaises(ValidationError):
            sample.full_clean()

    def test_only_one_sample_spread(self):
        from django.db import IntegrityError, transaction

        self.assertEqual(Spread.objects.filter(is_sample=True).count(), 1)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Spread.objects.create(
                    slug="qa-otra", name="Otra", kind="questions", is_sample=True
                )

    def test_position_order_is_unique_per_spread(self):
        from django.db import IntegrityError, transaction

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="pasado", question_index=1)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                SpreadPosition.objects.create(
                    spread=spread, order=1, label="futuro", question_index=2
                )


class DeckTests(TestCase):
    """The fixture stays the canonical deck even after the DB takes over."""

    def test_rejects_a_malformed_card(self):
        card = {
            "name": "As de Copas",
            "arcana": "menor",
            "suit": "copas",
            "rank": "01",
            "keywords": ["amor"],
            "meaning": "",
            "lean": "si",
            "reversed_lean": "no",
            "reversed_keywords": ["bloqueo"],
            "reversed_meaning": "algo que no fluye",
            "other_meaning": "algo que llega",
            "other_reversed_meaning": "algo que se traba",
        }
        with self.assertRaises(seed_deck.SeedError):
            seed_deck.validate_card("copas-01", card)

    def test_majors_are_complete(self):
        data = seed_deck.load_fixture()
        majors = {
            card_id: card
            for card_id, card in data.items()
            if card.get("arcana") == "mayor"
        }
        self.assertEqual(len(majors), 22)
        self.assertEqual(
            sorted(card["number"] for card in majors.values()), list(range(22))
        )
        for card_id, card in majors.items():
            seed_deck.validate_card(card_id, card)

    def test_minors_are_14_per_suit(self):
        data = seed_deck.load_fixture()
        minors = {
            card_id: card
            for card_id, card in data.items()
            if card.get("arcana") == "menor"
        }
        self.assertEqual(len(minors), 56)
        for suit in SUITS:
            cards = {
                card_id: card
                for card_id, card in minors.items()
                if card.get("suit") == suit
            }
            self.assertEqual(len(cards), 14, suit)
            self.assertEqual(
                sorted(card["rank"] for card in cards.values()),
                sorted(RANKS),
            )
        for card_id, card in minors.items():
            seed_deck.validate_card(card_id, card)

    def test_lean_is_in_the_closed_set(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            self.assertIn(card["lean"], LEANS, card_id)
            self.assertIn(card["reversed_lean"], LEANS, card_id)

    def test_every_card_has_third_person(self):
        claims = ("siente", "piensa", "quiere", "esconde", "miente", "hará")
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("other_meaning", "other_reversed_meaning"):
                text = card[field].strip()
                self.assertTrue(text, f"{card_id} {field}")
                sentences = [
                    part for part in re.split(r"(?<=[.!?])\s+", text) if part
                ]
                self.assertIn(len(sentences), (2, 3), f"{card_id} {field}")
                for claim in claims:
                    self.assertIsNone(
                        re.search(rf"\b{claim}\b", text.lower()),
                        f"{card_id} {field}: {claim}",
                    )

    def test_no_text_asserts_third_party_intent(self):
        claims = (
            "te está ocultando",
            "no te están diciendo",
            "quién gana si",
            "no está diciendo toda la verdad",
            "usa la culpa para",
            "no está poniendo lo suyo",
            "cuidando de más",
            "usa para controlar",
            "mueve los hilos",
        )
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("meaning", "reversed_meaning"):
                text = card[field].lower()
                for claim in claims:
                    self.assertNotIn(claim, text, f"{card_id} {field}: {claim}")

    def test_keywords_are_three(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("keywords", "reversed_keywords"):
                self.assertEqual(len(card[field]), 3, f"{card_id} {field}")

    def test_sentence_count(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("meaning", "reversed_meaning"):
                sentences = [
                    part
                    for part in re.split(r"(?<=[.!?])\s+", card[field].strip())
                    if part
                ]
                self.assertIn(len(sentences), (2, 3), f"{card_id} {field}")

    def test_rejects_a_duplicated_card_id(self):
        text = seed_deck.FIXTURE_PATH.read_text(encoding="utf-8")
        duplicate = (
            ',\n  "mayor-00-loco": {"name": "Duplicado", "arcana": "mayor", '
            '"number": 0, "keywords": ["x"], "meaning": "x", '
            '"reversed_keywords": ["x"], "reversed_meaning": "x"}\n}\n'
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(text[:-2] + duplicate)
            name = handle.name
        self.addCleanup(Path(name).unlink)
        with self.assertRaises(seed_deck.SeedError):
            seed_deck.load_fixture(Path(name))


class DrawTests(TestCase):
    def test_each_spread_draws_unique_cards_with_positions_and_orientation(self):
        expected = {"muestra": 1, "sino": 3, "consulta": 6, "larga": 8, "amor": 6}
        catalog = deck.load()
        rng = random.Random(7)
        for slug, size in expected.items():
            with self.subTest(spread=slug):
                drawn = deck.draw(slug, rng)
                self.assertEqual(len(drawn), size)
                self.assertEqual(
                    [card["position"] for card in drawn], deck.positions(slug)
                )
                ids = [card["id"] for card in drawn]
                self.assertEqual(len(ids), len(set(ids)))
                for card in drawn:
                    self.assertIn(card["id"], catalog)
                    self.assertIsInstance(card["reversed"], bool)
        first = [card["reversed"] for card in deck.draw("larga", random.Random(7))]
        second = [card["reversed"] for card in deck.draw("larga", random.Random(7))]
        self.assertEqual(first, second)

    def test_draw_fills_one_question_slot(self):
        drawn = deck.draw_spread("consulta", 0, rng=random.Random(7))
        self.assertEqual(
            [card["position"] for card in drawn], ["pasado", "presente", "futuro"]
        )

        drawn = deck.draw_spread("consulta", 1, rng=random.Random(7))
        self.assertEqual([card["position"] for card in drawn], ["respuesta"])

        spread = Spread.objects.get(slug="consulta")
        drawn = deck.draw_spread(spread, 2, rng=random.Random(7))
        self.assertEqual([card["position"] for card in drawn], ["respuesta"])
        with self.assertRaises(deck.DeckError):
            deck.draw_spread(spread, 4, rng=random.Random(7))

    def test_narrative_spread_is_one_slot_with_six_positions(self):
        drawn = deck.draw_spread("amor", rng=random.Random(7))

        self.assertEqual(len(drawn), 6)
        self.assertEqual([card["position"] for card in drawn], deck.positions("amor"))
        self.assertEqual(deck.positions("amor", 0), deck.positions("amor"))

    def test_draw_accepts_a_position_list(self):
        drawn = deck.draw(["pasado", "presente", "futuro"], random.Random(7))
        self.assertEqual(
            [card["position"] for card in drawn], ["pasado", "presente", "futuro"]
        )
        self.assertEqual(len({card["id"] for card in drawn}), 3)
        with self.assertRaises(deck.DeckError):
            deck.draw(["pasado"] * (TOTAL_CARDS + 1), random.Random(7))

    def test_draw_excludes_used_cards(self):
        first = deck.draw(["pasado", "presente"], random.Random(7))
        used = {card["id"] for card in first}
        second = deck.draw(["pasado", "presente"], random.Random(7), exclude=used)
        self.assertFalse(used & {card["id"] for card in second})
        with self.assertRaises(deck.DeckError):
            deck.draw(["pasado"], random.Random(7), exclude=set(deck.load()))

    def test_inactive_cards_never_draw(self):
        DeckCard.objects.filter(slug="mayor-00-loco").update(active=False)

        self.assertNotIn("mayor-00-loco", deck.load())
        with self.assertRaises(deck.DeckError):
            deck.card("mayor-00-loco")
        drawn = deck.draw_spread("larga", rng=random.Random(7))
        self.assertNotIn("mayor-00-loco", {card["id"] for card in drawn})

    def test_a_stored_reading_citing_an_inactive_card_still_resolves(self):
        agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        conversation = Conversation.objects.create(
            agent=agent, phone="5215512345678"
        )
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "la situación",
                "reversed": False,
            }
        ]
        stored = Reading.objects.create(conversation=conversation, cards=cards)

        DeckCard.objects.filter(slug="mayor-00-loco").update(active=False)

        stored.refresh_from_db()
        self.assertEqual(stored.cards, cards)

    def test_unknown_or_inactive_spread_is_a_deck_error(self):
        with self.assertRaises(deck.DeckError):
            deck.positions("no-existe")
        with self.assertRaises(deck.DeckError):
            deck.draw("no-existe", random.Random(7))

        Spread.objects.filter(slug="sino").update(active=False)
        with self.assertRaises(deck.DeckError):
            deck.draw("sino", random.Random(7))

    def test_empty_deck_says_how_to_fix_it(self):
        DeckCard.objects.all().delete()

        with self.assertRaisesMessage(deck.DeckError, "seed_deck"):
            deck.load()


class CommandTests(TestCase):
    def test_deck_command_prints_a_card(self):
        out = StringIO()
        call_command("deck", card="mayor-00-loco", stdout=out)
        text = out.getvalue()
        self.assertIn("El Loco", text)
        self.assertIn("A favor", text)
        self.assertIn("Invertida", text)

    def test_deck_command_prints_the_tendency(self):
        out = StringIO()
        call_command("deck", card="mayor-00-loco", stdout=out)
        text = out.getvalue()
        self.assertIn("tendencia: depende", text)
        self.assertIn("La otra persona", text)

    def test_draw_command_is_deterministic_with_seed(self):
        first = StringIO()
        call_command("draw", shape="amor", seed=7, stdout=first)
        second = StringIO()
        call_command("draw", shape="amor", seed=7, stdout=second)
        self.assertEqual(first.getvalue(), second.getvalue())
        self.assertIn("Tú en la relación", first.getvalue())
        self.assertIn("Hacia dónde va", first.getvalue())
        self.assertIn("tendencia:", first.getvalue())


