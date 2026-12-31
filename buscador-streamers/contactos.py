"""Extrae los contactos que el streamer publicó en su título o descripción. No contacta a nadie."""
import re

_TELEGRAM_ENLACE = re.compile(r"(?<![\w-])(?:t|telegram)\.me/(\+?[A-Za-z0-9_/-]{3,})", re.I)
# "Telegram: @usuario", "TG @usuario". El @ es obligatorio para no tomar cualquier palabra.
# "!telegram @otro" se descarta: ahí !telegram es un comando del chat.
_TELEGRAM_USUARIO = re.compile(r"(?<![!\w])(?:telegram|tele|tg)\b[\s:>\-–—👉➡️]*@([A-Za-z]\w{4,31})", re.I)
_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_COMANDO = re.compile(r"!(?:telegram|tele|tg|whatsapp|wsp|wpp|wsap|wa|instagram|insta|ig|discord|ds|dc|redes|contacto|correo)\b", re.I)


def telegram(textos):
    """Enlaces de Telegram, sin repetir. Cadena vacía si no publicó ninguno."""
    hallados = {}
    for texto in textos:
        for patron in (_TELEGRAM_ENLACE, _TELEGRAM_USUARIO):
            for m in patron.finditer(texto):
                destino = m.group(1).rstrip("/-")
                hallados.setdefault(destino.lower(), f"https://t.me/{destino}")
    return ", ".join(hallados.values())


def otros(textos):
    """Correos, y comandos como !ig o !telegram que muestran el contacto al escribirlos en su chat."""
    correos, comandos = {}, {}
    for texto in textos:
        correos.update((c.rstrip(".").lower(), None) for c in _CORREO.findall(texto))
        comandos.update((c.lower(), None) for c in _COMANDO.findall(texto))
    partes = list(correos)
    if comandos:
        partes.append("en su chat: " + " ".join(comandos))
    return ", ".join(partes)
