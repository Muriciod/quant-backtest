# 0.20.0 · Market Data Reliability

**Decisión del 15/12/2026.** El piloto de 24 horas queda bloqueado por calidad temporal. La captura RESEARCH de 60 s terminó, conservó la secuencia L2 y repitió los hashes del replay. El reloj falló en los 60 cortes de cada contrato. La campaña L2I-01 no es factible con la evidencia y el almacenamiento disponibles.

## Auditoría inicial

Se revisaron AGENTS, README, ROADMAP, la [auditoría de herramientas](tooling-audit.md), el [informe 0.19.0](informe-0.19.0.md) y los registros de L2I-01. El clon limpio y GitHub coincidían en `main` en `5f52299c246299401b80e473d1d48b7556754f0a`. Pasaron las 475 pruebas de base. Ambos skills locales se aplicaron y pasaron sus validadores.

| Registro congelado | SHA-256 |
| --- | --- |
| [L2I-01](protocolo-0.17.0.md) | `803a5cddf3f27bc63ffc0edaa711919b2a29d5376a448a06c12e98b36fb5b16a` |
| [Calendario prospectivo](protocolo-0.18.0.md) | `7db8c8903c1d34db619d6e10111179ec8005a1ddd650aad9f5a92a5731ec10fd` |

El entorno de prueba usa Python 3.11.8, NumPy 2.4.6, Pandas 3.1.2, pytest 9.2.0, websockets 16.1.1, psutil 7.2.2 y zstandard 0.26.0. PyArrow 26.0.1 sigue siendo opcional. Se actualizó la instalación editable que figuraba como 0.16.0 a 0.20.0 y pasó `pip check`. Context7 se consultó para validar el lanzamiento local independiente desde PowerShell. [Dependencias declaradas](../pyproject.toml).

## Implementación y comprobaciones

| Control | Resultado |
| --- | --- |
| Reloj | W32Time se inició con autorización y Windows registró sincronización. Las pruebas externas y Binance siguen fuera de tolerancia. [Calidad temporal](calidad-temporal-0.20.0.md). |
| Capacidad del piloto | 45.251.784.704 bytes libres en C:, destino nuevo, 6.912.000.000 bytes presupuestados, cuota 8 GiB y reserva 4 GiB. Aprobado. [Presupuesto](almacenamiento-0.20.0.md). |
| Suspensión | Plan Alto rendimiento, suspensión por inactividad desactivada en CA y CC e hibernación deshabilitada. S3 manual sigue disponible. Aprobado para la configuración observada. |
| Conexión | Los dos canales WebSocket por contrato conectaron y recibieron datos durante el minuto de prueba. El caso sintético de desconexión valida reconexión, nueva ancla y cierre sin archivos parciales. La estabilidad diaria queda pendiente. |
| Archivo RESEARCH | BTCUSDT y ETHUSDT, dos segmentos, 1.148.520 bytes incluyendo manifiestos, secuencias y hashes conciliados. [Continuidad y cobertura](continuidad-0.20.0.md). |
| Inicio prolongado | Preflight Windows y comandos para iniciar, consultar, detener y auditar. El arranque en segundo plano se verificó con otra captura breve. Continuó después de cerrar la consola de lanzamiento, respondió a `status` y `stop`, y selló ambos archivos. El operador autoriza las 24 h por separado. [Comandos](../README.md#reloj-de-windows-y-piloto-de-24-horas-pendiente). |

El recopilador registra duración prevista, cierre monotónico y picos de CPU y RAM en bloques de unos diez segundos. El chequeo de cuota incluye el estado local y el espacio para su reemplazo. El auditor verifica manifiestos, reloj, secuencias y cierres, concilia mensajes, resume el spread y la actividad, y realiza dos replays con hashes canónicos. Los segundos sin evidencia cuentan como inválidos y el informe conserva sus intervalos.

Pasaron las **478 pruebas** de `python -m pytest`, incluidas las 475 de base y tres casos nuevos de calendario, inventario, diagnóstico de Windows y bloqueo del arranque.

## Herramientas y eficiencia

La auditoría funciona con los archivos Zstandard originales y consume 2,95 s de pared en la captura breve local, incluyendo lectura, verificaciones, doble replay y escritura del informe. Una réplica con inventario guardado volvió a coincidir. La medición breve no dimensiona I/O, perfil ni tiempo de auditoría para una sesión diaria.

Se mantiene el motor y el almacenamiento primario. La consulta analítica del piloto consiste en una pasada secuencial sobre todos los lotes y sus cortes. El benchmark previo comparó lectores sobre un Parquet común y detectó ventajas de Polars en latencia y DuckDB en RAM para filtros selectivos. La comparación integral de preparar, escribir, leer y consultar derivados queda para una carga recurrente concreta. No apareció un cuello de botella operativo que justificara volver a ejecutar py-spy. [Resultados de herramientas y perfil previo](tooling-audit.md#benchmarks-locales).

## Lo que resta verificar

Faltan una captura breve con reloj apto y un preflight favorable completo para solicitar el permiso de 24 horas. El piloto deberá medir cobertura contra el umbral técnico de 82.080 segundos válidos de 86.400 por contrato, así como desconexiones, resincronizaciones, ráfagas, spread, agotamiento de cuota, comportamiento del reloj y costos reales de CPU, RAM y disco por hora. Un piloto de 24 horas no cuenta como día confirmatorio del calendario registrado.

La campaña conserva la ventana del 01/01/2027 al 01/07/2027 UTC excluido, 90 días comunes completos en los seis meses, cobertura diaria mínima del 95 %, representación de días de semana y partes del mes y potencia previa mínima del 80 %. Su puesta en marcha exige evidencia de estabilidad, capacidad y copias además de autorización. NEAR, AVAX y LINK siguen siendo prioridades futuras. Todo 2025 permanece reservado y el trabajo se limita a infraestructura pública y auditoría técnica. [Protocolo original](protocolo-0.17.0.md) · [Registro prospectivo](protocolo-0.18.0.md).
