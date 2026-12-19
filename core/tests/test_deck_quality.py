import json
import re
from pathlib import Path

from django.test import TestCase

BATCH = {
    "mayor-00-loco",
    "mayor-01-bateleur",
    "mayor-02-papisa",
    "mayor-03-emperatriz",
    "mayor-04-emperador",
    "mayor-05-papa",
    "mayor-06-enamorado",
    "mayor-07-carro",
    "mayor-08-justicia",
    "mayor-09-ermitano",
    "mayor-10-rueda",
    "mayor-11-fuerza",
    "mayor-12-colgado",
    "mayor-13-muerte",
    "mayor-14-templanza",
    "mayor-15-diablo",
    "mayor-16-torre",
    "mayor-17-estrella",
    "mayor-18-luna",
    "mayor-19-sol",
    "mayor-20-juicio",
    "mayor-21-mundo",
    "copas-01",
    "copas-02",
    "copas-03",
    "copas-04",
    "copas-05",
    "copas-06",
    "copas-07",
    "copas-08",
    "copas-09",
    "copas-10",
    "copas-sota",
    "copas-caballo",
    "copas-reina",
    "copas-rey",
    "bastos-01",
    "bastos-02",
    "bastos-03",
    "bastos-04",
    "bastos-05",
    "bastos-06",
    "bastos-07",
    "bastos-08",
    "bastos-09",
    "bastos-10",
    "bastos-caballo",
    "bastos-reina",
    "bastos-rey",
    "bastos-sota",
    "oros-01",
    "oros-09",
    "oros-caballo",
    "espadas-01",
    "espadas-02",
    "espadas-03",
    "espadas-04",
    "espadas-05",
    "espadas-06",
    "espadas-07",
    "espadas-08",
    "espadas-09",
    "espadas-10",
    "espadas-sota",
    "espadas-caballo",
    "espadas-reina",
    "espadas-rey",
    "oros-02",
    "oros-03",
    "oros-04",
    "oros-05",
    "oros-06",
    "oros-07",
    "oros-08",
    "oros-10",
    "oros-sota",
    "oros-reina",
    "oros-rey",
}

FIELDS = ("meaning", "reversed_meaning", "other_meaning", "other_reversed_meaning")
ACTION = re.compile(
    r"\b(escribe|aparta|pide|elige|haz|habla|revisa|pregunta|busca|recupera|date|muestra|deja|comparte|"
    r"cuida|pon|sostén|anota|prueba|escucha|celebra|suaviza|reparte|suelta|di|dale|ordena|reconoce|"
    r"acepta|toma|reduce|espera|nombra|baja|da|cierra|decide|quita|termina|piensa|delega|renegocia)\b",
    re.I,
)
TEMPLATE = re.compile(r"\bno es\b[^.!?]{0,80}\bes\b", re.I)
INNER_STATE = re.compile(
    r"\b(siente|piensa|teme|quiere|esconde|se refugia|se aferra|necesita|busca|idealiza|"
    r"fantas[ií]a|desinter[eé]s|saciedad|le llega|sabe lo que vale|espera que|conf[ií]a|"
    r"desea|cree)\b",
    re.I,
)


class DeckQualityTests(TestCase):
    def setUp(self):
        self.cards = json.loads(Path("data/deck.json").read_text(encoding="utf-8"))

    def test_batch_has_no_no_es_x_es_y_template(self):
        for slug in BATCH:
            for field in FIELDS:
                text = self.cards[slug][field]
                self.assertNotRegex(text, TEMPLATE, f"{slug}.{field}: «no es X, es Y»")

    def test_other_fields_do_not_assert_inner_states(self):
        for slug in BATCH:
            for field in ("other_meaning", "other_reversed_meaning"):
                text = self.cards[slug][field]
                self.assertNotRegex(text, INNER_STATE, f"{slug}.{field}: estado interno")

    def test_meaning_and_reversed_end_with_an_action(self):
        for slug in BATCH:
            for field in ("meaning", "reversed_meaning"):
                text = self.cards[slug][field].strip()
                last = re.split(r"[.!?]\s+", text)[-1]
                self.assertRegex(last, ACTION, f"{slug}.{field}: cierre sin acción")

    def test_visual_descriptions_present_and_bounded(self):
        for slug, card in self.cards.items():
            for field in ("image_description", "image_description_reversed"):
                text = card.get(field, "")
                words = len(text.split())
                self.assertGreaterEqual(words, 10, f"{slug}.{field}")
                self.assertLessEqual(words, 60, f"{slug}.{field}")

    def test_fields_are_within_the_budget(self):
        for slug in BATCH:
            for field in FIELDS:
                words = len(self.cards[slug][field].split())
                self.assertGreaterEqual(words, 15, f"{slug}.{field}")
                self.assertLessEqual(words, 50, f"{slug}.{field}")


class RwsQualityTests(TestCase):
    """The RWS deck keeps its own contract: classic meanings, no forced action."""

    def setUp(self):
        self.cards = json.loads(
            Path("data/deck-rws.json").read_text(encoding="utf-8")
        )

    def test_the_deck_is_complete(self):
        self.assertEqual(len(self.cards), 78)
        majors = [card for card in self.cards.values() if card["arcana"] == "mayor"]
        self.assertEqual(len(majors), 22)
        self.assertEqual({card["number"] for card in majors}, set(range(22)))
        for suit in ("bastos", "copas", "espadas", "oros"):
            cards = [
                card
                for card in self.cards.values()
                if card.get("suit") == suit
            ]
            self.assertEqual(len(cards), 14, suit)

    def test_meanings_stay_within_the_budget(self):
        for slug, card in self.cards.items():
            for field in ("meaning", "reversed_meaning"):
                words = len(card[field].split())
                self.assertGreaterEqual(words, 20, f"{slug}.{field}")
                self.assertLessEqual(words, 60, f"{slug}.{field}")

    def test_no_no_es_x_es_y_template(self):
        for slug, card in self.cards.items():
            for field in ("meaning", "reversed_meaning"):
                self.assertNotRegex(
                    card[field], TEMPLATE, f"{slug}.{field}: «no es X, es Y»"
                )

    def test_other_fields_do_not_assert_inner_states(self):
        for slug, card in self.cards.items():
            for field in ("other_meaning", "other_reversed_meaning"):
                self.assertNotRegex(
                    card[field], INNER_STATE, f"{slug}.{field}: estado interno"
                )

    def test_keywords_and_leans_are_closed(self):
        from core.constants import LEANS

        for slug, card in self.cards.items():
            self.assertEqual(len(card["keywords"]), 3, f"{slug}.keywords")
            self.assertEqual(
                len(card["reversed_keywords"]), 3, f"{slug}.reversed_keywords"
            )
            self.assertIn(card["lean"], LEANS, f"{slug}.lean")
            self.assertIn(card["reversed_lean"], LEANS, f"{slug}.reversed_lean")

    def test_visual_descriptions_present_and_bounded(self):
        for slug, card in self.cards.items():
            for field in ("image_description", "image_description_reversed"):
                words = len(card.get(field, "").split())
                self.assertGreaterEqual(words, 10, f"{slug}.{field}")
                self.assertLessEqual(words, 60, f"{slug}.{field}")
