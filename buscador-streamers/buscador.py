"""Buscador de streamers de slots/casino en español para LTM Partners.

  python buscador.py               busca, guarda el historial y exporta el CSV
  python buscador.py --limite 10   lo mismo, con 10 canales (para probar)
  python buscador.py --exportar    solo rehace el CSV, sin consultar a Kick

No envía mensajes a nadie: solo lee datos públicos.
"""
import argparse
import os
import sqlite3
import sys
from collections import Counter

import historial
import kick_api

CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA_ENV = os.path.join(CARPETA, ".env")
RUTA_BD = os.path.join(CARPETA, "datos", "historial.db")
RUTA_CSV = os.path.join(CARPETA, "datos", "streamers.csv")

PALABRAS_CATEGORIA = ["slots", "casino"]
IDIOMA = "es"


def leer_claves(ruta=RUTA_ENV):
    valores = {}
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8-sig") as f:
            for linea in f:
                nombre, igual, valor = linea.partition("=")
                if igual and not nombre.strip().startswith("#"):
                    valores[nombre.strip()] = valor.strip().strip("\"'")
    elif os.path.exists(ruta + ".txt"):
        raise kick_api.ErrorKick("Tu archivo se llama .env.txt. Cámbiale el nombre a .env (sin .txt).")
    claves = [os.environ.get(n) or valores.get(n) for n in ("KICK_CLIENT_ID", "KICK_CLIENT_SECRET")]
    if not all(claves):
        raise kick_api.ErrorKick("Faltan las claves. Copia .env.example como .env y complétalo (ver README.md).")
    return claves


def elegir(streams, limite):
    """Para una prueba corta, primero los canales que están dentro del rango buscado."""
    en_rango = lambda s: historial.VIEWERS_MIN <= s["viewers"] <= historial.VIEWERS_MAX
    return sorted(streams, key=lambda s: (not en_rango(s), -s["viewers"]))[:limite]


def buscar(token, db, limite=None):
    categorias = kick_api.categorias(token, PALABRAS_CATEGORIA)
    if not categorias:
        raise kick_api.ErrorKick("Kick no devolvió ninguna categoría de slots o casino.")
    print("Categorías:", ", ".join(categorias.values()))
    streams = kick_api.streams_en_vivo(token, categorias, IDIOMA)
    print(f"Streams en vivo en español: {len(streams)}")
    if limite:
        streams = elegir(streams, limite)
        print(f"Modo prueba: se guardan {len(streams)}")
    kick_api.agregar_descripciones(token, streams)
    print(f"Mediciones nuevas guardadas: {historial.guardar(db, streams)}")


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Buscador de streamers de slots/casino en español (solo lectura).")
    p.add_argument("--limite", type=int, metavar="N", help="guardar solo N canales, para probar")
    p.add_argument("--exportar", action="store_true", help="rehacer el CSV sin consultar a Kick")
    a = p.parse_args(argumentos)
    if a.limite is not None and a.limite < 1:
        p.error("--limite debe ser 1 o más")
    sys.stdout.reconfigure(errors="replace")  # la consola de Windows no muestra todos los símbolos
    try:
        db = historial.abrir(RUTA_BD)
        try:
            if not a.exportar:
                buscar(kick_api.pedir_token(*leer_claves()), db, a.limite)
            filas = historial.exportar(db, RUTA_CSV)
        finally:
            db.close()
    except (kick_api.ErrorKick, sqlite3.Error) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    except PermissionError:
        print("ERROR: no se pudo escribir el CSV. Si lo tienes abierto en Excel, ciérralo y usa --exportar.",
              file=sys.stderr)
        return 1
    candidatos = sum(f["estado"] == "candidato" for f in filas)
    con_telegram = sum(bool(f["telegram"]) for f in filas)
    print(f"Canales en el historial: {len(filas)} | candidatos: {candidatos} | con Telegram: {con_telegram}")
    print("País:", ", ".join(f"{p} {n}" for p, n in Counter(f["pais"] for f in filas).most_common()))
    print(f"CSV: {RUTA_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
