from django.db import migrations


def rename_muestra_spread(apps, schema_editor):
    Spread = apps.get_model("core", "Spread")
    Spread.objects.filter(slug="muestra").update(
        slug="una-pregunta", name="Una pregunta"
    )


def restore_muestra_spread(apps, schema_editor):
    Spread = apps.get_model("core", "Spread")
    Spread.objects.filter(slug="una-pregunta").update(slug="muestra", name="Muestra")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0039_remove_spread_one_sample_spread_and_more"),
    ]

    operations = [
        migrations.RunPython(rename_muestra_spread, restore_muestra_spread),
    ]
