"""Archivo de registro: escribe en logs/monitor.log y en la consola."""

import logging
from pathlib import Path

NOMBRE = "monitor_divisas"


def configurar_logger(ruta_logs: Path) -> logging.Logger:
    ruta_logs.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(NOMBRE)
    logger.setLevel(logging.INFO)

    if logger.handlers:  # evita duplicar mensajes si se llama dos veces
        return logger

    formato = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")

    archivo = logging.FileHandler(ruta_logs / "monitor.log", encoding="utf-8")
    archivo.setFormatter(formato)
    consola = logging.StreamHandler()
    consola.setFormatter(formato)

    logger.addHandler(archivo)
    logger.addHandler(consola)
    return logger


def obtener_logger() -> logging.Logger:
    return logging.getLogger(NOMBRE)
