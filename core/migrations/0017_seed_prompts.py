from django.db import migrations

from core.services.prompts import DEFAULTS, PROMPT_RULES


def seed_prompts(apps, schema_editor):
    Prompt = apps.get_model("core", "Prompt")
    PromptVersion = apps.get_model("core", "PromptVersion")
    Agent = apps.get_model("core", "Agent")
    agent = Agent.objects.first()

    for key, rule in PROMPT_RULES.items():
        if key in ("agent.persona", "agent.reading"):
            if agent is None:
                continue
            text = (
                agent.persona_prompt
                if key == "agent.persona"
                else agent.reading_prompt
            )
        else:
            text = DEFAULTS.get(key, "")

        prompt, created = Prompt.objects.get_or_create(
            key=key,
            defaults={
                "name": rule.name,
                "kind": rule.kind,
                "text": text,
                "active": True,
            },
        )
        if created and prompt.text:
            PromptVersion.objects.create(prompt=prompt, text=prompt.text)


class Migration(migrations.Migration):
    dependencies = [("core", "0016_prompt_promptversion")]

    operations = [migrations.RunPython(seed_prompts, migrations.RunPython.noop)]
