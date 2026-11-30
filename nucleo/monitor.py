"""Proceso principal del bot: une todos los módulos en el ciclo
consultar → validar → guardar → comparar → alertar → notificar."""

from datetime import date, datetime, timedelta

from alertas import evaluar_triggers, mensaje_alerta
from almacenamiento import (
    actualizar_estadisticas,
    cargar_estadisticas,
    guardar_estadisticas,
    guardar_lecturas,
    marcar_enviada,
    obtener_pendientes,
    registrar_alerta,
)
from analisis import es_dato_nuevo
from consulta_api import ErrorConsultaAPI, obtener_historico, obtener_tasa
from notificacion import enviar_mensaje
from registro import obtener_logger
from reportes import generar_reporte_diario


class Monitor:
    def __init__(self, config: dict):
        self.config = config
        self.log = obtener_logger()
        self.config["ruta_datos"].mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ utilidades
    def _ahora(self) -> datetime:
        return datetime.now().astimezone().replace(microsecond=0)

    def _notificar(self, texto: str) -> bool:
        return enviar_mensaje(
            texto,
            self.config["telegram_token"],
            self.config["telegram_chat_id"],
            self.config["timeout_segundos"],
        )

    # ------------------------------------------------------------- carga inicial
    def cargar_historico_inicial(self) -> None:
        """La primera vez, descarga el último año para que existan máximos y mínimos."""
        estadisticas = cargar_estadisticas(self.config["ruta_datos"])
        desde = (date.today() - timedelta(days=self.config["dias_carga_inicial"])).isoformat()
        hubo_cambios = False

        for moneda in self.config["monedas_base"]:
            if estadisticas.get(moneda, {}).get("inicio_historico"):
                continue  # ya tiene histórico

            self.log.info("Cargando histórico de %s/%s desde %s...", moneda, self.config["moneda_objetivo"], desde)
            try:
                filas = obtener_historico(self.config["url_api"], moneda, self.config["moneda_objetivo"], desde)
            except ErrorConsultaAPI as error:
                self.log.error("No se pudo cargar el histórico de %s: %s", moneda, error)
                continue

            if not filas:
                self.log.warning("La API no devolvió histórico para %s", moneda)
                continue

            maximo = max(filas, key=lambda f: f["rate"])
            minimo = min(filas, key=lambda f: f["rate"])
            ultima = filas[-1]
            estadisticas[moneda] = {
                "ultima": {"rate": ultima["rate"], "fecha_api": ultima["date"], "timestamp": None},
                "maximo": {"rate": maximo["rate"], "fecha": maximo["date"]},
                "minimo": {"rate": minimo["rate"], "fecha": minimo["date"]},
                "inicio_historico": filas[0]["date"],
                "ultimas_lecturas": [f["rate"] for f in filas[-self.config["ventana_promedio"]:]],
            }
            hubo_cambios = True
            self.log.info(
                "%s: %d días cargados. Máx %.4f (%s), mín %.4f (%s)",
                moneda, len(filas), maximo["rate"], maximo["date"], minimo["rate"], minimo["date"],
            )

        if hubo_cambios:
            guardar_estadisticas(self.config["ruta_datos"], estadisticas)

    # ------------------------------------------------------------ alertas pendientes
    def reintentar_pendientes(self) -> None:
        for alerta in obtener_pendientes(self.config["ruta_datos"]):
            self.log.info("Reintentando alerta pendiente #%s (%s)", alerta["id"], alerta["par"])
            if self._notificar(mensaje_alerta(alerta)):
                marcar_enviada(self.config["ruta_datos"], alerta["id"], self._ahora().isoformat())

    # ---------------------------------------------------------------- ciclo horario
    def ejecutar_ciclo(self) -> None:
        ahora = self._ahora()
        self.log.info("===== Ciclo %s =====", ahora.strftime("%Y-%m-%d %H:%M"))
        self.reintentar_pendientes()

        estadisticas = cargar_estadisticas(self.config["ruta_datos"])
        lecturas_nuevas, alertas_nuevas = [], []

        for moneda in self.config["monedas_base"]:
            # 1. Consultar
            try:
                respuesta = obtener_tasa(
                    self.config["url_api"], moneda, self.config["moneda_objetivo"], self.config["timeout_segundos"]
                )
            except ErrorConsultaAPI as error:
                self.log.error("%s: %s. Se reintentará en el siguiente ciclo.", moneda, error)
                continue

            stats_moneda = estadisticas.setdefault(moneda, {})

            # 2. ¿Dato nuevo?
            if not es_dato_nuevo(respuesta, stats_moneda.get("ultima")):
                self.log.info("%s/%s sin cambios (%.4f, fecha API %s)",
                              moneda, respuesta["quote"], respuesta["rate"], respuesta["date"])
                continue

            lectura = {
                "base": respuesta["base"],
                "quote": respuesta["quote"],
                "rate": respuesta["rate"],
                "fecha_api": respuesta["date"],
            }
            self.log.info("%s/%s = %.4f (fecha API %s)", moneda, lectura["quote"], lectura["rate"], lectura["fecha_api"])

            # 3. Comparar contra lo que había ANTES de esta lectura
            alerta = evaluar_triggers(moneda, lectura, stats_moneda, self.config, ahora)
            if alerta:
                alertas_nuevas.append(alerta)
                if "variacion" in alerta["eventos"]:
                    stats_moneda["ultima_alerta_variacion"] = {"timestamp": alerta["timestamp"], "rate": lectura["rate"]}

            # 4. Actualizar resumen
            actualizar_estadisticas(stats_moneda, lectura, ahora.isoformat(), self.config["ventana_promedio"])
            lecturas_nuevas.append(lectura)

        # 5. Persistir
        if lecturas_nuevas:
            ruta = guardar_lecturas(self.config["ruta_datos"], ahora, lecturas_nuevas)
            self.log.info("Lecturas guardadas en %s", ruta)
        guardar_estadisticas(self.config["ruta_datos"], estadisticas)

        # 6. Alertar y notificar
        for alerta in alertas_nuevas:
            alerta = registrar_alerta(self.config["ruta_datos"], alerta)
            self.log.warning("ALERTA #%s %s: %s", alerta["id"], alerta["par"], ", ".join(alerta["eventos"]))
            if self._notificar(mensaje_alerta(alerta)):
                marcar_enviada(self.config["ruta_datos"], alerta["id"], self._ahora().isoformat())
            else:
                self.log.warning("Alerta #%s queda pendiente para el siguiente ciclo", alerta["id"])

        if not alertas_nuevas:
            self.log.info("Sin alertas en este ciclo")

    # -------------------------------------------------------------- reporte diario
    def enviar_reporte_diario(self) -> None:
        hoy = self._ahora().strftime("%Y-%m-%d")
        estadisticas = cargar_estadisticas(self.config["ruta_datos"])
        texto = generar_reporte_diario(self.config, estadisticas, hoy)
        self.log.info("Enviando reporte diario de %s", hoy)
        self._notificar(texto)
