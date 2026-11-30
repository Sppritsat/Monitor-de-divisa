"""Histórico: un archivo JSON por consulta, organizado por fecha y hora.

data/
└── 2026-11-25/
    ├── 2026-11-25_09-00.json
    └── 2026-11-25_10-00.json
"""

from datetime import datetime
from pathlib import Path

from .archivos_json import escribir_json, leer_json


def guardar_lecturas(ruta_datos: Path, momento: datetime, lecturas: list[dict]) -> Path:
    carpeta_dia = ruta_datos / momento.strftime("%Y-%m-%d")
    ruta = carpeta_dia / f"{momento.strftime('%Y-%m-%d_%H-%M')}.json"
    escribir_json(
        ruta,
        {
            "timestamp": momento.isoformat(timespec="seconds"),
            "fuente": "frankfurter-v2",
            "lecturas": lecturas,
        },
    )
    return ruta


def leer_lecturas_del_dia(ruta_datos: Path, fecha: str) -> list[dict]:
    """Regresa todas las lecturas de un día (AAAA-MM-DD) en orden cronológico,
    cada una con su 'timestamp'."""
    carpeta = ruta_datos / fecha
    if not carpeta.exists():
        return []

    resultado = []
    for archivo in sorted(carpeta.glob("*.json")):
        contenido = leer_json(archivo, {})
        for lectura in contenido.get("lecturas", []):
            resultado.append({**lectura, "timestamp": contenido.get("timestamp")})
    return resultado
