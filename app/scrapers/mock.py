import random
import zlib
from dataclasses import replace

from .base import Seccion

# Nombres ficticios
PROFESORES = ["DEMO LOPEZ, ANA", "DEMO RAMIREZ, LUIS", "DEMO TORRES, SOFIA",
              "DEMO NAVARRO, IVAN", "DEMO CASTRO, ELENA", "DEMO MENDOZA, RAUL"]


class MockScraper:
    def __init__(self):
        self._datos: dict[str, list[Seccion]] = {}

    def _crear(self, m: dict) -> list[Seccion]:
        rng = random.Random(m["clave"])  # NRC estables entre reinicios
        base = 100000 + zlib.crc32(m["clave"].encode()) % 89000 * 10
        salida = []
        for i in range(rng.randint(2, 4)):
            total = rng.choice([25, 30, 35, 40])
            disponible = 0 if i == 0 else rng.randint(1, total // 2)
            salida.append(Seccion(str(base + i), m["clave"], m["nombre"], f"D{i + 1:02d}",
                                  rng.choice(PROFESORES), total, disponible,
                                  rng.choice(["LI 07:00-08:55", "MJ 11:00-12:55", "V 09:00-12:55"])))
        return salida

    def _mover(self, s: Seccion) -> Seccion:
        if random.random() > 0.15:
            return s
        delta = random.choice([1, 2] if s.cupo_disponible == 0 else [-2, -1, -1, 1])
        nuevo = max(0, min(s.cupo_total, s.cupo_disponible + delta))
        return replace(s, cupo_disponible=nuevo)

    async def fetch(self, materia: dict) -> list[Seccion]:
        clave = materia["clave"]
        if clave in self._datos:
            self._datos[clave] = [self._mover(s) for s in self._datos[clave]]
        else:
            self._datos[clave] = self._crear(materia)
        return self._datos[clave]

    async def close(self) -> None:
        pass
