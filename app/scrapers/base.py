from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Seccion:
    nrc: str
    clave: str
    materia: str
    seccion: str
    profesor: str
    cupo_total: int
    cupo_disponible: int
    horario: str = ""


class Scraper(Protocol):
    async def fetch(self, materia: dict) -> list[Seccion]: ...
    async def close(self) -> None: ...
