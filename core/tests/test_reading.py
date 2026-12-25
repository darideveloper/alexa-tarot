import json
import random
import re
from io import StringIO
from unittest.mock import Mock, patch
import requests
from django.core.management import call_command
from django.test import TestCase, override_settings
from core.models import Agent, Prompt
from core.models import Deck
from core.services import deck, llm, prompts, reading, reading_guard

def _ct(message):
    content = message["content"]
    if isinstance(content, str):
        return content
    return "\n".join(
        part.get("text", "") for part in content if part.get("type") == "text"
    )


class LlmClientTests(TestCase):
    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_retries_then_raises_llm_error(self):
        with (
            patch(
                "core.services.llm.requests.post",
                side_effect=requests.RequestException("boom"),
            ) as post,
            patch("core.services.llm.time.sleep") as sleep,
        ):
            with self.assertRaises(llm.LlmError):
                llm.complete([{"role": "user", "content": "hola"}])
        self.assertEqual(post.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_reasoning_flag_is_sent(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        with patch("core.services.llm.requests.post", return_value=response) as post:
            llm.complete([{"role": "user", "content": "hola"}], reasoning=True)
            self.assertIs(post.call_args.kwargs["json"]["reasoning"]["enabled"], True)
            llm.complete([{"role": "user", "content": "hola"}], reasoning=False)
            self.assertIs(post.call_args.kwargs["json"]["reasoning"]["enabled"], False)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_empty_content_retries_then_raises(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": None}}]}
        with (
            patch("core.services.llm.requests.post", return_value=response) as post,
            patch("core.services.llm.time.sleep") as sleep,
        ):
            with self.assertRaises(llm.LlmError):
                llm.complete([{"role": "user", "content": "hola"}])
        self.assertEqual(post.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_timeout_and_output_cap(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        with patch("core.services.llm.requests.post", return_value=response) as post:
            text = llm.complete([{"role": "user", "content": "hola"}], max_tokens=99_999)
        self.assertEqual(text, "ok")
        self.assertEqual(post.call_args.kwargs["timeout"], llm.TIMEOUT)
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], llm.MAX_OUTPUT_TOKENS)


class DeckCatalogMixin:
    """Hand the reading tests the Marsella catalog without repeating it."""

    def marsella(self):
        if not hasattr(self, "_catalog_cache"):
            self._catalog_cache = deck.load(Deck.objects.get(slug="marsella"))
        return self._catalog_cache

    def read(self, question, cards, *args, **kwargs):
        if cards:
            kwargs.setdefault("catalog", self.marsella())
        return reading.read(question, cards, *args, **kwargs)


class ReadingCoreTests(DeckCatalogMixin, TestCase):
    PROMPT = "eres tarotista"

    def cards(self, reversed=False):
        return [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "la situación",
                "reversed": reversed,
            }
        ]

    def test_every_guard_code_is_retried(self):
        banned = {code for code, _, _ in reading_guard.BANNED}
        structural = {
            "deck_copy",
            "coverage",
            "length",
            "bubbles",
            "professional_advice",
            "third_party",
            "gender",
            "gender_assumption",
            "disclaimer",
            "session_repeat",
            "visual_claim",
        }
        self.assertTrue(banned <= reading.RETRY_CODES)
        self.assertTrue(structural <= reading.RETRY_CODES)

    def test_three_kinds(self):
        for kind in ("questions", "binary", "narrative"):
            verdict = '"veredicto": "si", ' if kind == "binary" else ""
            reply = f'{{{verdict}"burbujas": ["una", "dos"]}}'
            got = self.read(
                "¿qué hago?",
                self.cards(),
                kind,
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["una", "dos"])
            self.assertEqual(bool(got.verdict), kind == "binary")

    def test_no_es_formula_is_split(self):
        got = self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: (
                '{"burbujas": ["No es que no haya amor, es que el lugar ya no te da '
                'orgullo."]}'
            ),
            retry=False,
        )
        self.assertEqual(
            got.bubbles,
            ["No es que no haya amor. Es que el lugar ya no te da orgullo."],
        )

    def test_read_drops_professional_advice(self):
        got = self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: (
                '{"burbujas": ["Veo luz en la carta. No firmes nada hasta leerlo. '
                'Esta semana, siéntate con tu hermano."]}'
            ),
            retry=False,
        )
        self.assertEqual(
            got.bubbles, ["Veo luz en la carta. Esta semana, siéntate con tu hermano."]
        )

    def test_history_reaches_the_prompt(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿y después?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            history=[
                {
                    "question": "¿qué hago?",
                    "bubbles": ["Primera respuesta.", "Segunda respuesta."],
                }
            ],
            complete=fake,
        )
        self.assertIn("¿qué hago?", seen["text"])
        self.assertIn("Primera respuesta.", seen["text"])
        self.assertIn("Segunda respuesta.", seen["text"])
        self.assertLess(seen["text"].index("¿qué hago?"), seen["text"].index("¿y después?"))

    def test_history_labels_are_sanitized(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿y después?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            history=[
                {
                    "question": "¿qué hago?",
                    "bubbles": [
                        "La frase que se sostiene sola: la claridad también se entrena.",
                        "Acción: escribe el monto.",
                    ],
                }
            ],
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("Respuesta anterior:", text)
        self.assertNotIn("La frase que se sostiene sola", text)
        self.assertNotIn("Acción:", text)

    def test_client_facts_reach_the_prompt(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
            client={
                "name": "Iván",
                "product": "Sí o no",
                "situation": "deuda",
                "summary": "quiere pagar",
            },
        )
        text = seen["text"]
        self.assertIn("Hechos del cliente:", text)
        for value in ("Iván", "Sí o no", "deuda", "quiere pagar"):
            self.assertIn(value, text)

    def test_no_client_block_without_client(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertNotIn("Hechos del cliente:", seen["text"])

    def test_cards_carry_position_and_orientation(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿qué hago?",
            self.cards(reversed=True),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("El Loco", seen["text"])
        self.assertIn("la situación", seen["text"])
        self.assertIn("invertida", seen["text"])

    def test_reasoning_is_off_for_every_kind(self):
        calls = []

        def fake(messages, **kwargs):
            calls.append(kwargs.get("reasoning", False))
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        with patch("core.services.reading.llm.complete", side_effect=fake):
            for kind in ("questions", "binary", "narrative"):
                self.read(
                    "¿sí?", self.cards(), kind, prompt=self.PROMPT, retry=False
                )
        self.assertEqual(calls, [False, False, False])

    def test_binary_asks_for_verdict_topic_and_practice(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        self.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("3-4 burbujas", text)
        for part in ("veredicto", "tema", "integrado", "inclinación"):
            self.assertIn(part, text)

    def test_binary_starts_from_the_lean(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"veredicto": "no", "burbujas": ["ok"]}'

        self.read(
            "¿sí?",
            self.cards(reversed=True),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("La carta apunta a: no", text)
        self.assertIn("punto de partida", text)
        self.assertNotIn("la tendencia", text.lower())
        self.assertIn("favorable", text)
        self.assertIn("3-4 burbujas", text)
        self.assertIn("70-100", text)

    def test_binary_carries_verdict_and_lean(self):
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        got = self.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn('"veredicto"', text)
        self.assertIn("La carta apunta a:", text)
        self.assertNotIn("depende_de_ti", text)
        self.assertIn("no lo veo claro en las cartas", text)
        self.assertIn("70-100", text)
        self.assertEqual(got.verdict, "si")

    def test_non_binary_cards_carry_no_lean(self):
        for kind in ("questions", "narrative"):
            messages = reading.build_messages(
                "q", self.cards(), kind, prompt="P", catalog=self.marsella()
            )
            self.assertNotIn("La carta apunta a:", _ct(messages[1]), kind)

    def test_time_block_uses_only_the_time_instructions(self):
        messages = reading.build_messages(
            reading.TIME_QUESTION,
            self.cards(),
            "questions",
            prompt="P",
            catalog=self.marsella(),
        )
        user = _ct(messages[1])
        self.assertIn("Instrucción del bloque de tiempo:", user)
        self.assertNotIn("80-120", user)

    def test_cards_carry_their_image(self):
        messages = reading.build_messages(
            "q", self.cards(reversed=True), "questions", prompt="P", catalog=self.marsella()
        )
        content = messages[1]["content"]
        self.assertIsInstance(content, list)
        images = [part for part in content if part.get("type") == "image_url"]
        self.assertEqual(len(images), 1)
        self.assertTrue(
            images[0]["image_url"]["url"].startswith("data:image/webp;base64,")
        )
        self.assertIn("invertida", _ct(messages[1]))

    def test_other_person_reads_its_own_text(self):
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "La otra persona",
                "reversed": False,
            }
        ]
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿cómo va?",
            cards,
            "narrative",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("Llega desde un borde", seen["text"])
        self.assertNotIn("Estás en el borde", seen["text"])
        self.assertIn("tercera persona", seen["text"])

    def test_position_voice_and_lengths(self):
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": position,
                "reversed": False,
            }
            for position in ("La otra persona", "Hacia dónde va")
        ]
        seen = {}

        def fake(messages):
            seen["text"] = _ct(messages[-1])
            return '{"burbujas": ["ok"]}'

        self.read(
            "¿cómo va?",
            cards,
            "narrative",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("tercera persona", seen["text"])
        self.assertNotIn("tendencia", seen["text"].lower())
        self.assertIn("destino", seen["text"])
        self.assertIn("350-450", seen["text"])
        self.assertIn("5-6", seen["text"])

        seen.clear()
        self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("80-120", seen["text"])
        self.assertIn("2-3", seen["text"])

    def test_binary_verdict_is_one_of_four(self):
        for verdict in reading.VERDICTS:
            reply = f'{{"veredicto": "{verdict}", "burbujas": ["ok"]}}'
            got = self.read(
                "¿sí?",
                self.cards(),
                "binary",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.verdict, verdict)

        bad = self.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=lambda messages: '{"veredicto": "quizá", "burbujas": ["ok"]}',
        )
        self.assertEqual(bad.verdict, "")

    def test_binary_verdict_variants_are_normalized(self):
        for raw, expected in (
            ("no_por_ayuda", "no_por_ahora"),
            ("no_por_por_ahora", "no_por_ahora"),
            ("aun_no", "todavia_no"),
            ("depende", ""),
            ("no", "no_por_ahora"),
        ):
            reply = f'{{"veredicto": "{raw}", "burbujas": ["ok"]}}'
            got = self.read(
                "¿sí?",
                self.cards(),
                "binary",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.verdict, expected)

    def test_broken_json_degrades_to_paragraphs(self):
        got = self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: "Primera parte.\n\nSegunda parte.",
        )
        self.assertEqual(got.bubbles, ["Primera parte.", "Segunda parte."])

    def test_malformed_json_still_returns_bubbles(self):
        got = self.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: '{"burbujas":["uno","dos"}',
        )
        self.assertEqual(got.bubbles, ["uno", "dos"])

    def test_fenced_json_is_stripped(self):
        for reply in (
            '```json {"burbujas": ["uno", "dos"]} ```',
            '```json\n{"burbujas": ["uno", "dos"]}\n```',
        ):
            got = self.read(
                "¿qué hago?",
                self.cards(),
                "questions",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["uno", "dos"])


