import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .config import load_config
from .monitor import Monitor
from .scrapers import crear_scraper

cfg = load_config()
monitor = Monitor(cfg, crear_scraper(cfg))


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init(cfg["fuente"])
    tarea = asyncio.create_task(monitor.run())
    yield
    tarea.cancel()
    with suppress(asyncio.CancelledError):
        await tarea
    await monitor.scraper.close()


app = FastAPI(title="SIIAU Terminal", lifespan=lifespan)
app.mount("/sounds", StaticFiles(directory="static/sounds", check_dir=False), name="sounds")


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/api/snapshot")  # alternativa por polling
def snapshot():
    return monitor.estado()


@app.get("/api/historial/{nrc}")
def historial(nrc: str, limite: int = Query(500, ge=1, le=5000)):
    return db.historial(cfg["ciclo"], nrc, limite)


@app.get("/api/watchlist")
def ver_watchlist():
    return db.watchlist(cfg["ciclo"])


@app.put("/api/watchlist/{nrc}", status_code=204)
def agregar(nrc: str):
    db.marcar(cfg["ciclo"], nrc, True)


@app.delete("/api/watchlist/{nrc}", status_code=204)
def quitar(nrc: str):
    db.marcar(cfg["ciclo"], nrc, False)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        estado = await asyncio.to_thread(monitor.estado)
        await ws.send_json({"tipo": "snapshot", "cambios": [], **estado})
        monitor.clientes.add(ws)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        monitor.clientes.discard(ws)