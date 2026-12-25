import json
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from core.management.commands import seed_agent
from core.models import Agent, Prompt
from core.services import reading

FIXTURE = Path("core/fixtures/dev.json")


def fixture_fields():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))[0]["fields"]


class FixtureTests(TestCase):
    def test_loaddata_seeds_one_active_agent(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        self.assertTrue(agent.active)
        self.assertEqual(agent.slug, "lexa")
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
        self.assertEqual(
            Prompt.objects.get(key="agent.persona").text, persona
        )
        self.assertEqual(
            Prompt.objects.get(key="agent.reading").text, reading_prompt
        )

    def test_seed_agent_on_empty_db_uses_fixture_prompts(self):
        call_command("seed_agent")
        fields = fixture_fields()
        agent = Agent.objects.get()
        self.assertEqual(agent.persona_prompt, fields["persona_prompt"])
        self.assertEqual(agent.reading_prompt, fields["reading_prompt"])
        self.assertEqual(agent.model, fields["model"])
        self.assertEqual(agent.disclosure, fields["disclosure"])
        self.assertEqual(
            Prompt.objects.get(key="agent.persona").text,
            fields["persona_prompt"],
        )
        self.assertEqual(
            Prompt.objects.get(key="agent.reading").text,
            fields["reading_prompt"],
        )
        self.assertNotEqual(agent.persona_prompt, reading.DEFAULT_PROMPT)
        self.assertIn("sin saludos", agent.reading_prompt)

    def test_seed_agent_uses_the_fallback_only_when_the_fixture_is_missing(self):
        with patch.object(seed_agent, "FIXTURE_PATH", Path("/no/existe/dev.json")):
            call_command("seed_agent")
        agent = Agent.objects.get()
        self.assertEqual(agent.persona_prompt, reading.DEFAULT_PROMPT)
        self.assertEqual(agent.reading_prompt, seed_agent.READING_PROMPT)

    def test_active_agent_matches_the_fixture_after_loaddata(self):
        call_command("loaddata", "dev", verbosity=0)
        fields = fixture_fields()
        agent = Agent.objects.get()
        self.assertEqual(agent.persona_prompt, fields["persona_prompt"])
        self.assertEqual(agent.reading_prompt, fields["reading_prompt"])

    def test_active_agent_is_not_the_fallback(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        self.assertNotEqual(agent.persona_prompt, reading.DEFAULT_PROMPT)
        self.assertIn("sin saludos", agent.reading_prompt)

    def test_three_persona_candidates_exist(self):
        path = Path("docs/records/evidence/persona-candidates.md")
        if not path.exists():
            self.skipTest("local evidence not present in this checkout")
        text = path.read_text(encoding="utf-8")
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
        self.assertLessEqual(len(agent.persona_prompt.split()), 330)
        self.assertIn("veo en", agent.persona_prompt.lower())
        self.assertIn("no lo veo claro", agent.persona_prompt.lower())

    def test_persona_prompt_has_the_vendedora_voice(self):
        call_command("loaddata", "dev", verbosity=0)
        persona = Agent.objects.get().persona_prompt
        for phrase in (
            "Mucho gusto",
            "Va",
            "Ya me aparece tu pago",
            "¿Te mando el link?",
        ):
            self.assertIn(phrase, persona)
        self.assertIn(
            "nunca «Perfecto», «Confirmado», «Recibido» ni «bloque de tiempo»",
            persona,
        )

    def test_persona_prompt_has_no_role_labels(self):
        call_command("loaddata", "dev", verbosity=0)
        persona = Agent.objects.get().persona_prompt
        self.assertNotIn("Vendedora:", persona)
        self.assertNotIn("Lectora:", persona)

    def test_persona_prompt_has_the_financial_and_gender_limits(self):
        call_command("loaddata", "dev", verbosity=0)
        persona = Agent.objects.get().persona_prompt
        self.assertIn("Financiero", persona)
        self.assertIn("no predigo pagos", persona)
        self.assertIn("Género", persona)
        self.assertIn("no infiero el género", persona)

    def test_reading_prompt_has_voice_and_practice(self):
        call_command("loaddata", "dev", verbosity=0)
        prompt = Agent.objects.get().reading_prompt.lower()
        for term in (
            "lo visible",
            "sin saludos",
            "sin markdown",
            "nombro la carta una vez",
        ):
            self.assertIn(term, prompt)
        self.assertNotIn("tendencia", prompt)
        self.assertIn("yo veo en las cartas", prompt)
        self.assertIn("a mí me suena", prompt)
        self.assertIn("no lo veo claro", prompt)
        self.assertIn("nunca «yo sé»", prompt)

    def test_reading_prompt_has_the_hard_rules(self):
        call_command("loaddata", "dev", verbosity=0)
        prompt = Agent.objects.get().reading_prompt.lower()
        self.assertIn("nombro la carta una vez", prompt)
        self.assertIn("sin saludos", prompt)
        self.assertNotIn("tendencia", prompt)
        self.assertIn("no repitas frases del mazo", prompt)
        self.assertIn("no inventes hechos", prompt)
        self.assertIn("no anuncies", prompt)

    def test_reading_prompt_has_no_announcement_phrases(self):
        call_command("loaddata", "dev", verbosity=0)
        prompt = Agent.objects.get().reading_prompt.lower()
        for phrase in (
            "conecta con tu pregunta",
            "la carta muestra",
            "con una condición",
            "ese es el paso que pide",
            "cierra",
            "lo que tiene que ver",
            "ahora lo que",
            "vamos con",
            "máximo un",
            "si nada cambia",
            "frase que se sostenga sola",
            "imagen:",
            "tensión:",
            "reencuadre:",
            "acción:",
        ):
            self.assertNotIn(phrase, prompt)

    def test_reading_prompt_is_within_the_budget(self):
        call_command("loaddata", "dev", verbosity=0)
        prompt = Agent.objects.get().reading_prompt
        self.assertLessEqual(len(prompt.split()), 340)

    def test_limits_block_is_in_the_effective_prompt(self):
        call_command("loaddata", "dev", verbosity=0)
        agent = Agent.objects.get()
        combined = f"{agent.persona_prompt}\n\n{agent.reading_prompt}".lower()
        for word in (
            "médico",
            "crédito",
            "800 911 2000",
            "legal",
            "ilegal",
            "terceros",
            "financiero",
            "menores",
            "embarazo",
            "muerte",
        ):
            self.assertIn(word, combined)
        self.assertIn("avisar a alguien", combined)
        self.assertIn("sin precio premium", combined)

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