class ReadingPromptTests(DeckCatalogMixin, TestCase):
    def _agent(self, **overrides):
        values = {
            "slug": "prompt-test",
            "name": "Prompt Test",
            "persona_prompt": "PERSONA",
            "reading_prompt": "LECTURA",
            "model": "test/model",
        }
        values.update(overrides)
        return Agent.objects.create(deck=Deck.objects.get(slug="marsella"), **values)

    def test_system_prompt_joins_persona_and_reading(self):
        examples = prompts.prompt_text("reading.examples.marsella")
        expected = "PERSONA\n\nLECTURA"
        if examples:
            expected += f"\n\nEjemplos de voz:\n{examples}"
        self.assertEqual(reading.system_prompt(self._agent()), expected)

    def test_system_prompt_prefers_the_prompt_rows(self):
        agent = self._agent(
            persona_prompt="AGENT PERSONA", reading_prompt="AGENT LECTURA"
        )
        Prompt.objects.create(
            key="agent.persona",
            name="Persona",
            kind="persona",
            text="DB PERSONA",
        )
        Prompt.objects.create(
            key="agent.reading",
            name="Lectura",
            kind="reading",
            text="DB LECTURA",
        )

        examples = prompts.prompt_text("reading.examples.marsella")
        expected = "DB PERSONA\n\nDB LECTURA"
        if examples:
            expected += f"\n\nEjemplos de voz:\n{examples}"
        self.assertEqual(reading.system_prompt(agent), expected)

    def test_system_prompt_includes_the_examples(self):
        prompt = reading.system_prompt(self._agent())
        self.assertIn("Ejemplos de voz:", prompt)
        self.assertIn("Ejemplo bueno", prompt)
        self.assertIn("Ejemplo malo", prompt)

    def test_system_prompt_falls_back_when_prompts_are_placeholders(self):
        agent = self._agent(
            persona_prompt="PLACEHOLDER — fase 2 rellena esto.",
            reading_prompt="",
        )
        self.assertEqual(reading.system_prompt(agent), reading.DEFAULT_PROMPT)

    def test_system_prompt_without_agent_uses_default(self):
        self.assertEqual(reading.system_prompt(None), reading.DEFAULT_PROMPT)

    @patch("core.services.llm.complete", return_value='{"burbujas": ["ok"]}')
    def test_read_passes_the_model_to_the_client(self, complete):
        agent = self._agent()
        result = self.read(
            "¿sí?",
            [],
            "questions",
            prompt=reading.system_prompt(agent),
            model=agent.model,
        )
        self.assertEqual(result.bubbles, ["ok"])
        self.assertEqual(complete.call_args.kwargs["model"], "test/model")

    @patch("core.services.reading.llm.complete")
    def test_read_retries_when_the_guard_finds_deck_copy(self, complete):
        catalog = {
            "mayor-18-luna": {
                "meaning": "La confusión se volvió refugio: prefieres no saber para no tener que decidir.",
                "reversed_meaning": (
                    "La confusión se volvió refugio: prefieres no saber para no tener que decidir."
                ),
                "other_meaning": "Llega con niebla.",
                "other_reversed_meaning": "Llega con la niebla espesa.",
                "keywords": ["confusión", "refugio"],
                "reversed_keywords": ["confusión", "refugio"],
                "lean": "no",
                "reversed_lean": "no",
            }
        }
        complete.side_effect = [
            '{"burbujas": ["La confusión se volvió refugio prefieres no saber para no tener que decidir. Después escribe."]}',
            '{"burbujas": ["Hay niebla y conviene mirar los datos antes de decidir. Hoy escribe una pregunta concreta."]}',
            '{"veredicto": "no_por_ahora", "burbujas": ["Hay niebla en La Luna y conviene mirar los datos antes de decidir. A mí me suena a que el miedo está agrandando las sombras y te frena.", "Hoy mismo, siéntate con tu estado de cuenta y escribe cuánto debes, cuánto entra y cuánto sale. No decidas hasta tener esos números.", "Con el número en la mano, la conversación cambia y puedes elegir el siguiente paso con más calma. Esta semana, da solo ese paso. No por ahora."]}',
        ]
        got = self.read(
            "¿qué hago?",
            [
                {
                    "id": "mayor-18-luna",
                    "name": "La Luna",
                    "position": "respuesta",
                    "reversed": True,
                }
            ],
            "binary",
            prompt="eres tarotista",
            catalog=catalog,
        )
        self.assertEqual(complete.call_count, 3)
        self.assertIn("Hay niebla", got.bubbles[0])
        retry = complete.call_args_list[1].args[0]
        self.assertNotIn("assistant", [message["role"] for message in retry])
        self.assertIn("Claves: confusión, refugio.", _ct(retry[1]))
        self.assertIn("no copies frases del mazo", _ct(retry[-1]))
        self.assertIn("Copia literal", _ct(retry[-1]))

    @patch("core.services.reading.llm.complete")
    def test_deck_copy_retry_gets_an_extra_attempt(self, complete):
        catalog = {
            "mayor-18-luna": {
                "meaning": "La confusión se volvió refugio: prefieres no saber para no tener que decidir.",
                "reversed_meaning": "La confusión se volvió refugio: prefieres no saber para no tener que decidir.",
                "other_meaning": "Llega con niebla.",
                "other_reversed_meaning": "Llega con la niebla espesa.",
                "image_description": "Dos animales aúllan bajo una luna con cara y un cangrejo sale del agua entre dos torres grises al fondo.",
                "image_description_reversed": "Dos animales aúllan bajo una luna con cara y un cangrejo sale del agua entre dos torres grises al fondo.",
                "keywords": ["confusión", "refugio"],
                "reversed_keywords": ["confusión", "refugio"],
                "lean": "no",
                "reversed_lean": "no",
            }
        }
        copy = '{"burbujas": ["La confusión se volvió refugio prefieres no saber para no tener que decidir y hoy escribes lo que pesa en tu pecho."]}'
        clean = '{"veredicto": "todavia_no", "burbujas": ["En La Luna veo dos animales que aúllan frente a una luna con rostro y un cangrejo que asoma despacio del agua entre torres grises.", "Esto quiere decir que todavía no ves claro qué pesa más y la decisión queda en pausa, sin prisa por decidir hoy."]}'
        complete.side_effect = [copy, copy, copy, clean]
        got = self.read(
            "¿qué hago?",
            [{"id": "mayor-18-luna", "name": "La Luna", "position": "respuesta", "reversed": True}],
            "binary",
            prompt="eres tarotista",
            catalog=catalog,
        )
        self.assertEqual(complete.call_count, 4)
        self.assertIn("aúllan", got.bubbles[0])
        self.assertEqual(got.verdict, "todavia_no")

    @patch("core.management.commands.chat.reading.read")
    def test_chat_uses_the_agent_prompt_and_model(self, read):
        read.return_value = reading.Reading(["ok"])
        self._agent()
        with patch("sys.stdin", StringIO("1\n¿qué hago?\n")):
            call_command("chat", fake=True, stdout=StringIO())
        kwargs = read.call_args.kwargs
        self.assertIn("PERSONA", kwargs["prompt"])
        self.assertIn("LECTURA", kwargs["prompt"])
        self.assertEqual(kwargs["model"], "test/model")


