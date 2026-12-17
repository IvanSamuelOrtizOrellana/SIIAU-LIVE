import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

_path = Path("data/cupos.db")


@contextmanager
def connect():
    con = sqlite3.connect(_path, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:  # commit o rollback
            yield con
    finally:
        con.close()


def init(fuente: str) -> None:
    global _path
    # Una base por fuente: el mock nunca se mezcla con datos reales
    _path = Path(f"data/cupos_{fuente}.db")
    _path.parent.mkdir(exist_ok=True)
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(schema)
        # Migración para bases creadas en la Fase 1
        if "horario" not in [c[1] for c in con.execute("PRAGMA table_info(secciones)")]:
            con.execute("ALTER TABLE secciones ADD COLUMN horario TEXT NOT NULL DEFAULT ''")


def guardar(ciclo: str, secciones: list) -> list[dict]:
    """Guarda una consulta y devuelve las secciones cuyo cupo cambió."""
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cambios = []
    with connect() as con:
        for s in secciones:
            prev = con.execute(
                "SELECT cupo_disponible, ultimo_delta FROM secciones WHERE ciclo=? AND nrc=?",
                (ciclo, s.nrc),
            ).fetchone()
            delta = s.cupo_disponible - prev["cupo_disponible"] if prev else 0
            fila = {**asdict(s), "ciclo": ciclo, "ts": ts,
                    "delta": delta or (prev["ultimo_delta"] if prev else 0)}
            con.execute(
                """INSERT INTO secciones (ciclo,nrc,clave,materia,seccion,profesor,
                       cupo_total,cupo_disponible,ultimo_delta,actualizado,horario)
                   VALUES (:ciclo,:nrc,:clave,:materia,:seccion,
                       :profesor,:cupo_total,:cupo_disponible,:delta,:ts,:horario)
                   ON CONFLICT (ciclo, nrc) DO UPDATE SET
                       clave=:clave, materia=:materia, seccion=:seccion, profesor=:profesor, horario=:horario,
                       cupo_total=:cupo_total, cupo_disponible=:cupo_disponible,
                       ultimo_delta=:delta, actualizado=:ts""",
                fila,
            )
            con.execute(
                """INSERT INTO historial (ts,ciclo,nrc,clave,materia,profesor,cupo_total,cupo_disponible)
                   VALUES (:ts,:ciclo,:nrc,:clave,:materia,:profesor,:cupo_total,:cupo_disponible)""",
                fila,
            )
            if delta:
                cambios.append({
                    "ts": ts, "nrc": s.nrc, "clave": s.clave, "delta": delta,
                    "disponible": s.cupo_disponible,
                    "reabierto": prev["cupo_disponible"] <= 0 < s.cupo_disponible,
                    "murio": prev["cupo_disponible"] > 0 >= s.cupo_disponible,
                    "profesor": s.profesor, "seccion": s.seccion, "materia": s.materia,
                    "cupo_total": s.cupo_total,
                })
    return cambios


def snapshot(ciclo: str, claves: set[str], puntos: int = 60) -> list[dict]:
    with connect() as con:
        filas = con.execute(
            "SELECT * FROM secciones WHERE ciclo=? ORDER BY clave, seccion", (ciclo,)
        ).fetchall()
        salida = []
        for f in filas:
            if f["clave"] not in claves:
                continue
            hist = con.execute(
                "SELECT cupo_disponible FROM historial WHERE ciclo=? AND nrc=? ORDER BY id DESC LIMIT ?",
                (ciclo, f["nrc"], puntos),
            ).fetchall()
            d = f["ultimo_delta"]
            tendencia = ("agotado" if f["cupo_disponible"] <= 0
                         else "subio" if d > 0 else "bajo" if d < 0 else "igual")
            salida.append({**dict(f), "tendencia": tendencia,
                           "sparkline": [h[0] for h in reversed(hist)]})
    return salida


def historial(ciclo: str, nrc: str, limite: int) -> list[dict]:
    with connect() as con:
        filas = con.execute(
            "SELECT ts, cupo_total, cupo_disponible FROM historial "
            "WHERE ciclo=? AND nrc=? ORDER BY id DESC LIMIT ?",
            (ciclo, nrc, limite),
        ).fetchall()
    return [dict(f) for f in reversed(filas)]


def watchlist(ciclo: str) -> list[str]:
    with connect() as con:
        return [r[0] for r in con.execute("SELECT nrc FROM watchlist WHERE ciclo=?", (ciclo,))]


def marcar(ciclo: str, nrc: str, activo: bool) -> None:
    sql = ("INSERT OR IGNORE INTO watchlist VALUES (?,?)" if activo
           else "DELETE FROM watchlist WHERE ciclo=? AND nrc=?")
    with connect() as con:
        con.execute(sql, (ciclo, nrc))
