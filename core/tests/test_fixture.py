from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from core.models import Agent


class FixtureTests(TestCase):
    def test_loaddata_seeds_one_active_agent(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        self.assertTrue(agent.active)
        self.assertEqual(agent.slug, "alexa")
        self.assertTrue(agent.name.strip())
        self.assertTrue(agent.persona_prompt.strip())
        self.assertTrue(agent.reading_prompt.strip())
        self.assertTrue(agent.disclosure)

    def test_seed_agent_does_not_overwrite_the_fixture_prompts(self):
        call_command("loaddata", "dev", verbosity=0)
        before = Agent.objects.get()
        persona, reading_prompt = before.persona_prompt, before.reading_prompt
        call_command("seed_agent")
        after = Agent.objects.get()
        self.assertEqual(after.persona_prompt, persona)
        self.assertEqual(after.reading_prompt, reading_prompt)

    def test_three_persona_candidates_exist(self):
        text = Path("docs/records/evidence/persona-candidates.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(text.count("## Candidata"), 3)

    def test_persona_prompt_has_six_sections_and_limits(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        for section in (
            "Identidad",
            "Tono",
            "Reglas duras",
            "Límites",
            "Divulgación",
            "Formato",
        ):
            self.assertIn(section, agent.persona_prompt)
        self.assertLessEqual(len(agent.persona_prompt.split()), 300)
        self.assertIn("veo en", agent.persona_prompt.lower())
        self.assertIn("no lo veo claro", agent.persona_prompt.lower())

    def test_reading_prompt_has_voice_rules(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        prompt = agent.reading_prompt.lower()
        self.assertIn("devuelve", prompt)
        self.assertIn("una carta", prompt)
        self.assertIn("no copies más de cinco palabras", prompt)
        self.assertIn("yo sé", prompt)
        self.assertIn("energía", prompt)
        self.assertIn("si nada cambia", prompt)
        self.assertLessEqual(len(agent.reading_prompt.split()), 200)

    def test_limits_block_is_in_both_prompts(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        for text in (agent.persona_prompt, agent.reading_prompt):
            lowered = text.lower()
            self.assertIn("médico", lowered)
            self.assertIn("crédito", lowered)
            self.assertIn("800 911 2000", text)
            self.assertIn("legal", lowered)
            self.assertIn("ilegal", lowered)
            self.assertIn("terceros", lowered)

    def test_disclosure_matches_the_persona_section(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        self.assertIn(agent.disclosure, {"none", "on_ask", "first_contact"})
        section = (
            agent.persona_prompt.split("Divulgación.")[1]
            .split("Formato.")[0]
            .lower()
        )
        if agent.disclosure == "none":
            self.assertIn("nunca", section)
            self.assertIn("ia", section)
            self.assertIn("niego", section)
        elif agent.disclosure == "on_ask":
            self.assertIn("preguntan", section)
            self.assertIn("ia", section)
        else:
            self.assertIn("inicio", section)
            self.assertIn("ia", section)
