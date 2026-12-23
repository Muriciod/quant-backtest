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

## Revisión contable y reproducción del proceso de cálculo

Después de la revisión de la cuenta se repitieron los ocho casos sin modificar reglas, activos, fechas, costos ni condiciones de selección. Se comprobó la solvencia en cada pago y se conservaron los máximos de marca de posiciones supervivientes para mediciones de caída posteriores. Se auditó el volumen de cada barra de ejecución después de simular, sin utilizarlo para elegir la entrada. La tabla conserva el resultado de la cuarta pasada.

| Configuración | Cierres | Neto base | Neto adverso | Caída máxima base | Pagos base | Segundos | RSS al terminar, MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Flujo BTC 15 min |284|−8,0007 %|−8,0293 %|8,0007 %|41|0,384|220|
| Flujo BTC 15 min con logística |145|−4,1064 %|−7,3670 %|4,1130 %|22|0,209|235|
| VWAP ETH 1 h con Ridge |5|−0,1934 %|−0,2417 %|0,5040 %|1|0,328|218|
| Swing 1 h en los cinco contratos |351|−5,6045 %|−7,9664 %|5,6925 %|304|1,928|252|
| Momentum AVAX 4 h con árbol |39|−0,7948 %|−0,9623 %|1,1743 %|103|0,373|218|
| Donchian LINK 1 día |13|−0,2198 %|−0,2421 %|0,4280 %|102|0,251|219|
| Flujo ETH 5 min |257|−7,9321 %|−8,0438 %|8,0005 %|9|0,624|243|
| Compresión NEAR 1 min |1.179|−7,9655 %|−8,0038 %|8,0098 %|23|3,464|425|

Ocho pérdidas netas tanto en base como en adverso. Ninguno de estos casos presentó una ejecución indeterminada. Al incluir los máximos de marca posteriores a la comprobación de supervivencia, el freno impidió tres entradas en ETH a 5 min. La medición anterior sigue registrada arriba. No se elimina ninguna variante por su signo.

La cuarta huella íntegra es `561999c6076e802009ddca4507b1a5b1f9a0c7d9954bca0533e06ee98208d88c`. La lista de los ocho detalles completos sin duración tiene huella canónica `453927989fc74428857c728c22c8553f9e4bb38d0711fccf866e9abeeae36472`. Se verificaron nuevamente por separado los importes, cantidades de salida, pagos y saldos sobre lo guardado. El mismo lanzador reprodujo el primer caso con un único cargo mediante el coordinador y el trabajador local. El detalle sin tiempos coincidió exactamente, `0f4995326365765977231e4ec432e50a34c60fe98d084a7d2020ba51490bead2`. Ambos paquetes de la reproducción se verificaron. La reproducción no ejecuta selección ni permite evaluar exteriores.

En total hay cinco diarios privados, **33 cargos sobre 100**, sin resultados de 2024. La última mezcla tardó 7,56 s dentro de las ocho simulaciones y 7,60 s contando también sus verificaciones inmediatas. El máximo de las lecturas al terminar cada caso fue 425 MiB. Una extrapolación lineal de las dos pasadas sin instrumentación da unos 20.300 a 30.500 ensayos en ocho horas antes de contabilizar el resto del procesamiento. El máximo de 120.000, la agenda, los cálculos simultáneos y la reserva de almacenamiento limitan la ejecución. La relación cambia con la modalidad y la cantidad de cierres.

## Repetición ficticia de la agenda

El ejercicio `python -m qa.lab_scale` procesó 93 propuestas sobre dos activos ficticios, 72 cargos, 47 controles contando roles compartidos, sin consultas externas. Con uno y dos procesos coincidió la huella económica `4c7740ba114e746efd21a0273865ef741069feda4007f9e86475f4a5d7c33d25`. Se midieron respectivamente 16,88 s y 19,02 s de pared incluido el informe privado, 10,25 y 14,81 s de CPU registrada, y 207 y 410 MiB RSS de trabajadores en la última lectura. Es una comprobación de reproducción entre procesos. Otras tareas activas y el arranque de cada proceso condicionan los tiempos. Se mantiene el valor inicial de un proceso.
