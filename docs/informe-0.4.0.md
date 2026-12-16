# Robustez estadística y validación · Quant Backtest 0.4.0

**Decisión. Mantener 2025 reservado.** Ninguna regla superó los filtros previos. EMA y Donchian tuvieron retornos medianos positivos en validación interna, con dependencia fuerte de pocas ganancias. Las otras cuatro reglas conservan el descarte provisional. La comparación conjunta no aporta evidencia suficiente de una ventaja frente a la compra pasiva. Los datos tampoco demuestran que toda posible ventaja sea cero.

[Diseño previo](protocolo-0.4.0.md) · [Auditoría de saldo y tamaño](sizing-0.4.0.md) · [Clasificación completa](../results/study-0.4.0/tables/classification.csv) · [Protocolo futuro](protocolo-futuro-2025.md)

## Alcance y trazabilidad

Se revisaron el motor, los controles de 0.3.0, las reglas de señal, el catálogo y los registros locales. Las 99 pruebas previas pasaron antes de implementar. El diseño se fijó antes de ejecutar la matriz. Se utilizaron únicamente cierres y aperturas observables hasta el final de 2024 en BTC/USDT y ETH/USDT spot, 1h y 4h. El extremo 2025-01-01 00:00 UTC indica el fin exclusivo de la última vela admisible. No se consultó el mercado reservado.

| Familia registrada | Trayectorias | Retorno negativo |
|---|---:|---:|
| Referencias históricas 0.2.0, incluidas las compras pasivas | 24 | 2 |
| Matriz original 0.3.0 | 288 | 174 |
| Tamaños porcentuales | 1.152 | 708 |
| Perturbaciones únicas de parámetros | 96 | 60 |
| Evaluaciones walk-forward | 144 | 66 |
| **Total** | **1.704** | **1.010** |

Las configuraciones comparten retornos y dependen unas de otras. Se retuvieron los escenarios sin costos, las alternativas perdedoras, los bloqueos y las coincidencias entre estrategias y controles. Las réplicas del mismo ID, comprobaciones contables, series sintéticas, controles ex post y escenarios aritméticos no añaden hipótesis de inversión. No se puede corregir por búsquedas externas sin registro.

Se reconstruyeron las métricas de las 312 corridas anteriores y las 67.395 órdenes de 0.3.0. Coincidieron los resultados históricos. Se conciliaron 6.463.440 decisiones y se registraron 137.034 cierres en la matriz. Los 25.383 rechazos históricos incluyen 21.081 reintentos consecutivos que no cambiaron el equity. El bloqueo del nominal fijo sí acortó la actividad en 38 corridas. Sus efectos, y la diferencia entre reserva de costos y exposición nominal, figuran en el [análisis emparejado](sizing-0.4.0.md).

## Aplicación del filtro histórico

Cada celda es una estrategia en un activo, una frecuencia y un semestre. Las cifras son medianas de ocho celdas de 2024 por estrategia, sin concatenar retornos ni formar carteras. Base usa entrada/salida/deslizamiento en puntos básicos de 10/12/5, estrés 25/25/20. DD es el máximo sobre cierres de velas. La columna de muestra cuenta celdas con al menos 30 operaciones cerradas.

| Regla | Sin costo | Base | Estrés | DD mediano | Peor DD | Muestra | Decisión conservada |
|---|---:|---:|---:|---:|---:|---:|---|
| EMA | 18,80 % | 17,32 % | 8,89 % | 13,33 % | 17,71 % | 4/8 | Inconclusa |
| Donchian | 11,03 % | 7,85 % | −3,13 % | 11,41 % | 16,33 % | 4/8 | Inconclusa |
| Bollinger | 2,35 % | −3,69 % | −22,10 % | 13,04 % | 24,17 % | 4/8 | Descarte provisional |
| RSI | −2,39 % | −4,61 % | −9,37 % | 11,26 % | 21,89 % | 1/8 | Descarte provisional |
| MACD | 10,91 % | −7,16 % | −34,34 % | 17,67 % | 31,25 % | 8/8 | Descarte provisional |
| Momentum | 12,21 % | −8,60 % | −28,49 % | 19,01 % | 37,47 % | 8/8 | Descarte provisional |

