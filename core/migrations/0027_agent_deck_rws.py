"""Point the seeded agents at the Rider-Waite-Smith deck.

0025 backfilled every agent to `marsella` because that is what existed. The
project default is now `rws`; an operator can switch an agent back in the admin.
"""

from django.db import migrations


def set_rws(apps, schema_editor):
    Deck = apps.get_model("core", "Deck")
    Agent = apps.get_model("core", "Agent")
    rws = Deck.objects.filter(slug="rws").first()
    if rws is None:
        return
    Agent.objects.filter(slug="alexa").update(deck=rws)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0026_seed_rws"),
    ]

    operations = [
        migrations.RunPython(set_rws, migrations.RunPython.noop),
    ]
