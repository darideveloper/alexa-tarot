import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core.models import Agent, Prompt, PromptVersion
from core.models import Deck
from core.services import prompts, reading

FIXTURE = Path("core/fixtures/dev.json")
CARD = {
    "id": "mayor-19-sol",
    "name": "El Sol",
    "position": "pasado",
    "reversed": False,
}
CATALOG = {
    "mayor-19-sol": {
        "meaning": "luz",
        "reversed_meaning": "luz tapada",
        "lean": "si",
        "reversed_lean": "depende",
        "other_meaning": "llega con luz",
        "other_reversed_meaning": "llega con la luz tapada",
    }
}


def fixture_fields():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))[0]["fields"]


class PromptTests(TestCase):
    def test_static_prompts_are_seeded(self):
        seeded = Prompt.objects.filter(
            key__in=prompts.DEFAULTS, active=True
        ).count()
        self.assertEqual(seeded, len(prompts.DEFAULTS))

    def test_fixture_prompts_pass_the_rules(self):
        fields = fixture_fields()
        prompts.validate_prompt("agent.persona", fields["persona_prompt"])
        prompts.validate_prompt("agent.reading", fields["reading_prompt"])

    def test_prompt_pack_never_names_alexa(self):
        pack = json.loads(
            Path("core/fixtures/prompts.json").read_text(encoding="utf-8")
        )
        texts = [row["name"] + row["text"] for row in pack]
        texts += [rule.name for rule in prompts.PROMPT_RULES.values()]
        texts += list(prompts.DEFAULTS.values())
        fields = fixture_fields()
        texts += [
            fields["slug"],
            fields["name"],
            fields["persona_prompt"],
            fields["reading_prompt"],
        ]
        for text in texts:
            self.assertNotIn("alexa", text.lower())
        self.assertEqual(fields["slug"], "lexa")

    def test_prompts_carry_no_prices(self):
        import re

        from core.services.products import PRODUCT_CATALOG

        texts = dict(prompts.DEFAULTS)
        pack = Path("core/fixtures/prompts.json")
        for row in json.loads(pack.read_text(encoding="utf-8")):
            texts[row["key"]] = row["text"]
        fields = fixture_fields()
        texts["agent.persona"] = fields["persona_prompt"]
        texts["agent.reading"] = fields["reading_prompt"]
        for key, text in Prompt.objects.values_list("key", "text"):
            texts[key] = text

        money = re.compile(r"\$\s?\d")
        ladder = re.compile(
            r"\b(?:%s)\b" % "|".join(str(int(e["price"])) for e in PRODUCT_CATALOG)
        )
        for key, text in texts.items():
            self.assertIsNone(money.search(text), f"{key} carries a $ amount")
            self.assertIsNone(ladder.search(text), f"{key} carries a catalog price")

    def test_reading_prompt_has_the_new_contract(self):
        fields = fixture_fields()
        reading = fields["reading_prompt"]
        persona = fields["persona_prompt"]
        for term in (
            "sin saludos",
            "solo digo «invertida» cuando lo está",
            "sin género conocido",
            "sin markdown",
            "nombro la carta una vez",
            "no anuncies",
            "límites",
        ):
            self.assertIn(term.lower(), reading.lower())
        self.assertNotIn("tendencia", reading.lower())
        for old in (
            "máximo un",
            "si nada cambia",
            "frase que se sostenga sola",
            "imagen:",
            "tensión:",
            "reencuadre:",
        ):
            self.assertNotIn(old.lower(), reading.lower())
        self.assertIn("En la venta, mensajes de una a tres frases", persona)
        self.assertIn("en la lectura, el formato", persona)

    def test_examples_prompt_is_seeded(self):
        prompt = Prompt.objects.get(key="reading.examples.marsella")
        prompts.validate_prompt("reading.examples.marsella", prompt.text)
        self.assertIn("Ejemplo bueno", prompt.text)
        self.assertIn("Ejemplo malo", prompt.text)

    def test_unknown_key_is_rejected(self):
        prompt = Prompt(key="no.existe", name="No", kind="persona", text="x")
        with self.assertRaises(ValidationError):
            prompt.full_clean()

    def test_persona_rejects_excess_words(self):
        text = "Identidad. " + "palabra " * 400
        with self.assertRaises(ValidationError):
            prompts.validate_prompt("agent.persona", text)

    def test_reading_rejects_announcement_phrases(self):
        text = fixture_fields()["reading_prompt"] + " la carta muestra"
        with self.assertRaises(ValidationError):
            prompts.validate_prompt("agent.reading", text)

    def test_prompt_clean_rejects_a_kind_mismatch(self):
        prompt = Prompt(
            key="agent.persona", name="Persona", kind="reading", text="x"
        )
        with self.assertRaises(ValidationError):
            prompt.full_clean()

    def test_save_keeps_a_version_per_text_change(self):
        prompt = Prompt.objects.create(
            key="qa.version",
            name="QA",
            kind="instruccion",
            text="v1",
        )
        self.assertEqual(prompt.versions.count(), 1)
        prompt.text = "v2"
        prompt.save()
        self.assertEqual(prompt.versions.count(), 2)

    def test_restore_copies_the_version_text(self):
        prompt = Prompt.objects.create(
            key="qa.version",
            name="QA",
            kind="instruccion",
            text="v1",
        )
        prompt.text = "v2"
        prompt.save()
        first = prompt.versions.filter(text="v1").first()
        prompt.restore(first)
        self.assertEqual(prompt.text, "v1")
        self.assertEqual(prompt.versions.count(), 3)

    def test_prompt_text_falls_back_to_the_agent(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="qa", name="QA", persona_prompt="persona", reading_prompt="lectura"
        )
        self.assertEqual(
            prompts.prompt_text("agent.persona", agent), "persona"
        )
        self.assertEqual(
            prompts.prompt_text("agent.reading", agent), "lectura"
        )

    def test_prompt_text_prefers_the_active_row(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="qa", name="QA", persona_prompt="persona", reading_prompt="lectura"
        )
        Prompt.objects.create(
            key="agent.persona",
            name="Persona",
            kind="persona",
            text="persona desde la DB",
        )
        self.assertEqual(
            prompts.prompt_text("agent.persona", agent), "persona desde la DB"
        )

    def test_prompt_text_returns_empty_for_an_unknown_key(self):
        self.assertEqual(prompts.prompt_text("no.existe"), "")

    def test_build_messages_uses_the_prompt_instructions(self):
        prompt = Prompt.objects.get(key="reading.instructions.questions")
        prompt.text = "CUSTOM INSTRUCTIONS"
        prompt.save()

        messages = reading.build_messages(
            "q", [CARD], "questions", prompt="P", catalog=CATALOG
        )

        self.assertIn("CUSTOM INSTRUCTIONS", messages[1]["content"])

    def test_build_messages_uses_the_prompt_voice(self):
        prompt = Prompt.objects.get(key="reading.voice.other_person")
        prompt.text = "CUSTOM VOICE"
        prompt.save()
        card = {**CARD, "position": "La otra persona"}

        messages = reading.build_messages(
            "q", [card], "narrative", prompt="P", catalog=CATALOG
        )

        self.assertIn("CUSTOM VOICE", messages[1]["content"])

    def test_build_messages_neutralizes_the_time_block(self):
        messages = reading.build_messages(
            reading.TIME_QUESTION, [CARD], "questions", prompt="P", catalog=CATALOG
        )
        user = messages[1]["content"]

        self.assertIn("Pregunta: Lectura del bloque de tiempo", user)
        self.assertIn("Instrucción del bloque de tiempo:", user)
        self.assertNotIn("Pregunta: Explica", user)

    def test_build_messages_neutralizes_the_time_block_in_history(self):
        messages = reading.build_messages(
            "q",
            [CARD],
            "questions",
            prompt="P",
            history=[{"question": reading.TIME_QUESTION, "bubbles": ["x"]}],
            catalog=CATALOG,
        )
        user = messages[1]["content"]

        self.assertIn("Pregunta anterior: Lectura del bloque de tiempo", user)
        self.assertNotIn("Pregunta anterior: Explica", user)


