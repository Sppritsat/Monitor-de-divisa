"""Estrategias de comparación (sección 8 del documento)."""


def cambio_absoluto(actual: float, anterior: float) -> float:
    """Δ = P_actual - P_anterior (en pesos)."""
    return actual - anterior


def cambio_porcentual(actual: float, anterior: float) -> float:
    """Δ% = (P_actual - P_anterior) / P_anterior × 100."""
    if anterior == 0:
        raise ValueError("El valor anterior no puede ser 0")
    return (actual - anterior) / anterior * 100


def promedio_movil(valores: list[float], ventana: int) -> float | None:
    """Media de las últimas `ventana` lecturas. None si no hay datos."""
    ultimos = valores[-ventana:]
    if not ultimos:
        return None
    return sum(ultimos) / len(ultimos)


def es_dato_nuevo(respuesta: dict, ultima_guardada: dict | None) -> bool:
    """La fuente publica pocas veces al día: solo hay lectura nueva
    si cambió la fecha de la API o el valor."""
    if not ultima_guardada:
        return True
    return (
        respuesta["date"] != ultima_guardada.get("fecha_api")
        or respuesta["rate"] != ultima_guardada.get("rate")
    )
