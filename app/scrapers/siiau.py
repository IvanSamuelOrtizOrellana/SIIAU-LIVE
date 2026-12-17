"""Scraper de la Oferta Académica pública. Único módulo que conoce el HTML de SIIAU."""
import httpx
from bs4 import BeautifulSoup

from .base import Seccion

URL = "http://consulta.siiau.udg.mx/wco/sspseca.consulta_oferta"


def _texto(nodo) -> str:
    return " ".join(nodo.get_text(" ", strip=True).split())


def _horario(celda) -> str:
    sesiones = []
    for tr in celda.find_all("tr"):
        c = [_texto(td) for td in tr.find_all("td", recursive=False)]
        if len(c) < 5:
            continue
        dias = "".join(x for x in c[2] if x.isalpha())  # ". M . J . ." -> "MJ"
        hora = c[1]
        if len(hora) == 9 and hora[4] == "-":
            hora = f"{hora[:2]}:{hora[2:4]}-{hora[5:7]}:{hora[7:]}"
        sesiones.append(" ".join(p for p in (dias, hora, c[3], c[4]) if p))
    return " / ".join(sesiones)


def _profesor(celda) -> str:
    nombres = []
    for tr in celda.find_all("tr"):
        c = tr.find_all("td", recursive=False)
        if len(c) >= 2 and _texto(c[-1]) not in nombres:
            nombres.append(_texto(c[-1]))
    return " / ".join(n for n in nombres if n) or "POR ASIGNAR"


class SiiauScraper:
    def __init__(self, ciclo: str, centro: str):
        self.ciclo, self.centro = ciclo, centro
        self.http = httpx.AsyncClient(timeout=20, follow_redirects=True,
                                      headers={"User-Agent": "monitor-cupos-local/1.0"})

    def parse(self, html: str, materia: dict) -> list[Seccion]:
        if "Consulta de Oferta" not in html:
            raise ValueError("SIIAU devolvió una página inesperada")
        clave = materia["clave"].upper()
        salida = []
        for tr in BeautifulSoup(html, "html.parser").find_all("tr"):
            # Solo hijos directos: las filas de horario/profesor no cumplen esto
            c = tr.find_all("td", recursive=False)
            if len(c) < 9:
                continue
            nrc = _texto(c[0])
            if not nrc.isdigit() or _texto(c[1]).upper() != clave:
                continue
            salida.append(Seccion(
                nrc=nrc, clave=materia["clave"], materia=materia["nombre"],
                seccion=_texto(c[3]), profesor=_profesor(c[8]),
                cupo_total=int(_texto(c[5])), cupo_disponible=int(_texto(c[6])),
                horario=_horario(c[7]),
            ))
        if not salida:
            raise ValueError("Sin secciones (revisa clave y ciclo)")
        return salida

    async def fetch(self, materia: dict) -> list[Seccion]:
        r = await self.http.get(URL, params={
            "ciclop": self.ciclo, "cup": self.centro,
            "crsep": materia["clave"].upper(), "mostrarp": 500})
        r.raise_for_status()
        return self.parse(r.content.decode("latin-1"), materia)

    async def close(self) -> None:
        await self.http.aclose()