Se reutilizó la función de decisión de [0.3.0](protocolo-0.3.0.md). Para la revisión exige al menos seis celdas suficientes, exceso y estrés positivos, DD ≤25 %, peso de las tres mejores ganancias ≤50 % y estabilidad por mercado, frecuencia y régimen. Se mantienen las convenciones de mediana y la regla de descarte. El contraste causal de esta versión usa un pasivo fijado al inicio. En puntos porcentuales, los excesos medianos de retorno acumulado de EMA y Donchian frente al pasivo equiparado a posteriori fueron +7,88 y +1,56. Frente al presupuesto pasivo prefijado del 50 % fueron −5,36 y −13,57. El primero depende de la exposición finalmente observada. El segundo carga un riesgo de mercado distinto. Ninguno aísla por sí solo habilidad de entrada y salida.

### Régimen, costos y parámetros

En 2022 las 24 celdas originales base tuvieron media diaria negativa y 14 aun así superaron al control en media diaria. En el tramo de 2023 ninguna lo superó. En los dos semestres de 2024 fueron 0 y 5 de 24, respectivamente. La defensa en un mercado bajista y una ganancia absoluta son fenómenos distintos.

En validación, seis de las ocho celdas por regla corresponden a alza sostenida según la definición previa. El único mercado y semestre restante es ETH en la segunda mitad de 2024, repetido a dos frecuencias. No permite separar limpiamente activo y régimen. Momentum pasó de −25,93 % en 1h a +15,26 % en 4h y MACD de −19,12 % a +9,94 %. Donchian tuvo −1,76 % y +11,19 %. BTC y ETH comparten potenciales factores de riesgo y ambas frecuencias derivan de los mismos mercados.

La [perturbación única](../results/study-0.4.0/tables/parameters.csv) alargó una ventana por regla según el plan. Las medianas resultantes fueron EMA +17,90 %, Donchian +6,17 %, Bollinger −6,45 %, RSI −0,12 %, MACD −7,02 % y Momentum −6,56 %. Cambió el signo de dos celdas de RSI y una de Bollinger. Es una prueba local en una dirección. No justifica recalibrar ni declarar estabilidad global.

## Concentración y recuperación

Participación mediana en la suma de PnL neto positivo de operaciones cerradas. Los retornos de exclusión restan a cada equity final esos importes, manteniendo la posición abierta y el resto de los flujos. Si hay menos de k ganancias se restan todas. Sin ganancias la participación es indefinida.

| Regla | 1 mejor | 3 | 5 | 10 | Sin 1 | Sin 3 | Sin 5 | Sin 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EMA | 43,7 % | 76,2 % | 91,6 % | 99,4 % | −4,38 % | −11,86 % | −15,88 % | −17,10 % |
| Donchian | 41,5 % | 66,1 % | 80,2 % | 94,5 % | −3,63 % | −11,34 % | −14,58 % | −18,28 % |
| Bollinger | 11,4 % | 28,1 % | 39,6 % | 66,9 % | −5,30 % | −7,89 % | −9,91 % | −12,68 % |
| RSI | 25,0 % | 61,3 % | 85,2 % | 98,2 % | −7,03 % | −8,64 % | −9,65 % | −11,51 % |
| MACD | 14,8 % | 33,3 % | 48,0 % | 74,2 % | −15,78 % | −24,38 % | −30,33 % | −40,60 % |
| Momentum | 27,0 % | 53,6 % | 66,4 % | 86,2 % | −18,03 % | −27,49 % | −34,14 % | −43,12 % |

La tabla siguiente usa medianas entre celdas de los percentiles por operación cerrada en USDT. Racha es la máxima longitud consecutiva de pérdidas. Repetir suma otra vez el PnL de la peor racha por importe al resultado final. Recuperación mide del máximo anterior más reciente hasta igualarlo o superarlo, tomando el episodio completo más largo. Pendiente cuenta horas desde el último máximo al terminar la ventana. Los 48 finales quedaron debajo de su pico y su tiempo restante de recuperación es desconocido.