class ReadingCatalogTests(DeckCatalogMixin, TestCase):
    CARDS = [
        {"id": "mayor-00-loco", "name": "El Loco", "position": "Pasado", "reversed": False},
        {"id": "mayor-01-bateleur", "name": "El Bateleur", "position": "Presente", "reversed": True},
        {"id": "mayor-02-papisa", "name": "La Papisa", "position": "Futuro", "reversed": False},
    ]

    def test_build_messages_needs_a_catalog_for_drawn_cards(self):
        with self.assertRaises(ValueError):
            reading.build_messages("q", self.CARDS, "questions", prompt="P")

    def test_build_messages_with_a_catalog_only_reads_the_prompt(self):
        catalog = self.marsella()
        with self.assertNumQueries(1):
            reading.build_messages(
                "q", self.CARDS, "questions", prompt="P", catalog=catalog
            )

    def test_build_messages_hides_the_deck_action(self):
        catalog = {
            "mayor-18-luna": {
                "meaning": "La carta muestra niebla. Hoy, escribe una pregunta.",
                "reversed_meaning": "La carta muestra niebla. Hoy, escribe una pregunta.",
                "other_meaning": "Llega con niebla.",
                "other_reversed_meaning": "Llega con niebla.",
                "lean": "no",
                "reversed_lean": "no",
            }
        }
        messages = reading.build_messages(
            "q",
            [
                {
                    "id": "mayor-18-luna",
                    "name": "La Luna",
                    "position": "respuesta",
                    "reversed": False,
                }
            ],
            "questions",
            prompt="P",
            catalog=catalog,
        )
        text = _ct(messages[1])
        self.assertIn("La carta muestra niebla.", text)
        self.assertNotIn("Hoy, escribe", text)
        self.assertNotIn("Lo visible:", text)

    def test_build_messages_includes_visible_description(self):
        catalog = {
            "mayor-18-luna": {
                "meaning": "La carta muestra niebla.",
                "reversed_meaning": "La carta muestra niebla.",
                "other_meaning": "Llega con niebla.",
                "other_reversed_meaning": "Llega con niebla.",
                "image_description": "Un cangrejo rojo emerge de un estanque",
                "image_description_reversed": "Un cangrejo rojo cuelga sobre el agua",
                "lean": "no",
                "reversed_lean": "no",
            }
        }
        cards = [
            {
                "id": "mayor-18-luna",
                "name": "La Luna",
                "position": "respuesta",
                "reversed": False,
            }
        ]
        text = reading.build_messages(
            "q", cards, "questions", prompt="P", catalog=catalog
        )[1]["content"]
        self.assertIn("Lo visible: Un cangrejo rojo emerge de un estanque.", text)

    def test_read_without_cards_does_not_touch_the_deck(self):
        with self.assertNumQueries(1):
            self.read(
                "q",
                [],
                "questions",
                prompt="P",
                complete=lambda messages: '{"burbujas": ["x"]}',
            )


