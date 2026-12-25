from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from core.models import Agent, Reading, Spread
from core.models import Deck
from core.services import llm, reading

class ReadingLabModelTests(TestCase):
    def setUp(self):
        self.spread = Spread.objects.create(
            slug="lab-questions", name="Lab questions", kind="questions"
        )
        self.narrative = Spread.objects.create(
            slug="lab-narrative", name="Lab narrative", kind="narrative"
        )

    def _reading(self, **overrides):
        values = {
            "conversation": None,
            "spread": self.spread,
            "question_index": 1,
            "question": "¿qué hago?",
            "cards": [],
            "bubbles": ["ok"],
        }
        values.update(overrides)
        return Reading.objects.create(deck=Deck.objects.get(slug="marsella"), **values)

    def test_reading_can_have_no_conversation(self):
        reading = self._reading()
        self.assertIsNone(reading.conversation_id)
        self.assertEqual(str(reading), "Laboratorio · pregunta 1")

    def test_reading_records_its_spread(self):
        self.assertEqual(self._reading().spread, self.spread)

    def test_narrative_lab_reading_is_not_a_sample(self):
        reading = self._reading(spread=self.narrative, question_index=0, question="")
        self.assertEqual(str(reading), "Laboratorio · lectura narrativa")

    def test_deleting_a_spread_keeps_the_reading(self):
        reading = self._reading()
        self.spread.delete()
        reading.refresh_from_db()
        self.assertIsNone(reading.spread_id)

    def test_admin_origin_is_lab_without_conversation(self):
        from django.contrib import admin

        from core.admin import ReadingAdmin

        reading = self._reading()
        self.assertEqual(ReadingAdmin(Reading, admin.site).origin(reading), "Laboratorio")


class ReadingLabViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("lab", "lab@example.com", "pw")
        self.client.force_login(self.user)
        self.agent = Agent.objects.create(
            deck=Deck.objects.get(slug="marsella"),
            slug="lab-agent",
            name="Lab",
            persona_prompt="p",
            reading_prompt="r",
        )

    def test_lab_needs_staff(self):
        self.client.logout()
        response = self.client.get(reverse("admin:core_lab"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_lab_lists_the_services(self):
        response = self.client.get(reverse("admin:core_lab"))
        self.assertEqual(response.status_code, 200)
        for name in (
            "Una pregunta",
            "Sí o no",
            "Consulta",
            "Consulta larga",
            "Lectura de amor",
        ):
            self.assertContains(response, name)
        self.assertContains(response, "Laboratorio")

    def test_lab_has_service_tabs(self):
        response = self.client.get(reverse("admin:core_lab"))
        self.assertNotContains(response, "<select")
        self.assertContains(response, "lab-service-tab")
        self.assertContains(response, 'aria-current="page"')
        for slug in ("una-pregunta", "sino", "consulta", "larga", "amor"):
            self.assertContains(response, f'href="?spread={slug}&agent=')

    def test_switching_agent_clears_the_drawn_cards(self):
        other = Agent.objects.create(
            deck=Deck.objects.get(slug="rws"),
            slug="other-agent",
            name="Other",
            persona_prompt="p",
            reading_prompt="r",
        )
        self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": "una-pregunta", "question_1": "a"},
        )
        self.assertIn("lab_cards", self.client.session)

        response = self.client.get(
            reverse("admin:core_lab"),
            {"agent": other.slug, "spread": "una-pregunta"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("lab_cards", self.client.session)
        self.assertEqual(self.client.session["lab_agent"], other.slug)
        self.assertNotContains(response, "Interpretar")

    def test_draw_stores_cards_in_the_session(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": "una-pregunta", "question_1": "¿qué hago?"},
        )
        self.assertEqual(response.status_code, 200)
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["position"], "la situación")
        self.assertEqual(cards[0]["question_index"], 1)
        self.assertContains(response, "/static/cards/")
        self.assertContains(response, cards[0]["name"])

    def test_draw_needs_the_questions(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {
                "action": "draw",
                "spread": "consulta",
                "question_1": "",
                "question_2": "",
                "question_3": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("lab_cards", self.client.session)
        self.assertContains(response, "Escribe las preguntas")

    def test_consulta_draws_a_time_group_and_one_card_per_question(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {
                "action": "draw",
                "spread": "consulta",
                "question_1": "a",
                "question_2": "b",
                "question_3": "c",
            },
        )
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 6)
        self.assertEqual(
            [card["question_index"] for card in cards],
            [0, 0, 0, 1, 2, 3],
        )
        self.assertContains(response, "Pasado, presente y futuro")
        self.assertContains(response, "Pregunta 1: a")

    def test_narrative_draws_six_cards(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": "amor", "situation": "estamos distantes"},
        )
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 6)
        self.assertEqual({card["question_index"] for card in cards}, {0})
        self.assertContains(response, "Lectura de amor")

    def test_sidebar_has_the_lab_link(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, reverse("admin:core_lab"))


class ReadingLabChatTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "labchat", "labchat@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="lab-agent",
            name="Lab Agent",
            persona_prompt="PERSONA",
            reading_prompt="LECTURA",
            model="test/model",
        )

    def _draw(self, spread, **questions):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": spread, **questions},
        )

    def _read(self, spread):
        return self.client.post(
            reverse("admin:core_lab"), {"action": "read", "spread": spread}
        )

    @patch("core.lab.reading.read")
    def test_read_saves_the_time_block_and_each_question(self, read):
        histories = []

        def fake_read(*args, **kwargs):
            histories.append(list(kwargs["history"]))
            return reading.Reading(["b1", "b2"])

        read.side_effect = fake_read
        self._draw(
            "consulta", question_1="a", question_2="b", question_3="c"
        )
        response = self._read("consulta")
        self.assertEqual(response.status_code, 200)
        rows = list(Reading.objects.order_by("question_index"))
        self.assertEqual([row.question_index for row in rows], [0, 1, 2, 3])
        self.assertEqual(
            [row.question for row in rows],
            [reading.TIME_QUESTION, "a", "b", "c"],
        )
        self.assertEqual([len(row.cards) for row in rows], [3, 1, 1, 1])
        self.assertTrue(all(row.spread.slug == "consulta" for row in rows))
        self.assertTrue(all(row.conversation_id is None for row in rows))
        self.assertTrue(all(row.bubbles == ["b1", "b2"] for row in rows))
        self.assertEqual(read.call_count, 4)
        self.assertEqual(read.call_args_list[0].args[0], reading.TIME_QUESTION)
        self.assertEqual([len(history) for history in histories], [0, 1, 2, 3])
        self.assertEqual(histories[1][0]["question"], reading.TIME_QUESTION)

    @patch("core.lab.reading.read")
    def test_read_keeps_the_chat_in_the_session(self, read):
        read.return_value = reading.Reading(["b1", "b2"])
        self._draw("una-pregunta", question_1="a")
        response = self._read("una-pregunta")
        self.assertEqual(len(self.client.session["lab_chat"]), 1)
        self.assertContains(response, "b1")

    @patch("core.lab.reading.read")
    def test_read_uses_the_agent_prompt_and_model(self, read):
        read.return_value = reading.Reading(["b1"])
        self._draw("una-pregunta", question_1="a")
        self._read("una-pregunta")
        kwargs = read.call_args.kwargs
        self.assertIn("PERSONA", kwargs["prompt"])
        self.assertIn("LECTURA", kwargs["prompt"])
        self.assertEqual(kwargs["model"], "test/model")

    @patch("core.lab.reading.read")
    def test_read_narrative_uses_the_situation(self, read):
        read.return_value = reading.Reading(["b1"])
        self._draw("amor", situation="estamos distantes")
        self._read("amor")
        row = Reading.objects.get()
        self.assertEqual(row.question_index, 0)
        self.assertEqual(row.question, "estamos distantes")
        self.assertEqual(len(row.cards), 6)

    def test_read_without_a_draw_is_an_error(self):
        response = self._read("una-pregunta")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tira las cartas primero")
        self.assertEqual(Reading.objects.count(), 0)

    @patch("core.lab.reading.read")
    def test_read_with_another_agent_needs_a_new_draw(self, read):
        other = Agent.objects.create(
            deck=Deck.objects.get(slug="rws"),
            slug="other-agent",
            name="Other",
            persona_prompt="P",
            reading_prompt="R",
        )
        self._draw("una-pregunta", question_1="a")

        response = self.client.post(
            reverse("admin:core_lab"),
            {"action": "read", "spread": "una-pregunta", "agent": other.slug},
        )

        self.assertContains(response, "Tira las cartas primero")
        self.assertEqual(Reading.objects.count(), 0)
        read.assert_not_called()

    @patch("core.lab.reading.read")
    def test_read_after_changing_the_agent_deck_needs_a_new_draw(self, read):
        self._draw("una-pregunta", question_1="a")
        self.agent.deck = Deck.objects.get(slug="rws")
        self.agent.save()

        response = self._read("una-pregunta")

        self.assertContains(response, "Tira las cartas primero")
        self.assertEqual(Reading.objects.count(), 0)
        read.assert_not_called()

    @patch("core.lab.reading.read")
    def test_read_without_an_agent_is_an_error(self, read):
        self._draw("una-pregunta", question_1="a")
        Agent.objects.all().delete()
        response = self._read("una-pregunta")
        self.assertContains(response, "No hay un agente activo")
        self.assertEqual(Reading.objects.count(), 0)
        read.assert_not_called()

    @patch("core.lab.reading.read", side_effect=llm.LlmError("boom"))
    def test_read_failure_saves_nothing(self, read):
        self._draw(
            "consulta", question_1="a", question_2="b", question_3="c"
        )
        response = self._read("consulta")
        self.assertContains(response, "El modelo no respondió")
        self.assertEqual(Reading.objects.count(), 0)


class ReadingLabDetailsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "labdetails", "labdetails@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="lab-details",
            name="Lab Details",
            persona_prompt="PERSONA",
            reading_prompt="LECTURA",
            model="test/model",
        )

    def _draw(self, spread="una-pregunta", **questions):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": spread, **questions},
        )

    def _read(self, spread="una-pregunta", **extra):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "read", "spread": spread, **extra},
        )

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_details_show_prompt_model_and_raw(self, complete):
        self._draw("una-pregunta", question_1="a")
        response = self._read("una-pregunta")
        self.assertContains(response, "b1")
        self.assertContains(response, "test/model")
        self.assertContains(response, "Prompt exacto")
        self.assertContains(response, "PERSONA")
        self.assertContains(response, "{&quot;burbujas&quot;: [&quot;b1&quot;]}")

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_trace_is_stored_in_the_session(self, complete):
        self._draw("una-pregunta", question_1="a")
        self._read("una-pregunta")
        trace = self.client.session["lab_chat"][0]["trace"]
        self.assertIn("PERSONA", trace["messages"][0]["content"])
        self.assertEqual(trace["raw"], '{"burbujas": ["b1"]}')
        self.assertEqual(trace["model"], "test/model")
        self.assertFalse(trace["fake"])

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_read_fills_the_trace(self, complete):
        trace = {}
        reading.read("q", [], "questions", prompt="P", model="m", trace=trace)
        self.assertEqual(trace["messages"][0]["content"], "P")
        self.assertEqual(trace["raw"], '{"burbujas": ["b1"]}')
        self.assertEqual(trace["model"], "m")

    @patch("core.services.llm.complete")
    def test_no_cost_mode_does_not_call_the_model_or_save(self, complete):
        self._draw("una-pregunta", question_1="a")
        response = self._read("una-pregunta", fake="on")
        complete.assert_not_called()
        self.assertContains(response, "Simulación sin coste")
        trace = self.client.session["lab_chat"][0]["trace"]
        self.assertTrue(trace["fake"])
        self.assertEqual(Reading.objects.count(), 0)


