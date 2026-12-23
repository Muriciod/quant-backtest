# De ASD-06 a ASD-07 · Auditoría de las limitaciones

23 de diciembre de 2026 UTC, sobre el cierre ef7631c. En la [auditoría original](auditoria-asd-06.md) constan los dos SHA-256, la reconstrucción Decimal de los flujos y los resultados íntegros. En esta revisión se reabrieron los dos originales entregados solo en lectura. Las huellas físicas coinciden. Se verificaron la cadena de 25.200 eventos, las 10.657 reglas, el contenido del ZIP y la igualdad de los 234.520 campos del CSV con el diario, incluidos roles duplicados, filtros, selección, tasas y detalles exteriores guardados. Sin reevaluar estrategias. La huella de detalles volvió a dar `526c6dcc5825b6f5530f1a4faf95e6cc131bdbae9c0428a6aad39325eee93943`.

## Por qué se agotó la agenda

En [el código de 0.33](https://github.com/Muriciod/quant-backtest/blob/ef7631c/quant_terminal/discovery/lab/study.py) el iterador de la agenda consume grupos de 16 propuestas. Cada 32 resultados intenta evolucionar **un solo padre** de máxima puntuación con actividad. [evolve](https://github.com/Muriciod/quant-backtest/blob/ef7631c/quant_terminal/discovery/lab/plan.py) solo acepta origen local, sin modelo, régimen libre y versión inferior a cuatro. Prueba tres confirmaciones y sus controles. Termina cuando la agenda deja de entregar reglas y no quedan pendientes.

| Canal de registro | Lotes | Propuestas | Duplicadas | Nuevas en ese momento |
|---|---:|---:|---:|---:|
| Agenda | 669 | 10.701 | 186 | 10.515 |
| Evolución | 332 | 3.042 | 2.900 | 142 |
| Total | 1.001 | 13.743 | 3.086 | 10.657 |

El último lote evolutivo que añadió algo fue el evento 485. El evento 25.190 congeló las tres finalistas con 1.765,375 s activos. Cierre a los 1.767,813 s, con los tres cargos exteriores, sin pendientes. Cambiar solo el número de trabajadores habría acelerado el agotamiento en un entorno sin otras limitaciones. Hace falta rotar mecanismos, padres y tipos de contraste, y medir qué aportan.

## Qué ocurrió en el entrenamiento diario

Se comprobaron por hash y reloj los 15 paneles de 15 min de 2021–23. Para cada contrato, días completos desde el 1 de enero de 2021 al 9 de noviembre de 2023, 1.043 días. El 10 de noviembre faltaba la marca de las 03:45 UTC. Tras el reinicio quedaron 51 días del 11 de noviembre al 31 de diciembre. Coinciden los cinco calendarios. No se usaron precios de 2024 para explicar la disponibilidad.

- [Simulator.prepare y fit_filter originales](https://github.com/Muriciod/quant-backtest/blob/ef7631c/quant_terminal/discovery/lab/engine.py) solo preparan tramos que intersectan la evaluación. Cada ajuste recibe un tramo. El primero de 1.043 días quedó fuera de la evaluación exterior. Ambos semestres exteriores conservaban el corte del 1 de enero.
- Calentamiento general de 32 barras o 168 h, lo que sea mayor. En índices desde cero se requieren 6 para ROC, 14 para RSI, 20 para volumen relativo, 0 para flujo si hay volumen y 19 para el ancho de bandas. El ATR de 14 aparece en el índice 13 y su percentil móvil de 50 en el 62. El primer vector completo necesita **63 barras**, además de valores finitos.
- La etiqueta de 9.573, Ridge con horizonte tres, usa las aperturas i+2 e i+5. Ambas deben preceder al corte. En 51 días el último i posible es 45. El primer i posible sería 62. Hay **cero ejemplos**, también si se exigiera una clase. Los diez recibos históricos informan prefijo insuficiente. No se llegó al control posterior de clases ni al ajuste.
- El mínimo de 64 observaciones completas requiere al menos 131 días continuos para ese horizonte. El límite de 4.096 era un máximo. Cada segmento por separado merece su calentamiento y purga. El segmento anterior permitiría, por reloj, 1.043 − 62 − 5 = **976** ejemplos, sin construir ninguna etiqueta sobre el hueco. Corresponde comprobar los valores finitos y la dispersión objetivo por separado en el desarrollo autorizado.
- La implementación original comprobaba dos signos incluso en Ridge, que predice un valor continuo. En ASD-07 se distinguirán los requisitos de regresión y clasificación y se informará el motivo de cada rechazo. La regla sin modelo seguirá identificada aparte.

## Qué medía el puntaje

En [analytics.judge y freeze](https://github.com/Muriciod/quant-backtest/blob/ef7631c/quant_terminal/discovery/lab/analytics.py), menor retorno anual entre base y adverso menos 0,25 por la mayor caída de ambos, todo en fracciones. Empate por menor ordinal. Los filtros exigían al menos 30 cierres y 10 por mitad interior, ambas mitades positivas en base, adverso positivo, neto positivo sin la mejor operación, caída máxima de 15 %, ausencia de liquidación e indeterminación. La penalización de riesgo podía dejar el score bajo cero sin vetar. No había penalización continua de dispersión, concentración, complejidad o dependencia entre finalistas. Actividad era un piso. Exposición se medía, sin ajuste de ranking. La regularización de los estimadores era independiente del puntaje. La firma usaba activo, lado, entrada y salida exactos, por lo que dos salidas algo distintas podían duplicar una señal.

Se verificaron 9.261 principales, 1.721 brutas y 980 netas positivas, 97 elegibles y 42 trayectorias elegibles, con ordinales 6.173, 2.725 y 9.573. Las medianas de 15 min, 1 h, 4 h y día fueron respectivamente −7,9508 %, −3,7577 %, −0,3239 % y 0 %. En diario 657 de 1.340 no cerraron ninguna operación. Hay 0, 6, 61 y 30 elegibles por intervalo. No se infiere superioridad del Swing.

El exterior guardado confirma pérdidas brutas y netas en las primeras dos y cero actividad de la última. Se puede identificar el defecto de factibilidad de la tercera. Atribuir las otras dos pérdidas solo al score, a sobreajuste o a un régimen concreto excede la evidencia. Ninguna tasa de 2024 se usa para reordenar, rescatar, mutar o seleccionar. El nuevo criterio se registra antes de sus propios resultados.
