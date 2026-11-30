"""Lectura y escritura segura de archivos JSON."""

import json
import os
from pathlib import Path

from registro import obtener_logger


def leer_json(ruta: Path, por_defecto):
    """Lee un JSON; si no existe o está dañado, regresa el valor por defecto."""
    if not ruta.exists():
        return por_defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        obtener_logger().error("No se pudo leer %s (%s). Se usará un valor vacío.", ruta, error)
        respaldo = ruta.with_suffix(ruta.suffix + ".danado")
        try:
            ruta.replace(respaldo)
            obtener_logger().warning("Archivo dañado movido a %s", respaldo)
        except OSError:
            pass
        return por_defecto


def escribir_json(ruta: Path, datos) -> None:
    """Escribe primero en un archivo temporal y luego lo reemplaza.
    Así, si el programa se corta a la mitad, el archivo original no queda dañado."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)
