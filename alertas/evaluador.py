"""Estrategia de alerta (sección 9 del documento).

Triggers:
  1. Variación porcentual: |Δ%| >= umbral_porcentaje frente a la lectura anterior
  2. Nuevo máximo histórico: rate > máximo guardado
  3. Nuevo mínimo histórico: rate < mínimo guardado

Reglas contra el ruido:
  - Enfriamiento: tras una alerta por variación, no se repite otra para esa divisa
    durante `enfriamiento_horas`, salvo que el cambio acumulado supere `umbral_acumulado`.
  - Máximos y mínimos solo cuentan con al menos `dias_minimos_historico` días de datos.
  - Si se cumplen varias condiciones, se genera UNA sola alerta con todos los eventos.
"""

from datetime import date, datetime, timedelta

from analisis import cambio_absoluto, cambio_porcentual


def _dias_de_historico(stats_moneda: dict, fecha_actual: str) -> int:
    inicio = stats_moneda.get("inicio_historico")
    if not inicio:
        return 0
    return (date.fromisoformat(fecha_actual) - date.fromisoformat(inicio)).days


def _en_enfriamiento(stats_moneda: dict, ahora: datetime, horas: float) -> bool:
    ultima = stats_moneda.get("ultima_alerta_variacion")
    if not ultima:
        return False
    momento = datetime.fromisoformat(ultima["timestamp"])
    return ahora - momento < timedelta(hours=horas)


def evaluar_triggers(moneda: str, lectura: dict, stats_moneda: dict, config: dict, ahora: datetime) -> dict | None:
    """Compara la lectura nueva contra las estadísticas PREVIAS de la divisa.
    Regresa un diccionario de alerta o None si no se cumple ningún trigger."""
    tasa = lectura["rate"]
    eventos = []
    anterior = stats_moneda.get("ultima", {}).get("rate")

    datos = {"anterior": anterior, "absoluto": None, "porcentual": None}

    # 1. Variación porcentual
    if anterior:
        absoluto = cambio_absoluto(tasa, anterior)
        porcentual = cambio_porcentual(tasa, anterior)
        datos.update(absoluto=round(absoluto, 4), porcentual=round(porcentual, 3))

        if abs(porcentual) >= config["umbral_porcentaje"]:
            if not _en_enfriamiento(stats_moneda, ahora, config["enfriamiento_horas"]):
                eventos.append("variacion")
            else:
                base_acumulada = stats_moneda["ultima_alerta_variacion"]["rate"]
                acumulado = cambio_porcentual(tasa, base_acumulada)
                if abs(acumulado) >= config["umbral_acumulado"]:
                    eventos.append("variacion")
                    datos["acumulado"] = round(acumulado, 3)

    # 2 y 3. Máximo / mínimo histórico
    if _dias_de_historico(stats_moneda, lectura["fecha_api"]) >= config["dias_minimos_historico"]:
        maximo = stats_moneda.get("maximo", {}).get("rate")
        minimo = stats_moneda.get("minimo", {}).get("rate")
        if maximo is not None and tasa > maximo:
            eventos.append("maximo_historico")
            datos["maximo_anterior"] = maximo
        if minimo is not None and tasa < minimo:
            eventos.append("minimo_historico")
            datos["minimo_anterior"] = minimo

    if not eventos:
        return None

    return {
        "moneda": moneda,
        "par": f"{moneda}/{config['moneda_objetivo']}",
        "eventos": eventos,
        "valor": tasa,
        "fecha_api": lectura["fecha_api"],
        "timestamp": ahora.isoformat(timespec="seconds"),
        **datos,
    }
