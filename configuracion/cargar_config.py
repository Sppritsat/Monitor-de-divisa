"""Carga config.json y las credenciales de Telegram (variables de entorno o archivo .env)."""

import json
import os
from pathlib import Path

CAMPOS_OBLIGATORIOS = [
    "monedas_base",
    "moneda_objetivo",
    "url_api",
    "intervalo_minutos",
    "umbral_porcentaje",
    "ventana_promedio",
    "hora_reporte",
]


class ErrorConfiguracion(Exception):
    """La configuración falta o tiene valores inválidos."""


def _cargar_env(ruta_env: Path) -> None:
    """Lee un archivo .env sencillo (CLAVE=valor) sin pisar variables ya definidas."""
    if not ruta_env.exists():
        return
    for linea in ruta_env.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def cargar_configuracion(ruta_proyecto: Path) -> dict:
    ruta_config = ruta_proyecto / "config.json"
    if not ruta_config.exists():
        raise ErrorConfiguracion(f"No se encontró {ruta_config}")

    try:
        config = json.loads(ruta_config.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ErrorConfiguracion(f"config.json no es un JSON válido: {error}") from error

    faltantes = [campo for campo in CAMPOS_OBLIGATORIOS if campo not in config]
    if faltantes:
        raise ErrorConfiguracion(f"Faltan campos en config.json: {', '.join(faltantes)}")

    if not config["monedas_base"]:
        raise ErrorConfiguracion("monedas_base no puede estar vacío")
    if config["umbral_porcentaje"] <= 0:
        raise ErrorConfiguracion("umbral_porcentaje debe ser mayor que 0")

    # Valores por defecto para los campos opcionales
    config.setdefault("umbral_acumulado", config["umbral_porcentaje"] * 2)
    config.setdefault("enfriamiento_horas", 3)
    config.setdefault("dias_minimos_historico", 30)
    config.setdefault("dias_carga_inicial", 365)
    config.setdefault("timeout_segundos", 10)
    config.setdefault("carpeta_datos", "data")
    config.setdefault("carpeta_logs", "logs")

    config["monedas_base"] = [m.upper() for m in config["monedas_base"]]
    config["moneda_objetivo"] = config["moneda_objetivo"].upper()

    # Rutas absolutas
    config["ruta_datos"] = ruta_proyecto / config["carpeta_datos"]
    config["ruta_logs"] = ruta_proyecto / config["carpeta_logs"]

    # Credenciales: nunca dentro del código ni de config.json
    _cargar_env(ruta_proyecto / ".env")
    config["telegram_token"] = os.environ.get("TELEGRAM_TOKEN", "")
    config["telegram_chat_id"] = os.environ.get("TELEGRAM_CHAT_ID", "")

    return config
