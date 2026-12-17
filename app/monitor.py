import asyncio
import logging
import math
import random
import time
from collections import deque

from fastapi import WebSocket

from . import db

log = logging.getLogger("uvicorn.error")


class Monitor:
    def __init__(self, cfg: dict, scraper):
        self.cfg, self.scraper = cfg, scraper
        self.clientes: set[WebSocket] = set()
        self.recientes: deque = deque(maxlen=30)  # alimenta el ticker
        self.errores: dict[str, str] = {}
        self.caido, self.fallos = False, 0
        self.cats = {m["clave"]: m["categoria"] for m in cfg["materias"]}

    def estado(self) -> dict:
        secs = db.snapshot(self.cfg["ciclo"], set(self.cats))
        for s in secs:
            s["categoria"] = self.cats[s["clave"]]
        return {
            "ciclo": self.cfg["ciclo"], "fuente": self.cfg["fuente"],
            "secciones": secs, "recientes": list(self.recientes),
            "errores": dict(self.errores), "categorias": list(dict.fromkeys(self.cats.values())),
            "turnos_registro": self.cfg.get("turnos_registro", []), "siiau_caido": self.caido, "fallos_consecutivos": self.fallos,
        }

    async def difundir(self, mensaje: dict) -> None:
        for ws in list(self.clientes):
            try:
                await asyncio.wait_for(ws.send_json(mensaje), 5)
            except Exception:
                self.clientes.discard(ws)

    async def ciclo_consulta(self) -> None:
        mock = self.cfg["fuente"] == "mock"
        cambios, red = [], 0
        materias = random.sample(self.cfg["materias"], len(self.cfg["materias"]))
        for i, materia in enumerate(materias):
            if i and not mock:
                await asyncio.sleep(random.uniform(*self.cfg["pausa_entre_materias_seg"]))
            clave = materia["clave"]
            try:
                secciones = await self.scraper.fetch(materia)
                cambios += await asyncio.to_thread(db.guardar, self.cfg["ciclo"], secciones)
                self.errores.pop(clave, None)
            except Exception as e:
                self.errores[clave] = str(e) or type(e).__name__
                if "Sin secciones" not in self.errores[clave]:
                    red += 1  # una clave sin oferta no es una caída de SIIAU
                log.warning("%s: %s", clave, self.errores[clave])
        self.caido = red >= max(1, math.ceil(len(materias) / 2))
        self.fallos = self.fallos + 1 if self.caido else 0
        self.recientes.extend(cambios)
        estado = await asyncio.to_thread(self.estado)
        await self.difundir({"tipo": "update", "cambios": cambios, **estado})

    async def run(self) -> None:
        llave = "intervalo_mock_seg" if self.cfg["fuente"] == "mock" else "intervalo_seg"
        while True:
            t0 = time.monotonic()
            try:
                await self.ciclo_consulta()
            except Exception:
                log.exception("Error en el ciclo")
                self.caido, self.fallos = True, self.fallos + 1
            # Jitter, descontando lo que tardó la ronda; backoff si SIIAU está caído
            espera = random.uniform(*self.cfg[llave]) * 2 ** min(self.fallos, 2)
            await asyncio.sleep(max(5, espera - (time.monotonic() - t0)))