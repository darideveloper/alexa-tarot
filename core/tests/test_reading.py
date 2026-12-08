import random
import re
from io import StringIO
from unittest.mock import Mock, patch
import requests
from django.core.management import call_command
from django.test import TestCase, override_settings
from core.models import Agent, Prompt
from core.services import deck, llm, reading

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


class ReadingCoreTests(TestCase):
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

    def test_three_kinds(self):
        for kind in ("questions", "binary", "narrative"):
            verdict = '"veredicto": "si", ' if kind == "binary" else ""
            reply = f'{{{verdict}"burbujas": ["una", "dos"]}}'
            got = reading.read(
                "¿qué hago?",
                self.cards(),
                kind,
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["una", "dos"])
            self.assertEqual(bool(got.verdict), kind == "binary")

    def test_history_reaches_the_prompt(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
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

    def test_cards_carry_position_and_orientation(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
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
                reading.read("¿sí?", self.cards(), kind, prompt=self.PROMPT)
        self.assertEqual(calls, [False, False, False])

    def test_binary_asks_for_one_part_per_bubble(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        reading.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("una por burbuja", text)
        self.assertIn("2-4 burbujas", text)
        for part in ("veredicto", "carta y porqué", "condición", "acción"):
            self.assertIn(part, text)

    def test_binary_starts_from_the_lean(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"veredicto": "no", "burbujas": ["ok"]}'

        reading.read(
            "¿sí?",
            self.cards(reversed=True),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("Tendencia: no", text)
        self.assertIn("parte de la tendencia", text)
        self.assertIn("favorable", text)
        self.assertIn("cuatro partes", text)
        self.assertIn("40-70", text)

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
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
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
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
            "¿cómo va?",
            cards,
            "narrative",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("tercera persona", seen["text"])
        self.assertIn("si nada cambia", seen["text"])
        self.assertIn("350-450", seen["text"])
        self.assertIn("5-6", seen["text"])

        seen.clear()
        reading.read(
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
            got = reading.read(
                "¿sí?",
                self.cards(),
                "binary",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.verdict, verdict)

        bad = reading.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=lambda messages: '{"veredicto": "quizá", "burbujas": ["ok"]}',
        )
        self.assertEqual(bad.verdict, "")

    def test_broken_json_degrades_to_paragraphs(self):
        got = reading.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: "Primera parte.\n\nSegunda parte.",
        )
        self.assertEqual(got.bubbles, ["Primera parte.", "Segunda parte."])

    def test_malformed_json_still_returns_bubbles(self):
        got = reading.read(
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
            got = reading.read(
                "¿qué hago?",
                self.cards(),
                "questions",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["uno", "dos"])


class ReadingPromptTests(TestCase):
    def _agent(self, **overrides):
        values = {
            "slug": "prompt-test",
            "name": "Prompt Test",
            "persona_prompt": "PERSONA",
            "reading_prompt": "LECTURA",
            "model": "test/model",
        }
        values.update(overrides)
        return Agent.objects.create(**values)

    def test_system_prompt_joins_persona_and_reading(self):
        self.assertEqual(
            reading.system_prompt(self._agent()),
            "PERSONA\n\nLECTURA",
        )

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

        self.assertEqual(reading.system_prompt(agent), "DB PERSONA\n\nDB LECTURA")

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
        result = reading.read(
            "¿sí?",
            [],
            "questions",
            prompt=reading.system_prompt(agent),
            model=agent.model,
        )
        self.assertEqual(result.bubbles, ["ok"])
        self.assertEqual(complete.call_args.kwargs["model"], "test/model")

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


class ReadingCatalogTests(TestCase):
    CARDS = [
        {"id": "mayor-00-loco", "name": "El Loco", "position": "Pasado", "reversed": False},
        {"id": "mayor-01-bateleur", "name": "El Bateleur", "position": "Presente", "reversed": True},
        {"id": "mayor-02-papisa", "name": "La Papisa", "position": "Futuro", "reversed": False},
    ]

    def test_build_messages_reads_the_deck_once(self):
        with self.assertNumQueries(2):
            reading.build_messages("q", self.CARDS, "questions", prompt="P")

    def test_build_messages_with_a_catalog_only_reads_the_prompt(self):
        catalog = deck.load()
        with self.assertNumQueries(1):
            reading.build_messages(
                "q", self.CARDS, "questions", prompt="P", catalog=catalog
            )

    def test_read_without_cards_does_not_touch_the_deck(self):
        with self.assertNumQueries(1):
            reading.read(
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
            "Muestra",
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
