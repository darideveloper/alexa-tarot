"""Split the deck into decks: a `Deck` row owns its cards.

`marsella` keeps the seeded cards (0010 and the content migrations); `rws`
arrives empty and is filled by 0025. A card slug is unique inside its deck.
"""

import django.db.models.deletion
from django.db import migrations, models


def split(apps, schema_editor):
    Deck = apps.get_model("core", "Deck")
    DeckCard = apps.get_model("core", "DeckCard")
    marsella, _ = Deck.objects.get_or_create(
        slug="marsella", defaults={"name": "Tarot de Marsella"}
    )
    Deck.objects.get_or_create(slug="rws", defaults={"name": "Rider-Waite-Smith"})
    DeckCard.objects.filter(deck__isnull=True).update(deck=marsella)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0023_deck_visual_positions"),
    ]

    operations = [
        migrations.CreateModel(
            name="Deck",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "slug",
                    models.SlugField(
                        help_text="No cambia nunca: las lecturas guardadas lo citan.",
                        unique=True,
                        verbose_name="identificador",
                    ),
                ),
                ("name", models.CharField(max_length=80, verbose_name="nombre")),
                ("description", models.TextField(blank=True, verbose_name="nota")),
                (
                    "active",
                    models.BooleanField(
                        default=True,
                        help_text="Una baraja inactiva no se ofrece.",
                        verbose_name="activa",
                    ),
                ),
            ],
            options={
                "verbose_name": "baraja",
                "verbose_name_plural": "barajas",
                "ordering": ["id"],
            },
        ),
        migrations.AddField(
            model_name="deckcard",
            name="deck",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="cards",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
        migrations.RunPython(split, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="deckcard",
            name="deck",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="cards",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
        migrations.AlterField(
            model_name="deckcard",
            name="slug",
            field=models.SlugField(
                help_text="No cambia nunca: las lecturas guardadas lo citan.",
                verbose_name="identificador",
            ),
        ),
        migrations.AddConstraint(
            model_name="deckcard",
            constraint=models.UniqueConstraint(
                fields=("deck", "slug"), name="deck_card_slug_unique"
            ),
        ),
    ]
