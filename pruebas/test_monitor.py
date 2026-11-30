"""Pruebas sin internet: la API y Telegram se simulan con unittest.mock.

Ejecutar desde la carpeta del proyecto:
  python -m unittest discover -s pruebas -v
"""

import json
import logging
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import requests

from alertas import evaluar_triggers, mensaje_alerta
from analisis import cambio_absoluto, cambio_porcentual, es_dato_nuevo, promedio_movil
from consulta_api import ErrorConsultaAPI, obtener_tasa
from nucleo import Monitor
from registro import configurar_logger

AHORA = datetime(2026, 11, 25, 10, 0).astimezone()


def respuesta_falsa(status=200, datos=None, headers=None):
    r = mock.Mock()
    r.status_code = status
    r.json.return_value = datos
    r.text = json.dumps(datos)
    r.headers = headers or {}
    return r


def config_prueba(carpeta: Path) -> dict:
    return {
        "monedas_base": ["USD", "EUR", "CNY"],
        "moneda_objetivo": "MXN",
        "url_api": "https://api.frankfurter.dev/v2",
        "intervalo_minutos": 60,
        "umbral_porcentaje": 1.0,
        "umbral_acumulado": 2.0,
        "enfriamiento_horas": 3,
        "ventana_promedio": 24,
        "dias_minimos_historico": 30,
        "dias_carga_inicial": 365,
        "hora_reporte": "18:00",
        "timeout_segundos": 10,
        "ruta_datos": carpeta / "data",
        "ruta_logs": carpeta / "logs",
        "telegram_token": "",
        "telegram_chat_id": "",
    }


class PruebasComparacion(unittest.TestCase):
    def test_cambios(self):
        self.assertAlmostEqual(cambio_absoluto(18.42, 18.20), 0.22)
        self.assertAlmostEqual(cambio_porcentual(18.38, 18.20), 0.989, places=3)
        self.assertEqual(promedio_movil([1, 2, 3, 4], 2), 3.5)
        self.assertIsNone(promedio_movil([], 24))

    def test_dato_nuevo(self):
        ultima = {"rate": 18.4, "fecha_api": "2026-11-25"}
        self.assertFalse(es_dato_nuevo({"rate": 18.4, "date": "2026-11-25"}, ultima))
        self.assertTrue(es_dato_nuevo({"rate": 18.5, "date": "2026-11-25"}, ultima))
        self.assertTrue(es_dato_nuevo({"rate": 18.4, "date": "2026-11-26"}, ultima))
        self.assertTrue(es_dato_nuevo({"rate": 18.4, "date": "2026-11-25"}, None))


class PruebasTriggers(unittest.TestCase):
    def setUp(self):
        self.config = config_prueba(Path("."))
        self.stats = {
            "ultima": {"rate": 18.20, "fecha_api": "2026-11-24"},
            "maximo": {"rate": 20.00, "fecha": "2026-04-01"},
            "minimo": {"rate": 17.00, "fecha": "2026-08-01"},
            "inicio_historico": "2025-11-25",
        }

    def lectura(self, tasa):
        return {"base": "USD", "quote": "MXN", "rate": tasa, "fecha_api": "2026-11-25"}

    def test_sin_alerta_bajo_umbral(self):
        self.assertIsNone(evaluar_triggers("USD", self.lectura(18.30), self.stats, self.config, AHORA))

    def test_alerta_por_variacion(self):
        alerta = evaluar_triggers("USD", self.lectura(18.42), self.stats, self.config, AHORA)
        self.assertEqual(alerta["eventos"], ["variacion"])
        self.assertIn("subió 1.21 %", mensaje_alerta(alerta))

    def test_maximo_historico(self):
        self.stats["ultima"]["rate"] = 19.95
        alerta = evaluar_triggers("USD", self.lectura(20.10), self.stats, self.config, AHORA)
        self.assertEqual(alerta["eventos"], ["maximo_historico"])

    def test_minimo_y_variacion_en_un_solo_mensaje(self):
        self.stats["ultima"]["rate"] = 17.20
        alerta = evaluar_triggers("USD", self.lectura(16.90), self.stats, self.config, AHORA)
        self.assertEqual(alerta["eventos"], ["variacion", "minimo_historico"])

    def test_sin_historico_suficiente_no_hay_record(self):
        self.stats["inicio_historico"] = "2026-11-10"
        self.stats["ultima"]["rate"] = 19.95
        self.assertIsNone(evaluar_triggers("USD", self.lectura(20.10), self.stats, self.config, AHORA))

    def test_enfriamiento(self):
        self.stats["ultima_alerta_variacion"] = {
            "timestamp": (AHORA - timedelta(hours=1)).isoformat(), "rate": 18.10,
        }
        # 18.20 -> 18.42 es +1.2 %, pero desde la última alerta (18.10) solo +1.77 % < 2 %
        self.assertIsNone(evaluar_triggers("USD", self.lectura(18.42), self.stats, self.config, AHORA))
        # 18.20 -> 18.50 es +1.65 %; acumulado desde 18.10 es +2.2 % >= 2 %
        alerta = evaluar_triggers("USD", self.lectura(18.50), self.stats, self.config, AHORA)
        self.assertEqual(alerta["eventos"], ["variacion"])


