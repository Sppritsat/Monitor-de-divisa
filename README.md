# Monitor de divisas

Bot en Python que consulta cada hora el tipo de cambio de USD, EUR y CNY frente al MXN
(API Frankfurter v2), guarda el histórico en JSON, detecta cambios relevantes y avisa por Telegram.

**Materia:** Lenguajes emergentes — UAA
**Alumno:** José Emilio Ortega Delgado

## Estructura

```
monitor-divisas/
├── main.py                  ← punto de entrada (el "index")
├── config.json              ← monedas, umbrales, intervalo, hora del reporte
├── requirements.txt
├── .env.ejemplo             ← plantilla para las credenciales de Telegram
│
├── configuracion/
│   └── cargar_config.py     ← lee config.json y el .env, valida campos
├── consulta_api/
│   └── frankfurter.py       ← GET /v2/rate/{base}/MXN y carga del histórico
├── almacenamiento/
│   ├── archivos_json.py     ← lectura/escritura segura de JSON
│   ├── lecturas.py          ← data/AAAA-MM-DD/AAAA-MM-DD_HH-MM.json
│   ├── estadisticas.py      ← estadisticas.json (máx, mín, últimas lecturas)
│   └── alertas_json.py      ← alertas.json (pendiente / enviada)
├── analisis/
│   └── comparacion.py       ← cambio absoluto, porcentual, promedio móvil
├── alertas/
│   ├── evaluador.py         ← triggers: 1 %, máximo y mínimo histórico, enfriamiento
│   └── mensajes.py          ← texto de la alerta
├── notificacion/
│   └── telegram.py          ← sendMessage (o modo simulación en consola)
├── reportes/
│   └── reporte_diario.py    ← resumen del día a las 18:00
├── registro/
│   └── logger.py            ← logs/monitor.log
├── nucleo/
│   └── monitor.py           ← el ciclo: consultar → guardar → comparar → alertar
└── pruebas/
    └── test_monitor.py      ← pruebas sin internet (API y Telegram simulados)
```

Al ejecutarse, el bot crea `data/`, `logs/`, `estadisticas.json` y `alertas.json`.

## Instalación

```bash
pip install -r requirements.txt
```

## Configurar Telegram (opcional)

1. En Telegram, habla con **@BotFather**, envía `/newbot` y copia el token.
2. Envía cualquier mensaje a tu bot y abre
   `https://api.telegram.org/bot<TOKEN>/getUpdates` en el navegador; copia el valor de `"chat":{"id": ...}`.
3. Copia `.env.ejemplo` como `.env` y pega ambos valores.

Sin `.env`, el bot funciona igual pero imprime los mensajes en la consola (**modo simulación**).

## Uso

```bash
python main.py              # bot continuo: consulta cada hora y reporte a las 18:00
python main.py --una-vez    # un solo ciclo (para probar o para usar con cron)
python main.py --reporte    # envía el reporte del día ahora
python -m unittest discover -s pruebas -t . -v   # pruebas
```

## Cómo funciona un ciclo

1. Reintenta las alertas que quedaron pendientes.
2. Consulta la API para cada divisa. Si falla (sin red, 404, 422, 503), lo registra y sigue con la siguiente.
3. Si la fecha y el valor son iguales a la última lectura, no guarda nada (Frankfurter publica pocas veces al día).
4. Compara contra la lectura anterior y el histórico; genera una alerta si:
   - |Δ%| ≥ 1 % (con enfriamiento de 3 h, salvo que el acumulado supere 2 %), o
   - hay un nuevo máximo o mínimo histórico (solo con ≥ 30 días de datos).
5. Guarda la lectura en JSON y actualiza `estadisticas.json`.
6. Registra la alerta en `alertas.json` y la envía por Telegram.

Todos los umbrales se cambian en `config.json` sin tocar el código.
