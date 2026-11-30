"""estadisticas.json: resumen por divisa para no releer todo el histórico en cada ciclo.

{
  "USD": {
    "ultima": {"rate": 18.42, "fecha_api": "2026-11-25", "timestamp": "..."},
    "maximo": {"rate": 20.10, "fecha": "2026-04-02"},
    "minimo": {"rate": 16.95, "fecha": "2026-08-15"},
    "inicio_historico": "2025-11-25",
    "ultimas_lecturas": [18.30, 18.35, ...],
    "ultima_alerta_variacion": {"timestamp": "...", "rate": 18.21}
  }
}
"""

from pathlib import Path

from .archivos_json import escribir_json, leer_json

NOMBRE_ARCHIVO = "estadisticas.json"


def cargar_estadisticas(ruta_datos: Path) -> dict:
    return leer_json(ruta_datos.parent / NOMBRE_ARCHIVO, {})


def guardar_estadisticas(ruta_datos: Path, estadisticas: dict) -> None:
    escribir_json(ruta_datos.parent / NOMBRE_ARCHIVO, estadisticas)


def actualizar_estadisticas(stats_moneda: dict, lectura: dict, timestamp: str, ventana: int) -> dict:
    """Agrega una lectura nueva al resumen de la divisa y lo regresa actualizado."""
    tasa = lectura["rate"]
    fecha = lectura["fecha_api"]

    stats_moneda["ultima"] = {"rate": tasa, "fecha_api": fecha, "timestamp": timestamp}

    maximo = stats_moneda.get("maximo")
    if maximo is None or tasa > maximo["rate"]:
        stats_moneda["maximo"] = {"rate": tasa, "fecha": fecha}

    minimo = stats_moneda.get("minimo")
    if minimo is None or tasa < minimo["rate"]:
        stats_moneda["minimo"] = {"rate": tasa, "fecha": fecha}

    stats_moneda.setdefault("inicio_historico", fecha)

    ultimas = stats_moneda.get("ultimas_lecturas", [])
    ultimas.append(tasa)
    stats_moneda["ultimas_lecturas"] = ultimas[-ventana:]

    return stats_moneda
