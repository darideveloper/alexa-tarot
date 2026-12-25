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
        self.assertEqual(reading_guard.check(bubbles, [CARD], "binary"), [])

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
            "tendencia_label": "Por eso, por ahora, la tendencia es no.",
            "verdict_phrase": "Yo veo en las cartas que la relación se inclina a un sí.",
            "disclaimer": "Esto solo leo cartas, no es consejo financiero.",
            "depende_de_ti": "La respuesta depende de ti y de tu criterio.",
            "instruction_echo": "Con las condiciones actuales, no es un destino fijo.",
            "colloquialism": "Hoy conviene arrancar a lo loco sin mirar.",
            "no_x_sino_y": "No se ve un mandato sino una invitación a moverte.",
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
        text = "La confusión se volvió refugio y callar."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertNotIn("deck_copy", codes(found))

    def test_seven_word_overlap_is_flagged_as_deck_copy(self):
        text = "La confusión se volvió refugio prefieres no saber."
        found = reading_guard.check([text], [CARD], "questions", catalog=CATALOG)
        self.assertIn("deck_copy", codes(found))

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
        found = reading_guard.check(["No por ahora."], [CARD], "binary")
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
        found = reading_guard.check([text], [CARD], "binary")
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

    def test_card_article_and_bare_name_are_flagged(self):
        seven = {**CARD, "name": "Siete de Copas", "reversed": False}
        bare = reading_guard.check(
            ["En Siete de Copas veo siete copas flotando."],
            [seven],
            "questions",
        )
        self.assertIn("gender", codes(bare))
        ace = {**CARD, "name": "As de Copas", "reversed": True}
        wrong = reading_guard.check(
            ["En la As de Copas invertido veo una copa al revés."],
            [ace],
            "questions",
        )
        self.assertIn("gender", codes(wrong))
        right = reading_guard.check(
            ["En el Siete de Copas veo siete copas flotando."],
            [seven],
            "questions",
        )
        self.assertNotIn("gender", codes(right))

    def test_tendencia_any_form_is_flagged(self):
        found = reading_guard.check(
            ["Lo que se mueve en tu tendencia es la duda de hoy."], [CARD], "questions"
        )
        self.assertIn("tendencia_label", codes(found))

    def test_assumed_ella_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["No lo veo claro en cuanto al cambio de ella desde aquí."],
            [CARD],
            "questions",
            question="¿Debería esperar a que mi pareja cambie?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_ella_with_antecedent_is_not_flagged(self):
        found = reading_guard.check(
            ["Ella llega con calma y sostiene la relación."],
            [CARD],
            "questions",
            question="¿Debería descansar hoy con mi esposita?",
        )
        self.assertNotIn("gender_assumption", codes(found))

    def test_assumed_el_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["Él llega tarde a sus propias decisiones."],
            [CARD],
            "questions",
            question="¿Me conviene mudarme este año?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_verdict_language_flagged_outside_binary(self):
        text = "Por ahora no se ve un sí claro ni uno rápido para tu trabajo."
        found = reading_guard.check([text], [CARD], "questions")
        self.assertIn("verdict_language", codes(found))
        found = reading_guard.check([text], [CARD], "narrative")
        self.assertIn("verdict_language", codes(found))

    def test_verdict_language_allowed_in_binary(self):
        text = "Por ahora no se ve un sí claro ni uno rápido para tu trabajo."
        found = reading_guard.check([text], [CARD], "binary")
        self.assertNotIn("verdict_language", codes(found))

    def test_se_inclina_hacia_is_flagged(self):
        found = reading_guard.check(
            ["Las cartas se inclinan hacia un dolor y un desengaño."],
            [CARD],
            "narrative",
        )
        self.assertIn("verdict_phrase", codes(found))

    def test_disclaimer_new_variant_is_flagged(self):
        found = reading_guard.check(
            ["Esto es una lectura de las cartas, no una recomendación financiera."],
            [CARD],
            "binary",
        )
        self.assertIn("disclaimer", codes(found))

    def test_atorada_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["Si esperar sería paciencia o quedarte atorada en lo mismo."],
            [CARD],
            "questions",
            question="¿Debería esperar a que mi pareja cambie?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_el_otro_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["Todo depende del cambio en el otro, no de ti."],
            [CARD],
            "questions",
            question="¿Cómo estará mi relación dentro de 5 años?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_visual_anchor_flags_unanchored_claims(self):
        found = reading_guard.check(
            ["En La Luna invertida veo un castillo de cristal con dragones volando sobre el mar de lava. Esto quiere decir que hay confusión."],
            [CARD],
            "questions",
            catalog=CATALOG,
        )
        self.assertIn("visual_anchor", codes(found))

    def test_visual_anchor_clean_description_passes(self):
        found = reading_guard.check(
            ["En La Luna invertida veo un cangrejo rojo que cuelga sobre el agua entre dos torres. Esto quiere decir que hay confusión."],
            [CARD],
            "questions",
            catalog=CATALOG,
        )
        self.assertNotIn("visual_anchor", codes(found))

    def test_verdict_integration_missing_is_flagged(self):
        found = reading_guard.check(
            ["La carta habla de paciencia y de mirar con calma antes de moverte."],
            [CARD],
            "binary",
            verdict="todavia_no",
        )
        self.assertIn("verdict_integration", codes(found))

    def test_verdict_integrated_passes(self):
        found = reading_guard.check(
            ["La carta habla de paciencia: la respuesta es todavía no, mejor esperar."],
            [CARD],
            "binary",
            verdict="todavia_no",
        )
        self.assertNotIn("verdict_integration", codes(found))

    def test_horizon_missing_is_flagged(self):
        cards = [{**CARD, "position": "Hacia dónde va"}]
        found = reading_guard.check(
            ["La situación se mueve hacia un cierre que deja espacio para renovarse."],
            cards,
            "narrative",
            question="¿Cómo estará mi relación dentro de 5 años?",
        )
        self.assertIn("horizon_missing", codes(found))

    def test_muletilla_budget_across_session(self):
        found = reading_guard.check(
            ["No lo veo claro todavía, pero hay una señal en la carta."],
            [CARD],
            "questions",
            history=["No lo veo claro desde aquí tampoco.", "No lo veo claro en este tramo."],
        )
        self.assertIn("session_repeat", codes(found))

    def test_disclaimer_carta_no_dice_is_flagged(self):
        found = reading_guard.check(
            ["La carta no me dice qué tan firme es esa prisa, solo que está presente."],
            [CARD],
            "questions",
        )
        self.assertIn("disclaimer", codes(found))

    def test_atorada_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["Si esperar sería paciencia o quedarte atorada en lo mismo."],
            [CARD],
            "narrative",
            question="¿Debería esperar a que mi pareja cambie?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_ella_for_the_figure_is_not_flagged(self):
        found = reading_guard.check(
            ["La figura yace con las manos juntas y tres espadas sobre ella."],
            [CARD],
            "questions",
            question="¿Debería esperar a que mi pareja cambie?",
        )
        self.assertNotIn("gender_assumption", codes(found))

    def test_session_repeat_is_flagged(self):
        found = reading_guard.check(
            ["Puede ser que falte decidir por dónde empezar el camino."],
            [CARD],
            "questions",
            history=["En el pasado falta decidir por dónde empezar el camino nuevo."],
        )
        self.assertIn("session_repeat", codes(found))

    def test_sanctioned_connector_overlap_is_not_repeat(self):
        found = reading_guard.check(
            ["Esto quiere decir que sí, con calma y paciencia."],
            [CARD],
            "questions",
            history=["Esto quiere decir que sí."],
        )
        self.assertNotIn("session_repeat", codes(found))

    def test_visual_invention_is_flagged(self):
        found = reading_guard.check(
            ["En el Rey de Bastos veo un rey entre ruido y tensión, con la vara firme. Esto quiere decir que manda."],
            [{**CARD, "name": "Rey de Bastos"}],
            "questions",
        )
        self.assertIn("visual_claim", codes(found))

    def test_plain_visual_description_is_not_flagged(self):
        found = reading_guard.check(
            ["En el Rey de Bastos veo un rey con una vara en la mano. Esto quiere decir que manda."],
            [{**CARD, "name": "Rey de Bastos"}],
            "questions",
        )
        self.assertNotIn("visual_claim", codes(found))

    def test_feminine_concordance_without_antecedent_is_flagged(self):
        found = reading_guard.check(
            ["Tu siguiente paso es no cargar sola con el tramo difícil."],
            [CARD],
            "questions",
            question="¿Cuál es mi siguiente paso?",
        )
        self.assertIn("gender_assumption", codes(found))

    def test_figure_bleed_is_flagged(self):
        found = reading_guard.check(
            ["De la otra persona veo a una mujer con la vista perdida que llega desconectada."],
            [{**CARD, "position": "La otra persona"}],
            "narrative",
            question="¿Cómo estará mi relación dentro de 5 años?",
        )
        self.assertIn("gender_assumption", codes(found))

