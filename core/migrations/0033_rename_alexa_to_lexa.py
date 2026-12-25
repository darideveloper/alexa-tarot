"""Rename the seeded agent and live prompts from Alexa to Lexa.

Only live rows change: Agent slug/name and prompt fields, plus Prompt
names. Historical PromptVersion/AgentVersion snapshots keep their text.
Each changed text gets its version row, mirroring the models' save().
"""

import re

from django.db import migrations


def _swap(text, forward=True):
    if not text:
        return text
    if forward:
        text = re.sub(r"\bAlexa\b", "Lexa", text)
        return re.sub(r"\balexa\b", "lexa", text)
    text = re.sub(r"\bLexa\b", "Alexa", text)
    return re.sub(r"\blexa\b", "alexa", text)


def _rename(apps, forward=True):
    Agent = apps.get_model("core", "Agent")
    AgentVersion = apps.get_model("core", "AgentVersion")
    Prompt = apps.get_model("core", "Prompt")
    PromptVersion = apps.get_model("core", "PromptVersion")
    old_slug, new_slug = ("alexa", "lexa") if forward else ("lexa", "alexa")
    old_name, new_name = ("Alexa", "Lexa") if forward else ("Lexa", "Alexa")

    for agent in Agent.objects.filter(slug=old_slug):
        if Agent.objects.filter(slug=new_slug).exists():
            continue
        fields = {}
        new_persona = _swap(agent.persona_prompt, forward)
        new_reading = _swap(agent.reading_prompt, forward)
        if agent.name == old_name:
            fields["name"] = new_name
        fields["slug"] = new_slug
        if new_persona != agent.persona_prompt:
            fields["persona_prompt"] = new_persona
        if new_reading != agent.reading_prompt:
            fields["reading_prompt"] = new_reading
        Agent.objects.filter(pk=agent.pk).update(**fields)
        if "persona_prompt" in fields:
            AgentVersion.objects.create(agent_id=agent.pk, prompt=new_persona)

    for prompt in Prompt.objects.all():
        fields = {}
        new_name_value = _swap(prompt.name, forward)
        new_text = _swap(prompt.text, forward)
        if new_name_value != prompt.name:
            fields["name"] = new_name_value
        if new_text != prompt.text:
            fields["text"] = new_text
        if fields:
            Prompt.objects.filter(pk=prompt.pk).update(**fields)
            if "text" in fields:
                PromptVersion.objects.create(prompt_id=prompt.pk, text=new_text)


def forwards(apps, schema_editor):
    _rename(apps, forward=True)


def backwards(apps, schema_editor):
    _rename(apps, forward=False)


class Migration(migrations.Migration):
    dependencies = [("core", "0032_drop_binary_ab_prompt")]

    operations = [migrations.RunPython(forwards, backwards)]
