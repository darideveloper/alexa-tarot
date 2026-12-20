"""Seed the forced-verdict binary instruction used by the lab A/B toggle."""

from django.db import migrations

from core.services.prompts import DEFAULTS, PROMPT_RULES


def seed_binary_ab(apps, schema_editor):
    Prompt = apps.get_model("core", "Prompt")
    PromptVersion = apps.get_model("core", "PromptVersion")
    rule = PROMPT_RULES["reading.instructions.binary_ab"]
    prompt, created = Prompt.objects.get_or_create(
        key="reading.instructions.binary_ab",
        defaults={
            "name": rule.name,
            "kind": rule.kind,
            "text": DEFAULTS.get("reading.instructions.binary_ab", ""),
            "active": True,
        },
    )
    if created and prompt.text:
        PromptVersion.objects.create(prompt=prompt, text=prompt.text)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0029_deck_glosses_tone"),
    ]

    operations = [
        migrations.RunPython(seed_binary_ab, migrations.RunPython.noop),
    ]
