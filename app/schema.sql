-- Estado actual de cada sección
CREATE TABLE IF NOT EXISTS secciones (
    ciclo           TEXT    NOT NULL,
    nrc             TEXT    NOT NULL,
    clave           TEXT    NOT NULL,
    materia         TEXT    NOT NULL,
    seccion         TEXT,
    profesor        TEXT,
    cupo_total      INTEGER NOT NULL,
    cupo_disponible INTEGER NOT NULL,
    ultimo_delta    INTEGER NOT NULL DEFAULT 0,
    actualizado     TEXT    NOT NULL,
    horario         TEXT    NOT NULL DEFAULT '',
    PRIMARY KEY (ciclo, nrc)
);

-- Una fila por sección en cada consulta
CREATE TABLE IF NOT EXISTS historial (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT    NOT NULL,
    ciclo           TEXT    NOT NULL,
    nrc             TEXT    NOT NULL,
    clave           TEXT    NOT NULL,
    materia         TEXT    NOT NULL,
    profesor        TEXT,
    cupo_total      INTEGER NOT NULL,
    cupo_disponible INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_historial_nrc ON historial (ciclo, nrc, id);

CREATE TABLE IF NOT EXISTS watchlist (
    ciclo TEXT NOT NULL,
    nrc   TEXT NOT NULL,
    PRIMARY KEY (ciclo, nrc)
);
