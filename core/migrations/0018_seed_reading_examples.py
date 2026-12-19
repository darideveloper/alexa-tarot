from django.db import migrations

from core.services.prompts import DEFAULTS, PROMPT_RULES


def seed_examples(apps, schema_editor):
    Prompt = apps.get_model("core", "Prompt")
    PromptVersion = apps.get_model("core", "PromptVersion")
    key = "reading.examples.marsella"
    rule = PROMPT_RULES.get(key)
    if rule is None:
        return
    prompt, created = Prompt.objects.get_or_create(
        key=key,
        defaults={
            "name": rule.name,
            "kind": rule.kind,
            "text": DEFAULTS[key],
            "active": True,
        },
    )
    if created and prompt.text:
        PromptVersion.objects.create(prompt=prompt, text=prompt.text)


class Migration(migrations.Migration):
    dependencies = [("core", "0017_seed_prompts")]

    operations = [migrations.RunPython(seed_examples, migrations.RunPython.noop)]
