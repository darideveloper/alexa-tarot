"""The seed catalog of sellable products: the single source for initial prices.

Rows seeded from here live in `Product` and stay editable in the admin; the
runtime reads prices from the database, never from this module. Every price
ends in 5 (enforced by `Product.clean()` and by the catalog tests).
"""

from decimal import Decimal

PRODUCT_CATALOG = (
    {
        "slug": "una-pregunta",
        "name": "Una pregunta",
        "spread_slug": "una-pregunta",
        "price": Decimal("45"),
        "intake": ["nombre", "pregunta"],
        "description": (
            "Una pregunta puntual en una sola carta: qué muestra, qué está "
            "pasando en tu situación y una orientación sobre qué hacer."
        ),
    },
    {
        "slug": "sino",
        "name": "Sí o no",
        "spread_slug": "sino",
        "price": Decimal("125"),
        "intake": ["nombre", "3 preguntas cerradas"],
        "description": (
            "Tres preguntas cerradas de sí o no, una carta por pregunta, con "
            "veredicto (sí, no por ahora o todavía no) y su explicación: qué "
            "favorece, qué bloquea y qué puedes hacer."
        ),
    },
    {
        "slug": "consulta",
        "name": "Consulta",
        "spread_slug": "consulta",
        "price": Decimal("195"),
        "intake": ["nombre", "fecha de nacimiento", "3 preguntas"],
        "description": (
            "Lectura completa de tu momento en tres cartas (pasado, presente "
            "y futuro) más una carta por cada una de tus 3 preguntas."
        ),
    },
    {
        "slug": "larga",
        "name": "Consulta larga",
        "spread_slug": "larga",
        "price": Decimal("295"),
        "intake": ["nombre", "fecha de nacimiento", "5 preguntas"],
        "description": (
            "La lectura completa para 5 preguntas: tu pasado, presente y "
            "futuro más una carta por pregunta. La opción más completa, "
            "ideal para varios temas o para profundizar en uno solo."
        ),
    },
    {
        "slug": "amor",
        "name": "Lectura de amor",
        "spread_slug": "amor",
        "price": Decimal("395"),
        "intake": ["nombre", "fecha de nacimiento", "situación", "1 pregunta"],
        "description": (
            "La historia completa de tu relación en 6 cartas: tú, la otra "
            "persona, el vínculo, lo que no estás viendo, un consejo y "
            "hacia dónde va ahora."
        ),
    },
)
