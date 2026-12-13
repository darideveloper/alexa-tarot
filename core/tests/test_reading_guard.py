from django.test import TestCase

from core.services import reading_guard

CARD = {
    "id": "mayor-18-luna",
    "name": "La Luna",
    "position": "respuesta",
    "reversed": True,
}
CATALOG = {
    "mayor-18-luna": {
        "meaning": "No todo es lo que parece y tu miedo está ampliando las sombras.",
        "reversed_meaning": "La confusión se volvió refugio: prefieres no saber para no tener que decidir.",
        "other_meaning": "Llega con niebla: no todo se ve y las sombras crecen.",
        "other_reversed_meaning": "Llega con la niebla espesa: se refugia en no saber.",
        "image_description": "Un cangrejo rojo emerge de un estanque de líneas plateadas.",
        "image_description_reversed": "Un cangrejo rojo cuelga sobre el agua entre dos torres grises altas.",
    }
}


def codes(issues):
    return [issue.code for issue in issues]


class ReadingGuardTests(TestCase):
    def test_clean_output_has_no_issues(self):
        bubbles = [
            "Veo en La Luna que el dinero está tenso y que hoy no tienes el número completo. "
            "A mí me suena a que la deuda te pesa más cuando no la miras.",
            "Antes de firmar, hoy mismo, siéntate con calma con tu estado de cuenta y escribe sin "
            "juzgarte cuánto debes, cuánto entra y cuánto sale.",
            "Con ese número en la mano, la conversación cambia. Si quieres, después lo revisamos juntos.",
        ]
        self.assertEqual(reading_guard.check(bubbles, [CARD], "binary", "no_por_ahora"), [])

    def test_banned_phrases_are_flagged(self):
        samples = {
            "no_es_x_es_y": "No es que no haya salida, es que hoy no la ves.",
            "frase_sola": "La frase que se sostiene sola: pon tu límite.",
            "tension_label": "La tensión está en que quieres descansar.",
            "accion_label": "Acción: escribe el monto total.",
            "tendencia_disclaimer": "La carta marca tendencia, no sentencia.",
            "cierra": "Cierra: el cambio depende de ti.",
            "lo_que_tiene_que_ver": "Lo que tiene que ver con tu pregunta es la indecisión.",
            "ahora_lo_que": "Ahora lo que pierdes.",
            "vamos_con": "Vamos con tu matrimonio.",
            "si_nada_cambia": "Si nada cambia, esto se queda en pausa.",
        }
        for code, text in samples.items():
            with self.subTest(code=code):
                self.assertIn(code, codes(reading_guard.check([text], [CARD], "questions")))

    def test_deck_copy_is_flagged(self):
        text = "La confusión se volvió refugio prefieres no saber para no tener que decidir."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertIn("deck_copy", codes(found))

    def test_visual_description_copy_is_flagged(self):
        text = "Un cangrejo rojo cuelga sobre el agua entre dos torres grises altas enteras."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertIn("deck_copy", codes(found))

    def test_short_overlap_is_not_deck_copy(self):
        text = "La confusión se volvió refugio prefieres callar."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertNotIn("deck_copy", codes(found))

    def test_eight_word_overlap_is_not_deck_copy(self):
        text = "La confusión se volvió refugio prefieres no saber."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertNotIn("deck_copy", codes(found))

    def test_length_only_flags_outside_the_wide_band(self):
        found = reading_guard.check(["palabra " * 130], [CARD], "questions")
        self.assertNotIn("length", codes(found))
        found = reading_guard.check(["palabra " * 170], [CARD], "questions")
        self.assertIn("length", codes(found))
        found = reading_guard.check(["palabra " * 45], [CARD], "questions")
        self.assertIn("length", codes(found))

    def test_missing_position_is_flagged(self):
        cards = [
            {**CARD, "name": "El Seis de Bastos", "position": "Tú en la relación"},
            {**CARD, "name": "La Sota de Bastos", "position": "La otra persona"},
        ]
        found = reading_guard.check(
            ["El Seis de Bastos habla de un logro que no sientes tuyo."],
            cards,
            "narrative",
            catalog=CATALOG,
        )
        self.assertIn("coverage", codes(found))

    def test_length_is_flagged(self):
        found = reading_guard.check(["No por ahora."], [CARD], "binary", "no_por_ahora")
        self.assertIn("length", codes(found))

    def test_parenthetical_alias_is_covered(self):
        cards = [{**CARD, "name": "El Arcano sin Nombre (La Muerte)"}]
        found = reading_guard.check(
            ["El Arcano sin Nombre invertido habla de un cierre que quedó a medias."],
            cards,
            "questions",
        )
        self.assertNotIn("coverage", codes(found))

    def test_time_block_has_its_own_range(self):
        bubbles = ["palabra " * 57] * 3
        found = reading_guard.check(bubbles, [CARD], "questions")
        self.assertIn("length", codes(found))
        found = reading_guard.check(bubbles, [CARD], "questions", block="time")
        self.assertNotIn("length", codes(found))

    def test_professional_advice_is_flagged(self):
        text = "No firmes nada mientras sigas en esta bruma. La deuda no se ve."
        found = reading_guard.check([text], [CARD], "binary", "no_por_ahora")
        self.assertIn("professional_advice", codes(found))

    def test_third_party_feeling_is_flagged(self):
        text = "A mí me suena a que él ya siente esa presión sin saber nombrarla."
        found = reading_guard.check([text], [CARD], "questions")
        self.assertIn("third_party", codes(found))

    def test_denied_third_party_feeling_is_not_flagged(self):
        text = "La carta no me habla de lo que él siente, solo de cómo llega."
        found = reading_guard.check([text], [CARD], "questions")
        self.assertNotIn("third_party", codes(found))

    def test_third_party_inside_a_boundary_instruction_is_not_flagged(self):
        text = "Pregúntate qué quieres tú, sin pensar en lo que él quiere."
        found = reading_guard.check([text], [CARD], "questions")
        self.assertNotIn("third_party", codes(found))

    def test_card_gender_is_flagged(self):
        card = {**CARD, "name": "El Ocho de Copas"}
        found = reading_guard.check(
            ["La Ocho de Copas invertida me dice que quieres salir."],
            [card],
            "questions",
        )
        self.assertIn("gender", codes(found))
        issue = next(issue for issue in found if issue.code == "gender")
        self.assertIn("Ocho de Copas", issue.evidence)

    def test_invalid_verdict_is_flagged(self):
        found = reading_guard.check(
            ["No por ahora, la carta no da luz verde."],
            [CARD],
            "binary",
            "no_por_ayuda",
        )
        self.assertIn("verdict", codes(found))