class PromptCommandTests(TestCase):
    def _dump(self, path):
        call_command("seed_agent", verbosity=0)
        call_command("dump_prompts", output=str(path), stdout=StringIO())
        return json.loads(path.read_text(encoding="utf-8"))

    def _write(self, path, rows):
        path.write_text(
            json.dumps(rows, ensure_ascii=False), encoding="utf-8"
        )

    def test_dump_prompts_writes_the_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.json"
            rows = self._dump(path)

        self.assertEqual(len(rows), len(prompts.PROMPT_RULES))
        self.assertEqual(
            {row["key"] for row in rows}, set(prompts.PROMPT_RULES)
        )
        persona = next(row for row in rows if row["key"] == "agent.persona")
        self.assertTrue(persona["text"])

    def test_sync_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.json"
            rows = self._dump(path)
            for row in rows:
                if row["key"] == "reading.instructions.time":
                    row["text"] = "pasado, presente y futuro"
            self._write(path, rows)
            before = Prompt.objects.get(
                key="reading.instructions.time"
            ).text
            out = StringIO()
            call_command("sync_prompts", str(path), stdout=out)

        self.assertIn("Dry-run", out.getvalue())
        self.assertEqual(
            Prompt.objects.get(key="reading.instructions.time").text, before
        )

    def test_sync_apply_updates_and_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.json"
            rows = self._dump(path)
            for row in rows:
                if row["key"] == "reading.instructions.time":
                    row["text"] = "pasado, presente y futuro"
            self._write(path, rows)
            out = StringIO()
            call_command("sync_prompts", str(path), apply=True, stdout=out)

        prompt = Prompt.objects.get(key="reading.instructions.time")
        self.assertEqual(prompt.text, "pasado, presente y futuro")
        self.assertEqual(prompt.versions.count(), 2)
        self.assertIn("actualizado", out.getvalue())

    def test_sync_apply_creates_a_missing_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.json"
            rows = self._dump(path)
            Prompt.objects.filter(key="reading.voice.toward").delete()
            call_command(
                "sync_prompts", str(path), apply=True, stdout=StringIO()
            )

        self.assertTrue(
            Prompt.objects.filter(key="reading.voice.toward").exists()
        )

    def test_sync_rejects_an_invalid_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prompts.json"
            rows = self._dump(path)
            for row in rows:
                if row["key"] == "reading.instructions.time":
                    row["text"] = "x"
            self._write(path, rows)
            before = Prompt.objects.get(
                key="reading.instructions.time"
            ).text
            with self.assertRaises(CommandError):
                call_command(
                    "sync_prompts", str(path), apply=True, stdout=StringIO()
                )

        self.assertEqual(
            Prompt.objects.get(key="reading.instructions.time").text, before
        )
