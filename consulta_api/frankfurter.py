"""Cliente de la API Frankfurter v2 (sin API key).

Endpoints usados:
  GET /v2/rate/{base}/{quote}                      -> tasa actual
  GET /v2/rates?base=X&quotes=Y&from=AAAA-MM-DD    -> histórico para la carga inicial
"""

import requests

from registro import obtener_logger


class ErrorConsultaAPI(Exception):
    """La API no respondió o devolvió datos inválidos."""


def _hacer_peticion(url: str, parametros: dict | None, timeout: int):
    log = obtener_logger()
    try:
        respuesta = requests.get(url, params=parametros, timeout=timeout)
    except requests.Timeout as error:
        raise ErrorConsultaAPI(f"Tiempo de espera agotado ({timeout} s) en {url}") from error
    except requests.ConnectionError as error:
        raise ErrorConsultaAPI(f"Sin conexión con la API: {error}") from error

    if respuesta.status_code == 200:
        try:
            return respuesta.json()
        except ValueError as error:
            raise ErrorConsultaAPI("La API devolvió un JSON inválido") from error

    # Errores documentados por Frankfurter: 422, 404 y 503 con {"message": "..."}
    try:
        mensaje = respuesta.json().get("message", respuesta.text)
    except ValueError:
        mensaje = respuesta.text

    if respuesta.status_code == 503:
        espera = respuesta.headers.get("Retry-After", "desconocido")
        log.warning("API saturada (503). Retry-After: %s s", espera)

    raise ErrorConsultaAPI(f"HTTP {respuesta.status_code}: {mensaje}")


def obtener_tasa(url_api: str, base: str, objetivo: str, timeout: int = 10) -> dict:
    """Regresa {'date', 'base', 'quote', 'rate'} para el par base/objetivo."""
    datos = _hacer_peticion(f"{url_api}/rate/{base}/{objetivo}", None, timeout)

    campos = ("date", "base", "quote", "rate")
    if not isinstance(datos, dict) or any(c not in datos for c in campos):
        raise ErrorConsultaAPI(f"Respuesta incompleta para {base}/{objetivo}: {datos}")
    if datos["quote"].upper() != objetivo:
        raise ErrorConsultaAPI(f"Se esperaba {objetivo} y llegó {datos['quote']}")
    if not isinstance(datos["rate"], (int, float)) or datos["rate"] <= 0:
        raise ErrorConsultaAPI(f"Tasa inválida para {base}/{objetivo}: {datos['rate']}")

    return {
        "date": datos["date"],
        "base": datos["base"].upper(),
        "quote": datos["quote"].upper(),
        "rate": float(datos["rate"]),
    }


def obtener_historico(url_api: str, base: str, objetivo: str, desde: str, timeout: int = 30) -> list[dict]:
    """Regresa una lista de {'date', 'rate'} desde la fecha indicada hasta hoy."""
    datos = _hacer_peticion(
        f"{url_api}/rates",
        {"base": base, "quotes": objetivo, "from": desde},
        timeout,
    )
    if not isinstance(datos, list):
        raise ErrorConsultaAPI(f"Se esperaba una lista en el histórico de {base}/{objetivo}")

    return [
        {"date": fila["date"], "rate": float(fila["rate"])}
        for fila in datos
        if fila.get("quote", "").upper() == objetivo and fila.get("rate")
    ]
