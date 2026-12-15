# Research Feasibility Engine · 0.6.0

**Ninguna de las tres hipótesis pasa a investigación histórica con este diseño.** Intraday Session Effects ofrece la mayor cobertura, con 5.050 pares y los 28 trimestres representados. Aun así, la potencia para detectar +10 puntos básicos (pb) en ambos contrastes cae al 47,8 % con dependencia semanal. Volatility Compression Breakout alcanza 18,8 % en ese escenario. Cross-Sectional Relative Strength queda limitada por el inventario y la falta de membresía contemporánea.

Se mantuvo 2025 reservado. El preflight evaluó características observables al momento de la señal y la disponibilidad temporal de las ventanas. Sus salidas contienen calendarios, hipótesis y resultados de simulación sintética. Los estudios anteriores se conservaron.

[Protocolo previo](protocolo-0.6.0.md) · [Registro y hashes](../results/research-feasibility-0.6.0/preflight/registration.json) · [Comparación](../results/research-feasibility-0.6.0/preflight/comparison.csv) · [Decisión](../results/research-feasibility-0.6.0/preflight/result.json)

## Auditoría del flujo archivado

Se contrastaron **178 ZIP de 15m y 516.092 filas originales** con los hashes de 0.5.0. Ambos activos tienen archivos desde agosto de 2017 y, en 2017, el primer día completo admisible fue el 18 de agosto. Desde la primera fila, los archivos usan milisegundos UTC y doce campos con el mismo orden. El volumen base mide BTC o ETH, el volumen cotizado mide USDT y la compra agresora es la parte ejecutada por compradores que toman liquidez. La venta agresora se obtiene como total menos compras agresoras. [Esquema de Binance Public Data](https://github.com/binance/binance-public-data#klines)

El volumen comprador estuvo dentro del total en ambas unidades en las 516.092 filas. El precio medio implícito en volumen total cotizado/base y el de las operaciones compradoras y vendedoras quedó dentro del rango de precios de la vela, con tolerancia de redondeo. Los recuentos de operaciones fueron enteros no negativos y coherentes con actividad positiva. Se observaron 162 aperturas desalineadas y 32 filas cuya duración declarada difiere de 15 minutos menos 1 ms en la inspección bruta. El proceso anterior había excluido días afectados y dejado 510.528 velas en 62 tramos. Las 180 velas sin volumen que subsisten en dichos tramos son de 2017. El cálculo de señales requiere volumen positivo.

| Período | Velas válidas | Con referencia de volumen | Extremos sin piso de volumen | Señales de 0.5.0 | Señales por mil velas |
|---|---:|---:|---:|---:|---:|
| 2017 parcial | 25.728 | 25.152 | 4.275 | 1.508 | 58,613 |
| 2018–2024 | 484.800 | 479.424 | 607 | 288 | 0,594 |

La tasa por vela de 2017 fue **98,7 veces** la posterior. Sin el piso de volumen relativo, la participación de extremos entre velas con actividad fue 16,73 % en 2017 y 0,125 % después. Usando la proporción cotizada como control diagnóstico, el recuento de extremos fue 4.268 frente a 606. La diferencia persiste en las dos unidades y con denominadores explícitos. Se reproducen los registros archivados por año y activo.

| Serie | Compras agresoras P10–P90 en 2017 | P10–P90 en 2018 | Operaciones medianas por vela en 2017 | En 2018 | Volumen USDT mediano en 2017 | En 2018 |
|---|---:|---:|---:|---:|---:|---:|
| BTC/USDT | 14,5–77,8 % | 39,9–64,4 % | 120 | 1.915 | 92.233 | 2.117.547 |
| ETH/USDT | 8,9–83,6 % | 36,5–66,5 % | 84 | 1.128 | 29.561 | 617.685 |

Las señales combinadas cayeron de 466 en octubre de 2017 a 244 en noviembre y 17 en diciembre, con 5.952, 5.760 y 5.760 velas válidas. La caída empieza dentro del mismo año. Las colas de desequilibrio más anchas y el menor volumen y número de transacciones son consistentes con un cambio en las condiciones de negociación. El archivo agregado no identifica qué fracción corresponde a estructura del mercado, composición de participantes o prácticas del proveedor. Las pruebas de coherencia no detectaron un cambio de unidades o ausencia de los campos. Esta auditoría reproduce la frecuencia con la definición congelada. Se dejó archivada la hipótesis de rendimiento de 0.5.0.

[Auditoría anual por activo](../results/research-feasibility-0.6.0/audit/yearly.csv) · [Detalle mensual](../results/research-feasibility-0.6.0/audit/monthly.csv) · [Validación por ZIP](../results/research-feasibility-0.6.0/audit/coverage.csv)

## Registro y disponibilidad de eventos

Las tres definiciones v1.0.0 incluyen motivación, cobertura, señal, horizonte, benchmark, costos, ventaja neta mínima, método de inferencia y criterios de aprobación. Se fijaron antes del preflight y cada corrida conserva una copia exacta. Para las dos hipótesis de 15m se examinaron BTC/USDT y ETH/USDT de enero de 2018 a diciembre de 2024. La vela de señal de A puede usar su cierre y rangos anteriores. B se genera mediante timestamps, con apertura hipotética a las 13 UTC frente a una ventana comparable a las 01 UTC del mismo día. Los archivos de salida contienen únicamente claves, fechas y disponibilidad del control.

| Hipótesis | Señales | Solapadas | Censuradas | Sin control | Pares | Pares por activo BTC / ETH | Días / semanas / trimestres con pares |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Compresión y ruptura | 2.393 | 763 | 1 | 399 | 1.230 | 613 / 617 | 690 / 313 / 28 |
| B · Sesiones | 5.050 | 0 | 0 | 0 | 5.050 | 2.525 / 2.525 | 2.525 / 366 / 28 |
| C · Fuerza relativa | s/d | s/d | s/d | s/d | s/d | s/d | s/d |

A produjo 4,94 señales por mil velas y encontró control para el 75,5 % de las ventanas evaluables. B produjo 10,42 señales por mil velas, una por día completo y activo. Se requieren al menos 24 trimestres, siete años con pares, 100 pares por activo y 50 % de controles. A y B pasan esa parte del filtro.

| Año | A · pares | B · pares |
|---|---:|---:|
| 2018 | 132 | 710 |
| 2019 | 146 | 718 |
| 2020 | 132 | 716 |
| 2021 | 98 | 716 |
| 2022 | 165 | 730 |
| 2023 | 304 | 728 |
| 2024 | 253 | 732 |

El número de trimestres es una unidad de agrupación. Por sí solo no demuestra independencia. Para C, hay dos series spot diarias verificadas frente a las 20 requeridas y falta un historial de elegibilidad con altas, bajas y salidas. Esos insumos permitirían evaluar la composición histórica sin seleccionar únicamente sobrevivientes. La falta de insumos deja indefinidos el número de rankings elegibles y su potencia.

[Año y activo para A](../results/research-feasibility-0.6.0/preflight/volatility-compression-breakout.v1.0.0/annual.csv) · [Año y activo para B](../results/research-feasibility-0.6.0/preflight/intraday-session-effects.v1.0.0/annual.csv) · [Disponibilidad C](../results/research-feasibility-0.6.0/preflight/cross-sectional-relative-strength.v1.0.0/result.json)

## Potencia, tamaño requerido y error estadístico

Se simularon 5.000 paneles por escenario bajo la nula, con una desviación prevista de 120 pb para el diferencial individual. La alternativa desplaza ambos estimandos en +10 pb. Se asigna el mismo peso a cada trimestre con pares y se conserva la diversidad de conteos y fechas del calendario observado. Los contrastes comparten el shock de evento. Los escenarios comparten fracciones de varianza intradía o semanal y alteran escala o deriva trimestral según el protocolo. Son supuestos fijados previamente. La desviación y la dependencia de resultados económicos reales siguen sin estimarse.

| Hipótesis y escenario | Potencia conjunta a +10 pb | Cobertura conjunta | Algún falso positivo | Mínimo detectable al 80 % |
|---|---:|---:|---:|---:|
| A · Independiente | 56,9 % | 96,4 % | 1,9 % | 12,47 pb |
| A · Día compartido | 31,5 % | 97,2 % | 1,5 % | 16,40 pb |
| A · Semana compartida | 18,8 % | 96,3 % | 1,7 % | 20,37 pb |
| A · Cambio de escala | 24,4 % | 97,1 % | 1,3 % | 18,51 pb |
| A · Deriva persistente | 29,8 % | 91,6 % | 4,3 % | 18,39 pb |
| B · Independiente | 99,9 % | 96,8 % | 1,6 % | 5,70 pb |
| B · Día compartido | 98,3 % | 97,2 % | 1,5 % | 7,17 pb |
| B · Semana compartida | 47,8 % | 96,2 % | 1,8 % | 13,57 pb |
| B · Cambio de escala | 91,4 % | 97,1 % | 1,4 % | 8,51 pb |
| B · Deriva persistente | 74,3 % | 81,0 % | 9,4 % | 10,76 pb |

La cobertura exige que ambos intervalos incluyan el valor verdadero. La potencia exige que ambos límites inferiores superen cero. La ventaja mínima detectable se estima con el percentil de los desplazamientos conjuntos necesarios para alcanzar la potencia objetivo. Cuando la cobertura o los falsos positivos fallan, esa magnitud describe sensibilidad de la prueba y carece de la calibración requerida. Con 5.000 paneles, el error estándar Monte Carlo de una tasa porcentual es como máximo 0,71 puntos.

La cantidad independiente equivalente se estima como 120² dividido por la varianza simulada de la media del diferencial. El mínimo entre escenarios fue aproximadamente 388 pares para A y 808 para B. Es una equivalencia de varianza condicionada a supuestos, no un conteo de observaciones independientes.

El diseño prospectivo equilibrado probó entre 112 y 23.296 pares, manteniendo el mismo número de trimestres y semanas disponibles por trimestre. En esa rejilla, 2.912 pares fue el primer tamaño con potencia de al menos 80 % bajo independencia y shocks diarios. Con cambio de escala el primer tamaño fue 5.824. **Ningún tamaño probado cumplió los tres criterios en todos los escenarios.** Con 23.296 pares, la potencia mínima fue 43,7 % y la menor cobertura 82,1 %. Aumentar pares dentro de los mismos grupos puede dejar intacta parte de la incertidumbre compartida. Los tamaños prospectivos son escenarios de planificación, con distribución diaria distinta de la agenda observada. En particular, su potencia no tiene por qué coincidir con la de B a un tamaño parecido.

[Potencia A](../results/research-feasibility-0.6.0/preflight/volatility-compression-breakout.v1.0.0/power.csv) · [Potencia B](../results/research-feasibility-0.6.0/preflight/intraday-session-effects.v1.0.0/power.csv) · [Tamaños prospectivos](../results/research-feasibility-0.6.0/preflight/intraday-session-effects.v1.0.0/prospective.csv)

## Viabilidad económica

El rendimiento absoluto bruto es la variación del precio desde la apertura prevista de entrada hasta la salida. El neto considera el desembolso de compra y el efectivo entregado al vender. El exceso bruto compara retornos brutos con el benchmark y el exceso neto compara los dos retornos después de sus costos respectivos. Si ambos pagan las mismas tasas en A o B, el exceso neto es el exceso bruto multiplicado por la retención. Para C, el cálculo por vuelta es preliminar. Una comparación de carteras requiere costos según la rotación de ambas.

Se aplica el factor de retención (1−deslizamiento) × (1−comisión de salida) / [(1+deslizamiento) × (1+comisión de entrada)]. El retorno neto sería retorno bruto más uno, multiplicado por el factor, menos uno.

| Escenario | Arrastre a precio constante | Movimiento bruto de equilibrio | Bruto para +10 pb netos absolutos | Exceso bruto para +10 pb netos con costos iguales |
|---|---:|---:|---:|---:|
| Base · 10 / 12 / 5 pb | −31,95 pb | +32,05 pb | +42,09 pb | +10,03 pb |
| Estrés · 25 / 25 / 20 pb | −89,60 pb | +90,41 pb | +100,50 pb | +10,09 pb |

Los valores son umbrales algebraicos para un ciclo compra–venta, con comisiones de entrada, salida y deslizamiento por lado. Ninguna cifra de esta tabla surge de observar lo que ocurrió después de una señal.

## Clasificación y verificación

| Hipótesis | Clasificación | Motivo |
|---|---|---|
| Volatility Compression Breakout | **INVIABLE** | Potencia insuficiente incluso con independencia. Cobertura inferior al mínimo con deriva persistente. |
| Intraday Session Effects | **INVIABLE** | Alta frecuencia y buenos controles, pero falla potencia semanal y falla cobertura y error con deriva persistente. |
| Cross-Sectional Relative Strength | **LIMITADA** | El catálogo solo ofrece 2 de las 20 series requeridas y falta el universo contemporáneo. |

La clasificación se refiere a los datos, umbrales y diseño registrados. Se mantiene vacía la recomendación para una investigación completa. La decisión conserva la ventaja objetivo de 10 pb y el nivel de potencia de 80 %.

Se ejecutaron las 164 pruebas anteriores antes de los cambios y pasaron las 172 finales. La réplica reprodujo los 22 archivos de 0.6.0 byte por byte. Se compararon los 71 archivos de 0.5.0 con su réplica, se comprobó el límite temporal de las salidas y se revisaron horizontes, antigüedad, reutilización y solapamiento de ventanas. En una ejecución preliminar, la ruta de la caché se resolvió con un directorio de más y reportó cero activos. Se corrigió la ruta y se generaron dos ejecuciones completas en directorios nuevos. La salida oficial es `results/research-feasibility-0.6.0/`. El directorio `results/feasibility-0.6.0/` conserva esa comprobación preliminar.
