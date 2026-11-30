"""Reporte diario: apertura, cierre, máximo, mínimo, variación y promedio móvil por divisa."""

from analisis import cambio_porcentual, promedio_movil
from almacenamiento import leer_lecturas_del_dia


def generar_reporte_diario(config: dict, estadisticas: dict, fecha: str) -> str:
    lecturas = leer_lecturas_del_dia(config["ruta_datos"], fecha)
    objetivo = config["moneda_objetivo"]
    lineas = [f"📊 <b>Reporte diario — {fecha}</b>"]

    for moneda in config["monedas_base"]:
        tasas = [l["rate"] for l in lecturas if l["base"] == moneda]
        lineas.append("")
        lineas.append(f"<b>{moneda}/{objetivo}</b>")

        if not tasas:
            ultima = estadisticas.get(moneda, {}).get("ultima")
            if ultima:
                lineas.append(f"Sin cambios hoy. Último valor: {ultima['rate']:.4f}")
            else:
                lineas.append("Sin datos")
            continue

        apertura, cierre = tasas[0], tasas[-1]
        variacion = cambio_porcentual(cierre, apertura)
        lineas.append(f"Apertura: {apertura:.4f} | Cierre: {cierre:.4f}")
        lineas.append(f"Máximo: {max(tasas):.4f} | Mínimo: {min(tasas):.4f}")
        lineas.append(f"Variación del día: {variacion:+.2f} %")

        promedio = promedio_movil(
            estadisticas.get(moneda, {}).get("ultimas_lecturas", []),
            config["ventana_promedio"],
        )
        if promedio:
            tendencia = "al alza" if cierre > promedio else "a la baja" if cierre < promedio else "estable"
            lineas.append(f"Promedio móvil ({config['ventana_promedio']}): {promedio:.4f} → tendencia {tendencia}")

    return "\n".join(lineas)
