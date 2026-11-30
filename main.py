"""Monitor de divisas — punto de entrada (el "index" del proyecto).

Uso:
  python main.py              # corre el bot de forma continua
  python main.py --una-vez    # ejecuta un solo ciclo y termina (útil para pruebas o cron)
  python main.py --reporte    # envía el reporte diario ahora y termina
"""

import argparse
import sys
import time
from pathlib import Path

import schedule

from configuracion import ErrorConfiguracion, cargar_configuracion
from nucleo import Monitor
from registro import configurar_logger

RUTA_PROYECTO = Path(__file__).resolve().parent


def tarea_segura(funcion, log):
    """Envuelve una tarea para que un error inesperado no detenga al bot."""
    def envoltura():
        try:
            funcion()
        except Exception:  # noqa: BLE001 - el bot debe seguir vivo pase lo que pase
            log.exception("Error inesperado en %s; el bot continúa", funcion.__name__)
    return envoltura


def main() -> int:
    parser = argparse.ArgumentParser(description="Bot que monitorea tipos de cambio y alerta por Telegram")
    parser.add_argument("--una-vez", action="store_true", help="ejecuta un solo ciclo y termina")
    parser.add_argument("--reporte", action="store_true", help="envía el reporte diario y termina")
    args = parser.parse_args()

    try:
        config = cargar_configuracion(RUTA_PROYECTO)
    except ErrorConfiguracion as error:
        print(f"Error de configuración: {error}", file=sys.stderr)
        return 1

    log = configurar_logger(config["ruta_logs"])
    if not config["telegram_token"] or not config["telegram_chat_id"]:
        log.warning("Telegram no configurado: los mensajes se mostrarán en consola (modo simulación)")

    monitor = Monitor(config)

    if args.reporte:
        monitor.enviar_reporte_diario()
        return 0

    monitor.cargar_historico_inicial()
    ciclo = tarea_segura(monitor.ejecutar_ciclo, log)
    ciclo()  # primera consulta inmediata

    if args.una_vez:
        return 0

    schedule.every(config["intervalo_minutos"]).minutes.do(ciclo)
    schedule.every().day.at(config["hora_reporte"]).do(tarea_segura(monitor.enviar_reporte_diario, log))
    log.info(
        "Bot activo: consulta cada %s min, reporte diario a las %s. Ctrl+C para detener.",
        config["intervalo_minutos"], config["hora_reporte"],
    )

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        log.info("Bot detenido por el usuario")
    return 0


if __name__ == "__main__":
    sys.exit(main())
