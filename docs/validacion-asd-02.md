# ASD-02 · Verificación y límites

## Orden de los controles

La referencia [9a9b24f](https://github.com/Muriciod/quant-backtest/tree/9a9b24f130b1e5e674ad1b2a9f3890c71ea6c1c3) tenía 974 pruebas aprobadas en Windows con Python 3.11.8. Se publicó y se comprobó en GitHub el [protocolo previo](protocolo-asd-02.md) en [9fd253d](https://github.com/Muriciod/quant-backtest/commit/9fd253dc90b4cbe6c2b545e3304e0b81b6c6e6b9). SHA-256 de la receta con saltos LF, `9ad7bab41c8035cff05be5862595345da6c501a6fef727e6523bb9333d7ec4e9`. Los ensayos de ingeniería usan semillas distintas de las formales. No requieren precios reales ni aperturas de reservas.

## Ciclo 1 · Motor y reloj

- **Hallazgos y corrección.** Dos liquidaciones de financiación separadas por milisegundos podían esconder una caída si se agrupaban por hora. Se agrupan ahora por instante efectivo. Una insolvencia intrahoraria demostrable con las marcas podía quedar oculta al cierre. Ahora detiene la simulación. El margen del diagnóstico de fondeo podía mostrar la recuperación posterior a una infracción. Ahora se calcula al extremo probado.
- **Comprobación.** En una operación plana de dos unidades a 100, pagar 0,20 de comisiones y 0,08 de impacto deja −0,28 USDT antes de financiación. Un pago positivo de 1 pb resta 0,02 en largo y suma 0,02 en corto. Se probaron también tasas negativas, reversión en el instante del pago y 5 ms después, un movimiento favorable insuficiente para pagar costos, ambos lados, posiciones simultáneas, orden inverso, exposición y cierre causal. Las marcas extremas de varios símbolos solo delimitan una posibilidad.
- La sustitución de velas posteriores conserva los observables previos y las etiquetas maduras. Las fechas de reserva de las pruebas son ficticias. Falta de datos, huecos, duplicados, tasa inválida o pago con atraso de un minuto no habilitan una imputación. Se probaron las dos variantes de calendario y la sintética, cierre de día UTC, igualdad de pisos, falta de actividad y objetivo incierto.
- [5558b7b](https://github.com/Muriciod/quant-backtest/commit/5558b7b0c12548eeaaf790d3d8e91343c22d3500) dejó 57 pruebas focalizadas y 1.021 en la suite. [La segunda contabilidad](../research/audit_futures_0280.py) recalcula cantidades y lotes, pagos en (entrada, salida], ambos fills, caja, exposición, curvas, caída, rotación, riesgo y utilidad con 48 cifras. Los importes guardados como decimales se comparan con tolerancia de 10⁻¹⁶ USDT. Las vistas flotantes admiten redondeo. Se inyectaron alteraciones de 14 clases y todas se detectaron.

## Ciclo 2 · Selección, límites y recuperación

- **Hallazgos y corrección.** Un interior posterior puede incluir días de un exterior anterior. Se ocultaron todos los resultados detallados hasta el cierre íntegro, incluidos los motivos por métrica y los estados de evaluación en la actividad. La recuperación y la exportación respetan el mismo cierre. Los descartes totales y la carga de trabajo se mantienen visibles. El ZIP inicialmente solo contenía los ensayos JSON y la tabla general. Ahora incluye también decisiones y operaciones base en CSV y el dictamen con unidades.
- El buscador exige la grilla de 16 ordinales distintos por corte. Al cambiar las aperturas y cierres del primer exterior, se mantuvieron idénticas las huellas interiores y la regla previa. Se ensayaron empate, concentración, caída, pérdidas, efectivo, margen nulo y una media adversa desfavorable. La utilidad se contrastó también mediante la fórmula equivalente para dos utilidades, media menos un cuarto de su diferencia absoluta y menos el cargo por complejidad.
- Cada elección queda en una transacción previa con reloj UTC y huella. Se simularon dos ventanas del programa en el mismo perfil, caída abrupta del coordinador con trabajadores en paralelo y una pausa inmediatamente después de la elección. Se verifican las claves ya escritas al recuperar. En una interrupción abrupta de futuros se cargan además 30 s activos y 30 s CPU por trabajador más coordinador como margen conservador. Límites agotados, falta de espacio o vencimiento impiden seguir. La réplica desde otro diario compara 51 huellas de ensayo, excluyendo telemetría, identificador y fechas de ejecución.

### Dictamen sintético previo a toda adquisición

El [agregado reproducible](../results/discovery-0.28.0/calibration.json) conserva semilla de diseño por referencia a la receta, versiones, huellas, errores Monte Carlo y bandas de Wilson marginales del 95 %. Para cada fila se ejecutaron 12 campañas, cada una con tres elecciones. «Alguno» indica campañas con al menos un corte favorable. «Conjunto» aplica la decisión completa. «Efectivo» cuenta cortes de 36. «Estable» exige el mismo ordinal distinto de efectivo en tres cortes.

| Generador | Alguno / 12 | Conjunto / 12 | Efectivo / 36 | Estable / 12 |
| --- | ---: | ---: | ---: | ---: |
| Ruido independiente | 0 | 0 | 27 | 1 |
| Factor común | 0 | 0 | 20 | 0 |
| Colas pesadas | 4 | 0 | 21 | 1 |
| Volatilidad variable | 3 | 0 | 19 | 0 |
| Alternativa positiva | 12 | 12 | 0 | 3 |
| Alternativa negativa | 12 | 12 | 0 | 1 |
| Señal solo en BTC ficticio | 12 | 9 | 0 | 2 |
| Deriva débil frente a fricciones | 1 | 0 | 19 | 0 |

Se completaron 96 de 96 trayectorias sin sustituciones ni fallos. En la parcial hubo cero atribuciones falsas de 12 bajo la definición registrada. Con cero de 12, el límite superior marginal de Wilson llega al 24,25 %. Un error estándar binomial estimado en cero en ese extremo refleja la proporción observada. No permite descartar una tasa sustancial de falsos candidatos. La proporción de abstención usa el error estándar entre trayectorias, agrupando las tres ventanas. La detección de las dos alternativas fuertes no exige identidad del ordinal.

Se verificaron las 4.896 huellas, compromisos y recuentos. Hubo 4.608 pares configuración–corte, 9.216 interiores y 288 exteriores. Se contabilizaron 9.398 ajustes, 3.496.056 predicciones y 23.040 cuentas por escenario y período contando controles una sola vez. La conciliación abarcó 430.196 largos, 396.932 cortos y 478.375 pagos. Cuatro procesos de un hilo usaron 438,30 s de CPU medidos, 150,56 s de pared y 257.000.986 bytes con el resumen. El contador de procesos se muestreó cada 250 ms o al recibir un resultado, con reserva de 60 s de CPU para cierre y verificación. Los detalles y el diario de intentos quedan fuera de Git y de OneDrive.

**Integridad técnica aprobada para el preflight sin etiquetas. Calibración inconclusa para promoción.** La grilla es íntegra, pero los dos activos simulados y el calendario de 55 días no calibran un universo de cinco activos, regímenes reales, la dependencia de una historia larga ni todas las nulas parciales. No hay ajuste simultáneo para elegir entre generadores. La fase C sigue cerrada.

El 17/12/2026, antes de adquirir precios o tasas, las 1.054 pruebas pasaron en 118,98 s. Las 80 adicionales comprueban el nuevo alcance. El piloto continúa condicionado al registro remoto de este dictamen y a un preflight posterior, separado de toda medición económica histórica.

### Verificación histórica del ciclo 2

El [preflight](preflight-asd-02.md) se publicó y verificó en [af2f87a](https://github.com/Muriciod/quant-backtest/commit/af2f87acc762aa16178669a691a0bf8f15219868) después de 1.091 pruebas aprobadas y antes de las etiquetas. La reproducción requirió dos diarios nuevos. Ambos pasaron la conciliación y coincidieron en 51 de 51 huellas. Las marcas exactas de financiación no estaban en las respuestas. La sensibilidad a ±10 pb en el precio de cada pago aproximado fue nula en efectivo. Para la referencia principal, el efecto absoluto acumulado por corte con el signo más desfavorable fue de 0,01315, 0,00186 y 0,00659 USDT, respectivamente. No es una cota sobre el error real.

| Ejecución | CPU del cálculo | Tiempo activo | Pared con verificaciones | CPU de conciliación | Máximo de RAM de trabajadores | Diario |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primaria | 66,61 s | 38,01 s | 49,94 s | 10,13 s | 696,46 MiB | 11.689.984 bytes |
| Réplica | 66,45 s | 37,89 s | 50,53 s | 10,22 s | 695,36 MiB | 11.689.984 bytes |

La CPU de cálculo suma coordinador y procesos. La CPU de todo el proceso padre, incluido ese mismo coordinador, fue 14,55 y 15,53 s, respectivamente. No se suma como si fueran mediciones independientes. El resumen público se regeneró desde ambos diarios sin recalcular pronósticos. Su SHA-256 es `9d2fa1d07c236489336ae4492bd9fab949c1ccd0a0503fb915c3e6c3696a3e71`. La exportación privada de la primaria pasó la comprobación de todos los miembros ZIP y de las huellas individuales de los 51 JSON. Se recontaron 515.520 decisiones interiores, 7.776 operaciones base interiores y 43.710 pares de hora y activo con efectivo exterior. Generación y verificación de informe y ZIP consumieron 16,02 s de CPU en conjunto. El archivo ocupa 18.695.768 bytes y permanece fuera de Git.

En el [resumen del estudio](../results/discovery-0.28.0/README.md) constan el orden transaccional, el desglose y la decisión. Se cierra ASD-02 en abstención total sin cambios de signos, ventanas, costos, parámetros o umbrales. No se evaluaron los exteriores de reglas descartadas.
