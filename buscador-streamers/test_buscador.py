"""Pruebas sin internet y con datos inventados. Ejecutar: python -m unittest -v"""
import csv
import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

import buscador
import historial
import kick_api
import pais

BASE = datetime(2026, 1, 10, 2, 0, tzinfo=timezone.utc)  # 20:00 del día 9 en México


def stream(viewers=100, id=1, canal="prueba", titulo="Slots", descripcion="", inicio=None, etiquetas=""):
    return {"id": id, "canal": canal, "viewers": viewers, "titulo": titulo, "descripcion": descripcion,
            "etiquetas": etiquetas, "categoria": "Slots & Casino", "inicio": inicio or ""}


class Pais(unittest.TestCase):
    def caso(self, texto):
        return pais.clasificar([("título", texto)])[0]

    def test_con_evidencia(self):
        for t in ["Slots 🇲🇽", "Soy mexicano", "Directo desde CDMX", "Bono de 500 MXN", "Casino en México", "WhatsApp +52 55"]:
            self.assertEqual(self.caso(t), pais.MEXICO, t)

    def test_sin_evidencia(self):
        for t in ["", "Slots en español", "Bienvenidos raza", "New Mexico slots", "Nuevo México", "Guadalajara",
                  "No soy de México", "mxrider"]:
            self.assertEqual(self.caso(t), pais.POR_CONFIRMAR, t)

    def test_varios_paises_no_basta(self):
        lugar, evidencia = pais.clasificar([("descripción", "Código para México, Chile y Perú")])
        self.assertEqual(lugar, pais.POR_CONFIRMAR)
        self.assertIn("Chile", evidencia)


class Historial(unittest.TestCase):
    def setUp(self):
        self.db = historial.abrir(":memory:")
        self.addCleanup(self.db.close)

    def fila(self):
        filas = historial.resumen(self.db)
        self.assertEqual(len(filas), 1)
        return filas[0]

    def medir(self, *viewers_por_dia):
        for i, v in enumerate(viewers_por_dia):
            historial.guardar(self.db, [stream(v)], BASE + timedelta(days=i))

    def test_dos_dias_no_basta_y_tres_si(self):
        self.medir(50, 300)
        self.assertEqual(self.fila()["estado"], "en seguimiento")
        self.medir(50, 300, 100)
        self.assertEqual(self.fila()["estado"], "candidato")
        self.assertEqual(self.fila()["promedio_viewers"], 150)

    def test_fuera_de_rango(self):
        self.medir(49, 301, 100, 100)
        self.assertEqual(self.fila()["dias_en_rango"], 2)
        self.assertEqual(self.fila()["estado"], "en seguimiento")

    def test_tres_mediciones_el_mismo_dia_son_un_dia(self):
        for h in range(3):
            historial.guardar(self.db, [stream()], BASE + timedelta(hours=h))
        self.assertEqual((self.fila()["dias_vistos"], self.fila()["mediciones"]), (1, 3))

    def test_cruzar_medianoche_es_un_dia(self):
        inicio = "2026-01-10T04:00:00Z"  # 22:00 en México
        for h in (3, 6):                  # 23:00 y 02:00
            historial.guardar(self.db, [stream(inicio=inicio)], BASE + timedelta(hours=h))
        self.assertEqual(self.fila()["dias_vistos"], 1)

    def test_sin_duplicados(self):
        self.assertEqual(historial.guardar(self.db, [stream()], BASE), 1)
        self.assertEqual(historial.guardar(self.db, [stream()], BASE + timedelta(minutes=2)), 0)
        self.assertEqual(self.fila()["mediciones"], 1)

    def test_cambio_de_nombre_no_duplica_ni_borra_descripcion(self):
        historial.guardar(self.db, [stream(canal="viejo", descripcion="Hola")], BASE)
        historial.guardar(self.db, [stream(canal="nuevo")], BASE + timedelta(hours=1))
        self.assertEqual((self.fila()["canal"], self.fila()["descripcion"]), ("nuevo", "Hola"))

    def test_csv(self):
        historial.guardar(self.db, [stream(titulo="=IMPORTXML(1)", descripcion="uno\ndos, \"tres\" ñ")], BASE)
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "s.csv")
            historial.exportar(self.db, ruta)
            with open(ruta, encoding="utf-8-sig", newline="") as f:
                filas = list(csv.DictReader(f))
        self.assertEqual(filas[0]["ultimo_titulo"], "'=IMPORTXML(1)")
        self.assertEqual(filas[0]["descripcion"], 'uno dos, "tres" ñ')


