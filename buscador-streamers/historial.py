"""Historial en SQLite (un solo archivo, sin instalar nada) y exportación a CSV."""
import csv
import os
import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone

import contactos
import pais

VIEWERS_MIN, VIEWERS_MAX, DIAS_MIN = 50, 300, 3
MINUTOS_BLOQUE = 10                       # dos búsquedas en el mismo bloque cuentan una vez
HORA_MEXICO = timezone(timedelta(hours=-6))  # Ciudad de México, sin horario de verano desde 2022

ESQUEMA = """
CREATE TABLE IF NOT EXISTS canales (
  id INTEGER PRIMARY KEY,          -- id de Kick: no cambia aunque el canal cambie de nombre
  canal TEXT NOT NULL,
  descripcion TEXT NOT NULL DEFAULT '',
  primera_vez TEXT NOT NULL,
  ultima_vez TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS registros (
  canal_id INTEGER NOT NULL REFERENCES canales(id),
  bloque INTEGER NOT NULL,         -- tramo de 10 minutos
  fecha TEXT NOT NULL,             -- momento de la medición (UTC)
  dia TEXT NOT NULL,               -- día en que EMPEZÓ el stream (hora de México)
  viewers INTEGER NOT NULL,
  titulo TEXT NOT NULL DEFAULT '',
  etiquetas TEXT NOT NULL DEFAULT '',
  categoria TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (canal_id, bloque)   -- impide duplicados
);
"""

COLUMNAS = ["canal", "enlace", "estado", "pais", "telegram", "otros_contactos", "promedio_viewers",
            "min_viewers", "max_viewers", "ultimos_viewers", "dias_en_rango", "dias_vistos", "mediciones",
            "evidencia_pais", "ultimo_titulo", "descripcion", "primera_fecha", "ultima_fecha"]


def abrir(ruta):
    carpeta = os.path.dirname(ruta)
    if carpeta:
        os.makedirs(carpeta, exist_ok=True)
    db = sqlite3.connect(ruta)
    db.row_factory = sqlite3.Row
    db.executescript(ESQUEMA)
    return db


def dia_del_stream(inicio, ahora):
    """Usa la fecha de inicio para que un stream que cruza la medianoche cuente como un solo día."""
    try:
        momento = datetime.fromisoformat((inicio or "").replace("Z", "+00:00"))
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=timezone.utc)
        if momento.year < 2020:           # fecha vacía de la API (año 0001)
            momento = ahora
    except ValueError:
        momento = ahora
    return momento.astimezone(HORA_MEXICO).date().isoformat()


def guardar(db, streams, ahora=None):
    """Guarda una búsqueda completa. Devuelve cuántas mediciones eran nuevas."""
    ahora = ahora or datetime.now(timezone.utc)
    fecha = ahora.strftime("%Y-%m-%dT%H:%M:%SZ")
    bloque = int(ahora.timestamp()) // (MINUTOS_BLOQUE * 60)
    nuevos = 0
    with db:                              # todo o nada: si algo falla, no queda a medias
        for s in streams:
            db.execute(
                """INSERT INTO canales VALUES (?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET canal=excluded.canal, ultima_vez=excluded.ultima_vez,
                     descripcion=CASE WHEN excluded.descripcion<>'' THEN excluded.descripcion
                                      ELSE canales.descripcion END""",
                (s["id"], s["canal"], s["descripcion"], fecha, fecha))
            nuevos += db.execute(
                "INSERT OR IGNORE INTO registros VALUES (?,?,?,?,?,?,?,?)",
                (s["id"], bloque, fecha, dia_del_stream(s["inicio"], ahora), s["viewers"],
                 s["titulo"], s["etiquetas"], s["categoria"])).rowcount
    return nuevos


def resumen(db):
    """Una fila por canal, con candidatos primero."""
    filas = []
    for c in db.execute("SELECT * FROM canales"):
        regs = db.execute("SELECT * FROM registros WHERE canal_id=? ORDER BY fecha DESC", (c["id"],)).fetchall()
        if not regs:
            continue
        por_dia = {}
        for r in regs:
            por_dia.setdefault(r["dia"], []).append(r["viewers"])
        # Un día cuenta si el PROMEDIO de ese día está en el rango, no un pico suelto.
        en_rango = sum(VIEWERS_MIN <= sum(v) / len(v) <= VIEWERS_MAX for v in por_dia.values())
        viewers = [r["viewers"] for r in regs]
        textos = [("descripción", c["descripcion"])]
        for r in regs:
            textos += [(f"título {r['dia']}", r["titulo"]), (f"etiquetas {r['dia']}", r["etiquetas"])]
        textos = list(dict.fromkeys(textos))
        lugar, evidencia = pais.clasificar(textos, c["canal"])
        escritos = [t for _, t in textos]
        filas.append({
            "canal": c["canal"], "enlace": f"https://kick.com/{c['canal']}",
            "estado": "candidato" if en_rango >= DIAS_MIN else "en seguimiento",
            "dias_en_rango": en_rango, "dias_vistos": len(por_dia), "mediciones": len(regs),
            # Entero: con configuración chilena, Sheets puede leer "12.5" como fecha.
            "promedio_viewers": round(sum(viewers) / len(viewers)),
            "min_viewers": min(viewers), "max_viewers": max(viewers), "ultimos_viewers": viewers[0],
            "pais": lugar, "evidencia_pais": evidencia,
            "telegram": contactos.telegram(escritos), "otros_contactos": contactos.otros(escritos),
            "ultimo_titulo": regs[0]["titulo"], "descripcion": c["descripcion"], "primera_fecha": min(por_dia), "ultima_fecha": max(por_dia),
        })
    # Un mismo Telegram en varios canales suele ser del casino y no del streamer.
    veces = Counter(f["telegram"].lower() for f in filas if f["telegram"])
    for f in filas:
        if veces[f["telegram"].lower()] > 1:
            f["telegram"] += f" (repetido en {veces[f['telegram'].lower()]} canales)"
    filas.sort(key=lambda f: (f["estado"] != "candidato", -f["dias_en_rango"], -f["promedio_viewers"], f["canal"]))
    return filas


def _celda(valor):
    if not isinstance(valor, str):
        return valor
    valor = " ".join(valor.split())       # sin saltos de línea dentro de la celda
    # Los títulos los escriben terceros: así Sheets no los ejecuta como fórmula.
    return "'" + valor if valor[:1] in ("=", "+", "-", "@") else valor


def exportar(db, ruta):
    filas = resumen(db)
    temporal = ruta + ".tmp"
    with open(temporal, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLUMNAS)
        w.writeheader()
        w.writerows({k: _celda(v) for k, v in fila.items()} for fila in filas)
    os.replace(temporal, ruta)
    return filas
