# ASD-06 · Verificación histórica de integración

El [registro previo](protocolo-asd-06.md) en eedd650 y el [inventario publicado](preflight-asd-06.md) en c19bdc2 preceden a las pruebas económicas. Se probaron los mismos ocho casos de integración con `qa.lab_history` sobre 2021–2023. El entrenamiento usa los prefijos anteriores. Las cifras corresponden solo a las dos mitades de 2023, sobre 10.000 USDT ficticios por configuración. No se habilitó la evaluación histórica exterior durante QA. La muestra de desarrollo ya se usó. No se optimizaron reglas por estas cifras.

| Prueba técnica | Cierres | Neto inicial | Neto corregido | Segundos de la tercera pasada | RSS al completar, MiB |
|---|---:|---:|---:|---:|---:|
| Flujo y actividad BTC 15 min |284|−8,0007 %|−8,0007 %|0,395|191|
| Igual con logística |145|−4,1064 %|−4,1064 %|0,246|202|
| Retroceso VWAP ETH 1 h y Ridge |5|−0,1934 %|−0,1934 %|0,498|186|
| Swing de tendencia 1 h en cuenta común |351|−5,0564 %|−5,6045 %|2,966|222|
| Momentum AVAX 4 h y árbol |39|−0,7948 %|−0,7948 %|0,728|189|
| Donchian LINK diario |13|−0,2003 %|−0,2198 %|0,419|183|
| Flujo y actividad ETH 5 min |260|−8,0120 %|−8,0120 %|0,742|213|
| Compresión NEAR 1 min |1.179|−7,9655 %|−7,9655 %|5,350|396|

Las ocho configuraciones perdieron después de costos. Los pocos cierres de dos de ellas no alcanzan para interpretar su estabilidad. El freno del 8 % bloquea nuevas entradas al alcanzar el umbral, sin limitar matemáticamente el resultado de una posición ya abierta.

## Tres pasadas y su trazabilidad

1. Primer control de cronología y conciliación Decimal. Huella del diario `4c32990f9b931f372260b56dada6cd0acfe9d35f75a46a5c88c0e61c15b5cf4e`.
2. Se impide mover el stop tras detectar una salida en la misma vela. Se redondean hacia cero las cantidades parciales según la unidad contable y se añade Brier descriptivo tras la predicción. Se conservan los cambios adversos. Huella `46c36fec2e588aad473edfa1d4be370ee9b6e259ca3557c04a990c86b929cfe1`. cProfile midió 17,46 s acumulados en las ocho evaluaciones, de los cuales 7,57 s corresponden a preparar paneles. El proceso completo tardó 129,53 s, afectado por espera de CPU con prioridad reducida.
3. Tras reutilizar la señal por firma, evitar calcular niveles estructurales sin uso y compartir paneles ya validados, 11,34 s de cálculo en los ocho casos, sin instrumentación y con prioridad normal. El máximo observado al terminar un ensayo bajó de 589 MiB en la segunda pasada a 396 MiB. Es una lectura puntual, no un límite de memoria. Huella `f6996428c4fe976fa6de88c3b3552271cb8796811e2b28469d539b7e0a8627ed`. La segunda y tercera serie de ocho detalles completos sin el campo de duración tienen la misma huella `9d787ed930fa916d6b1cabaf65ff23c65a6a5ca3ec56902c0c044c6a3262f0c0`.

Se conservaron los tres diarios privados. 24 cargos de integración, con tope acumulado de 100. Se verificaron balance por cierre, signos y costos, pagos durante posiciones abiertas, orden y ausencia de simultaneidad, purga de etiquetas y cierre de las posiciones antes del límite. Las diferencias de velocidad no se pueden atribuir solo al cambio de caché porque varían carga, instrumentación y prioridad. En una máquina ocupada el tiempo de arranque puede dominar una prueba breve.

La extrapolación aritmética para un proceso y ocho horas al ritmo medio de la última mezcla es de unos 20.300 despachos antes de contabilizar escritura, informes, sincronización y arranque. Los extremos de esa mezcla dan alrededor de 5.400 a 117.000. No son límites de confianza. Puede finalizar mucho antes por la agenda, los controles, el espacio, la carga simultánea o el presupuesto. El diario de la tercera pasada ocupa 1.216.512 bytes. La cantidad de operaciones es muy variable y el conjunto de un minuto puede exigir mucha más RAM. No se debe planificar suponiendo que se alcanzarán 120.000.
