"""Seed the forced-verdict binary instruction used by the lab A/B toggle.

Frozen snapshot: the prompt pack is read from literals, not live code, so the
migration still applies on a fresh database after the key leaves the catalog
(0032 removes the row again).
"""

from django.db import migrations

NAME = "Instrucciones · Sí o no (A/B forzada)"
TEXT = (
    'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
    '"burbujas": ["...", "..."]}. Normalmente 3-4 burbujas y 70-100 palabras, con una '
    "guía de unas 25 palabras por burbuja y sin markdown; si la interpretación da "
    "para más o para menos, no fuerces el largo. Abre nombrando el tema con un "
    "elemento visible de la carta en palabras simples, y di el veredicto en "
    "palabras integrado con el tema o la imagen en algún lugar de la lectura, sin "
    "dejarlo implícito; nunca el código interno ni una burbuja seca solo con el "
    "veredicto. Después traduce la imagen en lenguaje cotidiano y di qué se mueve; "
    "termina en la tendencia, sin ejercicio ni tarea. Usa exactamente uno de los "
    "cuatro veredictos, y que la frase coincida con el campo. La tendencia sale de "
    "la carta, favorable a lo que el cliente desea. Si es financiera, legal o "
    "médica, da la tendencia sin decir «firma/no firmes», «demanda/no demandes», "
    "«toma/no tomes»."
)


def seed_binary_ab(apps, schema_editor):
    Prompt = apps.get_model("core", "Prompt")
    PromptVersion = apps.get_model("core", "PromptVersion")
    prompt, created = Prompt.objects.get_or_create(
        key="reading.instructions.binary_ab",
        defaults={
            "name": NAME,
            "kind": "instruccion",
            "text": TEXT,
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
