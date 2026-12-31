"""Decide el país SOLO con lo que el streamer escribió (título, descripción, etiquetas).

Ante la duda devuelve "por confirmar". Nunca deduce el país por el idioma ni por el nombre del canal.
"""
import re

MEXICO = "México probable"
POR_CONFIRMAR = "por confirmar"

# Lugares que casi no se confunden con otros países.
# Fuera a propósito: Guadalajara, Mérida y León (también son ciudades de España u otros países).
_LUGARES = (r"cdmx|ciudad de m[eé]xico|edomex|monterrey|tijuana|mexicali|canc[uú]n|culiac[aá]n|sinaloa|"
            r"hermosillo|quer[eé]taro|jalisco|nuevo le[oó]n|michoac[aá]n|oaxaca|veracruz")

_EVIDENCIA_MEXICO = [
    re.compile(r"🇲🇽"),
    re.compile(r"(?<!nuevo )(?<!new )\bm[eé]xico\b", re.I),
    re.compile(r"\bmexican[oa]s?\b", re.I),
    re.compile(rf"\b(?:{_LUGARES})\b", re.I),
    re.compile(r"\bMXN?\b"),               # solo en mayúsculas: MX o MXN
    re.compile(r"(?<!\d)\+52(?=[\s\d(-])"),  # prefijo telefónico
]

# "no soy de México", "no disponible en México": lo escrito dice lo contrario o no habla del streamer.
_NEGACION = re.compile(r"\b(?:no|excepto|menos|salvo|except)\b[^.!?\n|]{0,30}$", re.I)

_OTROS_PAISES = {
    "Argentina": r"🇦🇷|\bargentin[oa]s?\b|\bargentina\b|\bARS\b",
    "Chile": r"🇨🇱|\bchile\b|\bchilen[oa]s?\b|\bCLP\b",
    "Perú": r"🇵🇪|\bper[uú]\b|\bperuan[oa]s?\b",
    "Colombia": r"🇨🇴|\bcolombia\b|\bcolombian[oa]s?\b",
    "Bolivia": r"🇧🇴|\bbolivia\b|\bbolivian[oa]s?\b",
    "España": r"🇪🇸|\bespa[ñn]a\b|\bespa[ñn]ol[ea]?s?\b(?! latino)",
    "Venezuela": r"🇻🇪|\bvenezuela\b|\bvenezolan[oa]s?\b",
    "Ecuador": r"🇪🇨|\becuador\b|\becuatorian[oa]s?\b",
    "Uruguay": r"🇺🇾|\buruguay\b|\buruguay[oa]s?\b",
    "Paraguay": r"🇵🇾|\bparaguay\b|\bparaguay[oa]s?\b",
}
_OTROS_PAISES = {p: re.compile(rx, re.I) for p, rx in _OTROS_PAISES.items()}


def _fragmento(texto, inicio, fin, margen=30):
    trozo = " ".join(texto[max(0, inicio - margen):fin + margen].split())
    return f"«{trozo}»"


def clasificar(textos):
    """textos: lista de pares (origen, texto). Devuelve (pais, evidencia)."""
    evidencia = None
    otros = set()
    for origen, texto in textos:
        if not texto:
            continue
        for pais, patron in _OTROS_PAISES.items():
            if patron.search(texto):
                otros.add(pais)
        if evidencia:
            continue
        for patron in _EVIDENCIA_MEXICO:
            hallazgo = next((m for m in patron.finditer(texto)
                             if not _NEGACION.search(texto[:m.start()])), None)
            if hallazgo:
                evidencia = f"{origen}: {_fragmento(texto, *hallazgo.span())}"
                break
    if not evidencia:
        return POR_CONFIRMAR, ""
    if otros:  # p. ej. "código para México, Chile y Perú": no dice de dónde es
        return POR_CONFIRMAR, f"{evidencia} (también menciona: {', '.join(sorted(otros))})"
    return MEXICO, evidencia
