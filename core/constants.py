"""Closed vocabularies shared by the deck models, the seed and the services.

`core/services/deck.py` imports the models once the deck lives in the database,
so the shared tuples cannot stay in that module without a cycle.
"""

SUITS = ("bastos", "copas", "espadas", "oros")
RANKS = (
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "09",
    "10",
    "sota",
    "caballo",
    "reina",
    "rey",
)
LEANS = ("si", "no", "depende")

TOTAL_CARDS = 78
MAJOR_CARDS = 22
SUIT_CARDS = 14