| Regla | P5 / P50 / P95 | Racha | Retorno al repetir | Recuperación h | Pendiente h |
|---|---:|---:|---:|---:|---:|
| EMA | −213 / −85 / 811 | 5 | 5,38 % | 990,5 | 1.905,5 |
| Donchian | −175 / −45 / 479 | 6,5 | 0,86 % | 1.353 | 2.003,5 |
| Bollinger | −278 / 21 / 119 | 3 | −10,49 % | 481,5 | 3.640 |
| RSI | −333 / 34 / 151 | 2,5 | −10,79 % | 1.054 | 3.750 |
| MACD | −166 / −38 / 282 | 9 | −15,01 % | 724 | 3.474 |
| Momentum | −132 / −29 / 234 | 10 | −16,52 % | 1.464 | 1.900,5 |

Estos [escenarios de sensibilidad](../results/study-0.4.0/tables/concentration.csv) son restas contables. Al mantener fijos el capital posterior, las órdenes y los costos implícitos de las demás operaciones, omiten cómo cambiarían las decisiones, el tamaño y los rechazos. No son trayectorias ejecutables ni pronósticos. El [historial completo](../results/study-0.4.0/trades.csv) conserva las operaciones por ID.

## Walk-forward sin ajuste

Dos pasos con capital reiniciado a 10.000 USDT y nominal de 5.000. El desarrollo del 25 de marzo al 31 de diciembre de 2023 precede a enero–junio de 2024. Ese primer semestre precede a julio–diciembre. Cada prueba usa las últimas 250 velas previas contiguas para actualizar indicadores. Las órdenes de calentamiento se descartan. Se conserva el ID del desarrollo, incluida su evaluación previa, sin entrenar ni elegir parámetros. Se excluyó cualquier puente sobre el hueco de marzo de 2023.

| Regla | S1 en frío | S1 previo | S2 en frío | S2 previo | Mediana con previo | Estrés con previo |
|---|---:|---:|---:|---:|---:|---:|
| EMA | 17,55 % | 14,89 % | 13,65 % | 13,29 % | 14,89 % | 7,36 % |
| Donchian | 4,75 % | 4,78 % | 7,85 % | 6,32 % | 6,32 % | −4,94 % |
| Bollinger | −2,20 % | −2,21 % | −8,85 % | −8,85 % | −3,70 % | −22,94 % |
| RSI | 1,48 % | 1,48 % | −9,37 % | −8,94 % | −3,38 % | −8,05 % |
| MACD | −7,16 % | −6,97 % | −3,93 % | −3,32 % | −6,97 % | −34,68 % |
| Momentum | −3,75 % | −2,75 % | −8,60 % | −9,81 % | −9,43 % | −29,93 % |

Previo significa indicadores calentados. Las últimas dos columnas resumen las ocho celdas directamente. Entre las [144 evaluaciones](../results/study-0.4.0/tables/walk_forward.csv) hubo 66 negativas. Con costos base, el calentamiento cambió el retorno de 36 de 48 y 24 terminaron con pérdidas. Los 4.546 rechazos de este análisis correspondieron a estrés. Las ventanas ya habían sido estudiadas y se solapan con 0.2.0. Evalúan la sensibilidad al inicio y la estabilidad cronológica dentro de la muestra disponible.

## Inferencia con dependencia temporal

El control de cada celda es Buy and Hold con presupuesto de 50 % inicial, o 25 % en las variantes de 25 %. Se compra en la segunda apertura con comisión incluida y los mismos costos. Sin venta forzada final. Cada día UTC se calcula r = E_final / E_anterior − 1, incluyendo el capital inicial para el primer día. Se usa la media aritmética, Sharpe con desviación muestral y factor √365 a tasa cero, y máximo de 1 − equity/pico sobre retornos diarios compuestos incluyendo el pico inicial. El exceso diario es la media de las diferencias emparejadas. El Sharpe diario y el drawdown diario difieren de las métricas por vela de la tabla histórica. La anualización es convencional y no corrige autocorrelación.