class PruebasAPI(unittest.TestCase):
    @mock.patch("consulta_api.frankfurter.requests.get")
    def test_respuesta_correcta(self, get):
        get.return_value = respuesta_falsa(datos={"date": "2026-11-25", "base": "USD", "quote": "MXN", "rate": 18.42})
        self.assertEqual(obtener_tasa("https://x/v2", "USD", "MXN")["rate"], 18.42)

    @mock.patch("consulta_api.frankfurter.requests.get")
    def test_errores(self, get):
        get.return_value = respuesta_falsa(422, {"message": "invalid currency"})
        with self.assertRaisesRegex(ErrorConsultaAPI, "422"):
            obtener_tasa("https://x/v2", "XXX", "MXN")

        get.return_value = respuesta_falsa(503, {"message": "busy"}, {"Retry-After": "30"})
        with self.assertRaisesRegex(ErrorConsultaAPI, "503"):
            obtener_tasa("https://x/v2", "USD", "MXN")

        get.side_effect = requests.Timeout()
        with self.assertRaisesRegex(ErrorConsultaAPI, "Tiempo de espera"):
            obtener_tasa("https://x/v2", "USD", "MXN")


class PruebaCicloCompleto(unittest.TestCase):
    """Simula: carga inicial → ciclo sin cambios → ciclo con alerta → Telegram caído → reintento."""

    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp())
        self.config = config_prueba(self.carpeta)
        configurar_logger(self.config["ruta_logs"])
        self.monitor = Monitor(self.config)
        self.tasas = {"USD": 18.20, "EUR": 21.30, "CNY": 2.58}
        self.fecha = "2026-11-24"

    def tearDown(self):
        # En Windows no se puede borrar un archivo abierto: primero se cierra el log
        logger = logging.getLogger("monitor_divisas")
        for manejador in list(logger.handlers):
            manejador.close()
            logger.removeHandler(manejador)
        shutil.rmtree(self.carpeta, ignore_errors=True)

    def api_falsa(self, url, params=None, timeout=None):
        if url.endswith("/rates"):  # histórico inicial: 40 días
            base = params["base"]
            return respuesta_falsa(datos=[
                {"date": f"2026-10-{d:02d}" if d <= 31 else f"2026-11-{d - 31:02d}",
                 "base": base, "quote": "MXN", "rate": self.tasas[base] + (d % 5) * 0.01}
                for d in range(1, 41)
            ])
        base = url.split("/")[-2]
        if base == "EUR" and getattr(self, "eur_falla", False):
            return respuesta_falsa(404, {"message": "not found"})
        return respuesta_falsa(datos={"date": self.fecha, "base": base, "quote": "MXN", "rate": self.tasas[base]})

    @mock.patch("notificacion.telegram.requests.post")
    @mock.patch("consulta_api.frankfurter.requests.get")
    def test_ciclo(self, get, post):
        get.side_effect = self.api_falsa
        raiz = self.carpeta

        self.monitor.cargar_historico_inicial()
        stats = json.loads((raiz / "estadisticas.json").read_text())
        self.assertEqual(stats["USD"]["inicio_historico"], "2026-10-01")

        # Ciclo 1: datos nuevos sin cambios fuertes -> se guardan, sin alertas
        self.monitor.ejecutar_ciclo()
        self.assertEqual(len(list((raiz / "data").rglob("*.json"))), 1)
        self.assertFalse((raiz / "alertas.json").exists())

        # Ciclo 2: misma fecha y valor -> no se guarda archivo nuevo
        with mock.patch.object(Monitor, "_ahora", return_value=AHORA):
            self.monitor.ejecutar_ciclo()
        self.assertEqual(len(list((raiz / "data").rglob("*.json"))), 1)

        # Ciclo 3: USD sube 1.5 % y EUR falla -> alerta USD; Telegram configurado pero caído
        self.config["telegram_token"], self.config["telegram_chat_id"] = "TOKEN", "123"
        post.side_effect = requests.ConnectionError()
        self.tasas["USD"], self.fecha, self.eur_falla = 18.473, "2026-11-25", True
        with mock.patch.object(Monitor, "_ahora", return_value=AHORA + timedelta(hours=1)):
            self.monitor.ejecutar_ciclo()
        alertas = json.loads((raiz / "alertas.json").read_text())
        self.assertEqual([(a["par"], a["estado"]) for a in alertas], [("USD/MXN", "pendiente")])

        # Ciclo 4: Telegram vuelve -> la alerta pendiente se reenvía
        post.side_effect = None
        post.return_value = respuesta_falsa(datos={"ok": True})
        self.eur_falla = False
        with mock.patch.object(Monitor, "_ahora", return_value=AHORA + timedelta(hours=2)):
            self.monitor.ejecutar_ciclo()
        alertas = json.loads((raiz / "alertas.json").read_text())
        self.assertEqual(alertas[0]["estado"], "enviada")

        # Reporte diario
        log = (raiz / "logs" / "monitor.log").read_text(encoding="utf-8")
        self.assertIn("ALERTA #1 USD/MXN", log)
        with mock.patch.object(Monitor, "_ahora", return_value=AHORA + timedelta(hours=8)):
            self.monitor.enviar_reporte_diario()
        texto = post.call_args.kwargs["data"]["text"]
        self.assertIn("Reporte diario — 2026-11-25", texto)
        self.assertIn("USD/MXN", texto)


if __name__ == "__main__":
    unittest.main()