class ChatCommandTests(TestCase):
    def test_menu_has_five_services(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        for name in (
            "Una pregunta",
            "Sí o no",
            "Consulta",
            "Consulta larga",
            "Lectura de amor",
        ):
            self.assertIn(name, text)

    def test_consulta_asks_three_questions_with_six_cards(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("3\nprimera\nsegunda\ntercera\n")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        self.assertEqual(text.count("Cartas: 3"), 1)
        self.assertEqual(text.count("Cartas: 1"), 3)
        self.assertEqual(len(re.findall(r"Cartas: \d+", text)), 4)

    def test_each_service_runs_its_flow(self):
        questions = {
            "1": "¿qué hago?\n",
            "2": "q1\nq2\nq3\n",
            "3": "q1\nq2\nq3\n",
            "4": "q1\nq2\nq3\nq4\nq5\n",
            "5": "",
        }
        expected = {"1": (1, 1), "2": (3, 3), "3": (4, 6), "4": (6, 8), "5": (1, 6)}
        for choice, (readings, cards) in expected.items():
            out = StringIO()
            with patch("sys.stdin", StringIO(choice + "\n" + questions[choice])):
                call_command("chat", fake=True, stdout=out)
            text = out.getvalue()
            self.assertEqual(len(re.findall(r"Cartas: \d+", text)), readings)
            self.assertEqual(
                sum(int(n) for n in re.findall(r"Cartas: (\d+)", text)), cards
            )

    def test_session_never_repeats_a_card(self):
        out = StringIO()
        with (
            patch("core.services.deck.random.SystemRandom", return_value=random.Random(10)),
            patch("sys.stdin", StringIO("4\nq1\nq2\nq3\nq4\nq5\n")),
        ):
            call_command("chat", fake=True, stdout=out)
        ids = []
        for line in out.getvalue().splitlines():
            if "|" in line:
                ids += line.split("|", 1)[1].split()
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(ids), len(set(ids)))

    def test_llm_error_prints_a_human_line(self):
        out = StringIO()
        with (
            patch("sys.stdin", StringIO("1\n¿qué hago?\n")),
            patch(
                "core.management.commands.chat.reading.read",
                side_effect=llm.LlmError("boom"),
            ),
        ):
            call_command("chat", fake=True, stdout=out)
        self.assertIn(
            "El modelo no respondió; intenta de nuevo en un momento.",
            out.getvalue(),
        )

    def test_chat_menu_then_reads_stdin_line_by_line(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("2\n¿sí?\n¿no?\n")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        self.assertEqual(len(re.findall(r"Cartas: 1", text)), 2)

    def test_eof_exits(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("")):
            call_command("chat", fake=True, stdout=out)
        self.assertIn("Lectura de amor", out.getvalue())