Se eligió Moving Block Bootstrap no circular porque permite conservar secuencias locales y usar exactamente los mismos días para cada mercado, regla y control dentro de una ventana. En cada una de las 10.000 réplicas se eligen con reemplazo inicios uniformes entre 0 y n−L, se encadenan bloques completos y se recorta el último a n días. Nunca se cruza de ventana ni se vuelve del final al inicio de una serie real. Las uniones aleatorias de retornos siguen rompiendo dependencia entre bloques. No se empalman precios. Se usa el generador NumPy con semilla compuesta por 4003, ordinal del primer día y L. El bloque central de 10 días representa dependencia de varios días sin consumir demasiada historia. Se contrasta con 5 y 20 sin escoger el resultado más favorable. [Künsch, 1989](https://doi.org/10.1214/aos/1176347265)

Las [5.112 filas por configuración y bloque](../results/study-0.4.0/stats/intervals.csv) incluyen las cuatro métricas con percentiles 2,5 y 97,5 marginales y mediana simulada. Los [20.448 histogramas](../results/study-0.4.0/stats/distributions.jsonl) guardan límites y frecuencias en 40 clases por ID, bloque y métrica. Se omite Sharpe con varianza nula o numéricamente indistinguible de cero. Se exige al menos 95 % de réplicas válidas y estimación observada finita para informar el intervalo. El mínimo fue 9.936 válidas. No se usan las réplicas como observaciones adicionales.

Por ejemplo, EMA 20/50, BTC, 1h, primer semestre de 2024, base fija, L = 10, ilustra la amplitud de la incertidumbre.

| Métrica | Observada | Intervalo marginal 95 % |
|---|---:|---:|
| Media diaria | 1,75 pb | [−12,46, 18,25] pb |
| Sharpe diario anualizado | 0,32 | [−2,79, 2,90] |
| Drawdown máximo diario | 12,97 % | [6,69 %, 25,56 %] |
| Diferencia media diaria | −11,36 pb | [−22,72, 2,88] pb |

![Las 48 celdas de validación base y sus intervalos de exceso](../results/study-0.4.0/tables/excess.svg)

Ningún intervalo de exceso de las 48 celdas quedó íntegramente por encima de cero. Once quedaron íntegramente por debajo en el análisis marginal. El tamaño efectivo orientativo de la media del diferencial usa n × γ₀ / [γ₀ + 2Σ(1−k/L)γₖ] para k de 1 a L−1, autocovarianzas con denominador n, acotado entre 1 y n. Se omite para series constantes o denominador no positivo. Con L = 10 varió de 149,7 a 184 días. Solo hay 18 bloques completos por semestre, o nueve con L = 20. Ni ese tamaño efectivo ni el número de días implican cientos de operaciones independientes. EMA tuvo entre 8 y 47 cierres por celda.

## Comparaciones múltiples y límites de la evidencia

Se usó una adaptación unilateral del [Reality Check de White](https://doi.org/10.1111/1468-0262.00152). En cada rango la hipótesis nula conjunta sostiene que ninguna configuración tiene esperanza de exceso diario positiva. Se toma el máximo de medias sin estandarizar. Todas las series del grupo tienen el mismo n. Para la distribución nula se resta de cada media simulada su esperanza condicional exacta según las frecuencias de inclusión del MBB, incluidos los extremos menos representados y la cola truncada. Luego se toma el máximo conjunto de cada réplica. La cola se estima como (1 + réplicas ≥ observado) / 10.001. Se conservan todas las alternativas, incluidas las pobres, que pueden restar potencia al contraste.

Se corrigen por [Holm](https://search.r-project.org/R/refmans/stats/html/p.adjust.html) los cinco valores p globales por longitud, sin suponer independencia entre ventanas. Por celda se usa la cola del máximo de su ventana multiplicada por cinco y limitada a uno. Umbral 5 %. Los bloques alternativos diagnostican sensibilidad. El contraste decisorio es el de 10 días.

| Tramo UTC | Celdas | Exceso positivo | p global L5 | p global L10 | p global L20 | p Holm L10 |
|---|---:|---:|---:|---:|---:|---:|
| 2022 | 384 | 235 | 0,523 | 0,472 | 0,485 | 1,000 |
| 25 mar–dic 2023 | 384 | 5 | 0,981 | 0,990 | 0,996 | 1,000 |
| S1 2024 | 456 | 8 | 0,954 | 0,961 | 0,954 | 1,000 |
| S2 2024 | 456 | 97 | 0,610 | 0,613 | 0,601 | 1,000 |
| 25 mar 2023–dic 2024, archivo 0.2.0 | 24 | 8 | 0,787 | 0,793 | 0,793 | 1,000 |

A L = 10 hubo 20 valores p individuales sin ajuste ≤0,05, 15 de ellos sin costos. Ninguno sobrevivió al ajuste. Con L = 5 y L = 20 fueron 13 y 25 antes del ajuste y cero después. El [resultado conjunto](../results/study-0.4.0/stats/multiple_testing.csv) es compatible con variación muestral. Un p ajustado de uno no es una probabilidad de que la hipótesis nula sea cierta.

Se descartó el [Deflated Sharpe Ratio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551) para este estudio. No hay una estimación defendible del número de ensayos independientes ni una referencia común de Sharpe máximo con horizontes heterogéneos y familias fuertemente solapadas. Usar 1.704 ensayos independientes falsearía esa estructura.

Los intervalos son aproximaciones exploratorias. Requieren dependencia débil y estabilidad local. Cambios de volatilidad, tendencias, bloqueos por saldo, posiciones que atraviesan días, escasez de extremos y ventanas cortas pueden alterar mucho su cobertura. El drawdown depende del orden completo de los retornos, por lo que sus percentiles son especialmente sensibles. El remuestreo de retornos netos no recalcula señales ni saldos en mercados hipotéticos. El máximo sin estandarizar es sensible a las series más volátiles. La reutilización de datos históricos impide interpretar estos resultados como una prueba final independiente.

## Verificación y reproducción

Pasaron **130 pruebas**, incluidas las 99 anteriores y 31 nuevas. La cobertura conjunta de sentencias y ramas fue 92 % en `src/quant_backtest`. Esa cifra excluye los scripts de investigación. Se verificaron con pruebas sintéticas los flujos de compra y venta con fracciones exactas, rechazos, intención y vencimiento, independencia de la vela futura, calentamiento, huecos, fecha de corte, recuperación, concentración, máximo conjunto, Holm y resultados simulados contra trayectorias compuestas explícitamente. Las pruebas de red siguieron usando datos simulados.

Las dos ejecuciones finales de los [tres comandos](../TECHNICAL_GUIDE.md) generaron los mismos 17 archivos byte por byte. El [registro de hashes](sha256-0.4.0.txt) permite verificar la publicación. Se comprobaron los conteos de las 20.448 distribuciones, las relaciones de fechas y órdenes y las cuatro estadísticas observadas con un cálculo directo sobre las 1.704 series diarias. El [entorno](../results/study-0.4.0/environment.json) identifica los insumos. Las rutas de los hashes del entorno usan separadores del sistema operativo de origen.

El directorio oficial es [study-0.4.0](../results/study-0.4.0/). La carpeta `validation-0.4.0` conserva un intento interrumpido al leer la etiqueta histórica `estres`, que ahora se traduce a `stress`. En `robustness-0.4.0` quedó la primera auditoría completa. Ampliar la comprobación al nominal y la cantidad cambió la magnitud del residuo de redondeo en tres configuraciones porcentuales. Se mantuvieron los resultados financieros y estadísticos. La réplica final está en `replica-0.4.0`. Los registros repetidos de un mismo ID se contabilizan una sola vez.

## Decisión operativa

No hay pares de activo y frecuencia con evidencia positiva ajustada en ambos semestres. Las seis medianas sin las tres mejores ganancias son negativas. Ninguna regla supera el filtro original ni las condiciones adicionales del protocolo. Se recomienda conservar la reserva, mantener la referencia contable y reunir más evidencia de regímenes distintos con datos autorizados anteriores al corte antes de plantear otra prueba.
