"""Convierte una alerta en un mensaje legible para Telegram (HTML)."""

from datetime import datetime


def mensaje_alerta(alerta: dict) -> str:
    par = alerta["par"]
    lineas = ["🔔 <b>Alerta de tipo de cambio</b>"]

    if "variacion" in alerta["eventos"]:
        direccion = "subió" if alerta["porcentual"] > 0 else "bajó"
        lineas.append(f"{par} {direccion} {abs(alerta['porcentual']):.2f} %")
        lineas.append(f"Anterior: {alerta['anterior']:.4f} → Actual: {alerta['valor']:.4f}")
        lineas.append(f"Cambio: {alerta['absoluto']:+.4f} MXN")
        if "acumulado" in alerta:
            lineas.append(f"Cambio acumulado desde la última alerta: {alerta['acumulado']:+.2f} %")

    if "maximo_historico" in alerta["eventos"]:
        lineas.append(
            f"📈 {par} alcanzó su máximo histórico: {alerta['valor']:.4f} "
            f"(antes {alerta['maximo_anterior']:.4f})"
        )
    if "minimo_historico" in alerta["eventos"]:
        lineas.append(
            f"📉 {par} tocó su mínimo histórico: {alerta['valor']:.4f} "
            f"(antes {alerta['minimo_anterior']:.4f})"
        )

    momento = datetime.fromisoformat(alerta["timestamp"])
    lineas.append(momento.strftime("%d/%m/%Y %H:%M"))
    return "\n".join(lineas)
