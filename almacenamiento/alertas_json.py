"""alertas.json: registro de todas las alertas generadas y su estado de envío."""

from pathlib import Path

from .archivos_json import escribir_json, leer_json

NOMBRE_ARCHIVO = "alertas.json"


def _ruta(ruta_datos: Path) -> Path:
    return ruta_datos.parent / NOMBRE_ARCHIVO


def registrar_alerta(ruta_datos: Path, alerta: dict) -> dict:
    """Guarda la alerta con estado 'pendiente' ANTES de enviarla, para que no se pierda."""
    alertas = leer_json(_ruta(ruta_datos), [])
    alerta = {"id": len(alertas) + 1, "estado": "pendiente", **alerta}
    alertas.append(alerta)
    escribir_json(_ruta(ruta_datos), alertas)
    return alerta


def obtener_pendientes(ruta_datos: Path) -> list[dict]:
    return [a for a in leer_json(_ruta(ruta_datos), []) if a.get("estado") == "pendiente"]


def marcar_enviada(ruta_datos: Path, id_alerta: int, momento: str) -> None:
    alertas = leer_json(_ruta(ruta_datos), [])
    for alerta in alertas:
        if alerta.get("id") == id_alerta:
            alerta["estado"] = "enviada"
            alerta["enviada_en"] = momento
    escribir_json(_ruta(ruta_datos), alertas)
