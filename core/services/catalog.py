"""The five services sold, as immutable code specs.

A service fixes how many questions it asks, which cards each reading draws and
the position of every card, plus the output kind the reading engine uses. No
database and no configuration (docs/plan-arquitectura.md §2).
"""

from dataclasses import dataclass

@dataclass(frozen=True)
class Service:
    slug: str
    name: str
    kind: str
    questions: int
    draws: tuple[tuple[str, ...], ...]


SERVICES = {
    "muestra": Service(
        slug="muestra",
        name="Muestra",
        kind="questions",
        questions=1,
        draws=(("la situación",),),
    ),
    "sino": Service(
        slug="sino",
        name="Sí o no",
        kind="binary",
        questions=3,
        draws=(("respuesta",), ("respuesta",), ("respuesta",)),
    ),
    "consulta": Service(
        slug="consulta",
        name="Consulta",
        kind="questions",
        questions=3,
        draws=(
            ("pasado", "presente", "futuro"),
            ("respuesta",),
            ("respuesta",),
        ),
    ),
    "larga": Service(
        slug="larga",
        name="Consulta larga",
        kind="questions",
        questions=5,
        draws=(
            ("pasado", "presente", "futuro"),
            ("respuesta",),
            ("respuesta",),
            ("respuesta",),
            ("respuesta",),
        ),
    ),
    "amor": Service(
        slug="amor",
        name="Lectura de amor",
        kind="narrative",
        questions=0,
        draws=(
            (
                "Tú en la relación",
                "La otra persona",
                "El vínculo",
                "Lo que no estás viendo",
                "El consejo",
                "Hacia dónde va",
            ),
        ),
    ),
}
