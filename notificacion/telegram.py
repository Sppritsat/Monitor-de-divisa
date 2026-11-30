"""Envío de mensajes con la Telegram Bot API (método sendMessage).

Si no hay TELEGRAM_TOKEN / TELEGRAM_CHAT_ID configurados, el bot trabaja en
"modo simulación": imprime el mensaje en la consola en lugar de enviarlo.
"""

import requests

from registro import obtener_logger

URL_TELEGRAM = "https://api.telegram.org/bot{token}/sendMessage"
LIMITE_CARACTERES = 4096


def enviar_mensaje(texto: str, token: str, chat_id: str, timeout: int = 10) -> bool:
    """Regresa True si el mensaje se entregó (o se simuló), False si falló."""
    log = obtener_logger()

    if len(texto) > LIMITE_CARACTERES:
        texto = texto[: LIMITE_CARACTERES - 3] + "..."

    if not token or not chat_id:
        log.info("[SIMULACIÓN Telegram]\n%s", texto)
        return True

    try:
        respuesta = requests.post(
            URL_TELEGRAM.format(token=token),
            data={"chat_id": chat_id, "text": texto, "parse_mode": "HTML"},
            timeout=timeout,
        )
    except requests.RequestException as error:
        log.error("No se pudo contactar a Telegram: %s", error)
        return False

    if respuesta.status_code != 200 or not respuesta.json().get("ok"):
        log.error("Telegram rechazó el mensaje (HTTP %s): %s", respuesta.status_code, respuesta.text)
        return False

    log.info("Mensaje enviado por Telegram")
    return True
