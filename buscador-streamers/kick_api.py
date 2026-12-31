"""Cliente mínimo de la API oficial de Kick (docs.kick.com).

Solo LEE datos públicos: todas las consultas son GET. El único POST es para pedir el token.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

URL_TOKEN = "https://id.kick.com/oauth/token"
URL_API = "https://api.kick.com/public"
POR_PAGINA = 1000       # máximo de /v2/livestreams
CANALES_POR_CONSULTA = 50  # máximo de /v1/channels
REINTENTOS = 4


class ErrorKick(Exception):
    """Error explicado para la persona que usa el programa."""


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    """Evita que el token viaje a otro dominio si la respuesta redirige."""
    def redirect_request(self, *args):
        return None


_cliente = urllib.request.build_opener(_SinRedireccion)


def _pedir(peticion):
    peticion.add_header("User-Agent", "buscador-streamers/1.0")
    peticion.add_header("Accept", "application/json")
    for intento in range(1, REINTENTOS + 1):
        espera = 2 ** intento
        try:
            with _cliente.open(peticion, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detalle = e.read(300).decode("utf-8", "replace").strip()
            if e.code in (401, 403):
                raise ErrorKick(f"Kick rechazó las claves o el permiso ({e.code}). Revisa tu archivo .env. {detalle}") from None
            if e.code != 429 and e.code < 500:
                raise ErrorKick(f"Kick rechazó la consulta ({e.code}). {detalle}") from None
            motivo = f"Kick respondió {e.code}"
            aviso = e.headers.get("Retry-After", "")
            if aviso.isdigit():
                espera = min(int(aviso), 120)
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            motivo = f"No se pudo conectar con Kick ({e})"
        if intento < REINTENTOS:
            time.sleep(espera)
    raise ErrorKick(f"{motivo}. Se intentó {REINTENTOS} veces; prueba más tarde.")


def pedir_token(client_id, client_secret):
    cuerpo = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": client_id,
                                     "client_secret": client_secret}).encode()
    return _pedir(urllib.request.Request(URL_TOKEN, data=cuerpo, method="POST"))["access_token"]


def _get(token, ruta, parametros):
    url = f"{URL_API}{ruta}?{urllib.parse.urlencode(parametros, doseq=True)}"
    return _pedir(urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}, method="GET"))


def _paginas(token, ruta, parametros):
    cursor, vistos = "", set()
    while True:
        r = _get(token, ruta, {**parametros, **({"cursor": cursor} if cursor else {})})
        yield from r.get("data") or []
        cursor = (r.get("pagination") or {}).get("next_cursor") or ""
        if not cursor or cursor in vistos:
            return
        vistos.add(cursor)


def categorias(token, palabras):
    """Categorías de apuestas cuyo nombre contiene alguna de las palabras.

    La etiqueta "Gambling" descarta videojuegos como "Slots & Daggers" o "Casino Simulator".
    """
    halladas = {}
    for palabra in palabras:
        for c in _paginas(token, "/v2/categories", {"name": palabra, "limit": 1000}):
            es_apuestas = "gambling" in [t.lower() for t in c.get("tags") or []]
            if es_apuestas and any(p.lower() in c["name"].lower() for p in palabras):
                halladas[c["id"]] = c["name"]
    return halladas


def streams_en_vivo(token, ids_categoria, idioma):
    """Todos los streams en vivo en el idioma, sin repetir canal.

    El idioma se filtra aquí y no en Kick para incluir variantes como "es-MX".
    """
    streams = {}
    filtros = {"category_id": list(ids_categoria), "limit": POR_PAGINA}
    for s in _paginas(token, "/v2/livestreams", filtros):
        if (s.get("language_code") or "").lower().split("-")[0] != idioma:
            continue
        streams[s["broadcaster_user"]["id"]] = {
            "id": s["broadcaster_user"]["id"],
            "canal": s["channel"]["slug"],
            "viewers": s.get("viewer_count") or 0,
            "titulo": s.get("title") or "",
            "etiquetas": ", ".join(s.get("tags") or []),
            "categoria": (s.get("category") or {}).get("name") or "",
            "inicio": s.get("started_at") or "",
            "descripcion": "",
        }
    return list(streams.values())


def agregar_descripciones(token, streams):
    por_id = {s["id"]: s for s in streams}
    ids = list(por_id)
    for i in range(0, len(ids), CANALES_POR_CONSULTA):
        r = _get(token, "/v1/channels", {"broadcaster_user_id": ids[i:i + CANALES_POR_CONSULTA]})
        for c in r.get("data") or []:
            if c["broadcaster_user_id"] in por_id:
                por_id[c["broadcaster_user_id"]]["descripcion"] = c.get("channel_description") or ""
