"""Remove the binary A/B prompt: the forced verdict is the only binary path."""

from django.db import migrations


def drop_binary_ab(apps, schema_editor):
    Prompt = apps.get_model("core", "Prompt")
    Prompt.objects.filter(key="reading.instructions.binary_ab").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0031_reading_synthesis"),
    ]

    operations = [
        migrations.RunPython(drop_binary_ab, migrations.RunPython.noop),
    ]
