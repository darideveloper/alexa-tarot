import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

CARD = {
    "id": "mayor-18-luna",
    "name": "La Luna",
    "position": "respuesta",
    "reversed": True,
}

CLEAN = [
    "Veo en La Luna un cangrejo que sale del agua bajo la luna con rostro y que el dinero "
    "está tenso, sin el número completo a la vista. A mí me suena a que la deuda te pesa "
    "más cuando no la miras.",
    "Antes de firmar, hoy mismo, siéntate con calma con tu estado de cuenta y escribe sin "
    "juzgarte cuánto debes, cuánto entra y cuánto sale.",
    "Con ese número en la mano, la conversación cambia. Si quieres, después lo revisamos juntos. No por ahora.",
]


def case(reply):
    return [
        {
            "name": "Test",
            "steps": [
                {
                    "question": "¿Voy a poder pagar la deuda este año?",
                    "kind": "binary",
                    "cards": [CARD],
                    "reply": reply,
                }
            ],
        }
    ]


class ReadingEvalTests(TestCase):
    def _run(self, reply):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "eval.json"
            path.write_text(json.dumps(case(reply), ensure_ascii=False), encoding="utf-8")
            out = StringIO()
            call_command("reading_eval", fake=True, fixture=str(path), stdout=out)
        return out.getvalue()

    def test_fake_eval_reports_the_known_issues(self):
        text = self._run(
            {
                "veredicto": "quizá",
                "burbujas": [
                    "No es que no haya salida, es que hoy no la ves.",
                    "No firmes nada.",
                    "Si nada cambia, esto se queda igual.",
                ],
            }
        )
        for code in ("si_nada_cambia", "length"):
            with self.subTest(code=code):
                self.assertIn(code, text)
        self.assertNotIn("verdict", text)
        # The engine sanitizes these two before the guard sees the bubbles.
        self.assertNotIn("no_es_x_es_y", text)
        self.assertNotIn("professional_advice", text)

    def test_fake_eval_marks_a_clean_reading_as_ok(self):
        text = self._run({"veredicto": "no_por_ahora", "burbujas": CLEAN})
        self.assertIn("ok", text)
        self.assertNotIn("no_es_x_es_y", text)