def crudo(id, viewers):
    """Un stream con la forma que documenta Kick."""
    return {"broadcaster_user": {"id": id, "username": f"c{id}"}, "channel": {"slug": f"c{id}"},
            "category": {"id": 28, "name": "Slots"}, "title": "Slots 🇲🇽", "language_code": "es-MX" if id % 2 else "es", "tags": ["bonos"],
            "started_at": "2026-01-10T01:00:00Z", "viewer_count": viewers}


class KickFalso:
    """Imita a Kick: 120 streams en páginas de 100, con uno repetido entre páginas."""
    def __init__(self):
        self.peticiones = []

    def open(self, p, timeout):
        self.peticiones.append(p)
        url = urllib.parse.urlparse(p.full_url)
        q = urllib.parse.parse_qs(url.query)
        if url.path == "/oauth/token":
            r = {"access_token": "t"}
        elif url.path.endswith("/v2/categories"):
            r = {"data": [{"id": 28, "name": "Slots & Casino", "tags": ["Gambling"]},
                          {"id": 5, "name": "Casino Simulator", "tags": ["Simulator"]}]}
        elif url.path.endswith("/v2/livestreams"):
            assert q["category_id"] == ["28"]  # el videojuego queda fuera
            if "cursor" in q:
                ingles = {**crudo(999, 100), "language_code": "en"}
                r = {"data": [crudo(i, i) for i in range(100, 121)] + [ingles], "pagination": {"next_cursor": ""}}
            else:
                r = {"data": [crudo(i, i) for i in range(1, 101)], "pagination": {"next_cursor": "abcd"}}
        else:
            ids = q["broadcaster_user_id"]
            assert len(ids) <= 50
            r = {"data": [{"broadcaster_user_id": int(i), "channel_description": f"desc {i}"} for i in ids]}
        return io.BytesIO(json.dumps(r).encode())


class Api(unittest.TestCase):
    def correr(self, *argumentos):
        self.kick = KickFalso()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(kick_api, "_cliente", self.kick), \
                mock.patch.object(buscador, "RUTA_BD", os.path.join(d, "datos", "h.db")), \
                mock.patch.object(buscador, "RUTA_CSV", os.path.join(d, "datos", "s.csv")), \
                mock.patch.dict(os.environ, {"KICK_CLIENT_ID": "a", "KICK_CLIENT_SECRET": "b"}), \
                mock.patch("sys.stdout", io.TextIOWrapper(io.BytesIO(), "utf-8")):
            self.assertEqual(buscador.main(list(argumentos)), 0)
            with open(buscador.RUTA_CSV, encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))

    def test_recorre_paginas_sin_repetir(self):
        filas = self.correr()
        self.assertEqual(len(filas), 120)
        self.assertEqual(len({f["canal"] for f in filas}), 120)
        self.assertTrue(all(f["descripcion"].startswith("desc") for f in filas))

    def test_limite_10_prefiere_el_rango(self):
        filas = self.correr("--limite", "10")
        self.assertEqual(len(filas), 10)
        self.assertTrue(all(50 <= int(f["ultimos_viewers"]) <= 300 for f in filas))

    def test_solo_lee_y_solo_habla_con_kick(self):
        self.correr()
        for p in self.kick.peticiones:
            self.assertIn(p.host, ("id.kick.com", "api.kick.com"))
            if p.full_url != kick_api.URL_TOKEN:
                self.assertEqual(p.get_method(), "GET")

    def test_reintenta_si_hay_limite_de_velocidad(self):
        cliente = mock.Mock()
        cliente.open.side_effect = [
            urllib.error.HTTPError("u", 429, "", {"Retry-After": "7"}, io.BytesIO(b"")),
            io.BytesIO(b'{"data": []}')]
        with mock.patch.object(kick_api, "_cliente", cliente), mock.patch.object(kick_api.time, "sleep") as dormir:
            self.assertEqual(kick_api._get("t", "/v2/livestreams", {}), {"data": []})
        dormir.assert_called_once_with(7)

    def test_lee_env(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, clear=True):
            ruta = os.path.join(d, ".env")
            with open(ruta, "w", encoding="utf-8-sig") as f:
                f.write('KICK_CLIENT_ID="uno"\n# nota=1\nKICK_CLIENT_SECRET = dos=\n')
            self.assertEqual(buscador.leer_claves(ruta), ["uno", "dos="])


if __name__ == "__main__":
    unittest.main()
