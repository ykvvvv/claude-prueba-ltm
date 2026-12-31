"""Decide el país SOLO con lo que el streamer escribió. Nunca lo deduce por el idioma.

Tres niveles:
  "México probable"  lo dice directamente: bandera, país, gentilicio, ciudad o prefijo telefónico
  "México posible"   pista débil: moneda, versión local de un casino ("STAKE MX") o nombre del canal
  "por confirmar"    sin evidencia, o si apunta a varios países
"""
import re

POR_CONFIRMAR = "por confirmar"

# Directa: casi no se confunde. Fuera a propósito: Guadalajara, Mérida, León, Córdoba, Santiago,
# Cartagena y otras ciudades que se repiten en varios países.
# "chile" en minúsculas también es el ají: solo vale con mayúscula o tras "en" / "desde".
_DIRECTA = {
    "México": r"🇲🇽|(?<!nuevo )(?<!new )\bm[eé]xico\b|\bmexican[oa]s?\b|(?<!\d)\+52(?=[\s\d(-])|"
              r"\b(?:cdmx|edomex|monterrey|tijuana|mexicali|canc[uú]n|culiac[aá]n|sinaloa|hermosillo|"
              r"quer[eé]taro|jalisco|nuevo le[oó]n|michoac[aá]n|oaxaca|veracruz)\b",
    "Colombia": r"🇨🇴|\bcolombia\b|\bcolombian[oa]s?\b|(?<!\d)\+57(?=[\s\d(-])|"
                r"\b(?:bogot[aá]|medell[ií]n|barranquilla|bucaramanga|c[uú]cuta)\b",
    "Argentina": r"🇦🇷|\bargentin[oa]s?\b|(?<!\d)\+54(?=[\s\d(-])|\b(?:buenos aires|mar del plata|tucum[aá]n)\b",
    "Chile": r"🇨🇱|\b(?-i:Chile|CHILE)\b|\b(?:en|desde) chile\b|\bchilen[oa]s?\b|(?<!\d)\+56(?=[\s\d(-])|"
             r"\b(?:valpara[ií]so|vi[ñn]a del mar|antofagasta)\b",
    "Perú": r"🇵🇪|\bper[uú]\b|\bperuan[oa]s?\b",
    "Bolivia": r"🇧🇴|\bbolivia\b|\bbolivian[oa]s?\b",
    "España": r"🇪🇸|\bespa[ñn]a\b",
    "Venezuela": r"🇻🇪|\bvenezuela\b|\bvenezolan[oa]s?\b",
    "Ecuador": r"🇪🇨|\becuador\b|\becuatorian[oa]s?\b",
    "Uruguay": r"🇺🇾|\buruguay\b|\buruguay[oa]s?\b",
    "Paraguay": r"🇵🇾|\bparaguay\b|\bparaguay[oa]s?\b",
}
_DIRECTA = {p: re.compile(rx, re.I) for p, rx in _DIRECTA.items()}

# Pista: en mayúsculas exactas. La moneda no prueba el país: hay streamers rusos jugando en ARS.
_PISTA = {
    "México": re.compile(r"\bMXN?\b"),
    "Colombia": re.compile(r"\bCOP\b"),
    "Argentina": re.compile(r"\bARS\b"),
    "Chile": re.compile(r"\bCLP\b"),
}
_PISTA_CANAL = {
    "México": re.compile(r"mexic|mx$"),
    "Colombia": re.compile(r"colombia|[-_]co$"),
    "Argentina": re.compile(r"argentin|arg$|[-_]ar$"),
    "Chile": re.compile(r"chile|cl$"),
}

# "no soy de México", "no disponible en México": lo escrito no dice que sea de ahí.
_NEGACION = re.compile(r"\b(?:no|excepto|menos|salvo|except)\b[^.!?\n|]{0,30}$", re.I)


# "en Uruguay pasando año nuevo", "de vacaciones en México": está de paso, no dice de dónde es.
_DE_PASO = re.compile(r"\bpasando (?:el |la |las |los )?(?:a[ñn]o nuevo+|fin de a[ñn]o|navidad|fiestas|verano|finde)\b|"
                      r"\b(?:vacaciones|de viaje|viajando|de visita|visitando)\b", re.I)


def _frase(texto, m):
    """La frase donde aparece el país, cortada en puntos, barras y saltos de línea."""
    corte = r"[.!?\n|/]"
    return re.split(corte, texto[:m.start()])[-1] + m.group() + re.split(corte, texto[m.end():])[0]


def _buscar(patrones, textos):
    """{país: "origen: «frase»"} con la primera evidencia de cada país."""
    halladas = {}
    for origen, texto in textos:
        for pais, patron in patrones.items():
            if pais in halladas or not texto:
                continue
            for m in patron.finditer(texto):
                if not _NEGACION.search(texto[:m.start()]) and not _DE_PASO.search(_frase(texto, m)):
                    trozo = " ".join(texto[max(0, m.start() - 30):m.end() + 30].split())
                    halladas[pais] = f"{origen}: «{trozo}»"
                    break
    return halladas


def _decidir(halladas, nivel):
    if len(halladas) == 1:
        (pais, evidencia), = halladas.items()
        return f"{pais} {nivel}", evidencia
    # p. ej. "código para México, Chile y Perú": no dice de dónde es
    return POR_CONFIRMAR, f"apunta a varios países ({', '.join(sorted(halladas))})"


def clasificar(textos, canal=""):
    """textos: lista de pares (origen, texto). Devuelve (pais, evidencia)."""
    directas = _buscar(_DIRECTA, textos)
    if directas:
        return _decidir(directas, "probable")
    pistas = _buscar(_PISTA, textos)
    for pais, evidencia in _buscar(_PISTA_CANAL, [("nombre del canal", canal.lower())]).items():
        pistas.setdefault(pais, evidencia)
    if pistas:
        return _decidir(pistas, "posible")
    return POR_CONFIRMAR, ""
