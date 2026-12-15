# Order Flow Research · presión vendedora extrema en Binance Spot

**Decisión de 0.5.0 · evidencia insuficiente. Hipótesis archivada.** No se habilita una estrategia ni se abre 2025. Los datos apuntan en una dirección desfavorable. A una hora, la media descriptiva de los eventos emparejados fue −1,05 puntos básicos antes de costos, −33,00 pb después de costos base y −9,62 pb frente al control comparable. La calibración falló antes de estudiar retornos y falta un año en la muestra emparejada. Se omiten el contraste anual y sus intervalos.

Se cierra formalmente el trabajo sobre EMA, Donchian, Bollinger, RSI, MACD y Momentum. Se mantienen los resultados, pérdidas, parámetros y decisiones de [0.3.0](informe-0.3.0.md), [0.4.0](informe-0.4.0.md) y [0.4.1](informe-0.4.1.md). Este experimento no utiliza sus señales ni selecciona ventanas en función de su rendimiento.

[Protocolo previo](protocolo-0.5.0.md) · [Simulación previa](../results/order-flow-0.5.0/calibration.json) · [Decisión en JSON](../results/order-flow-0.5.0/events/result.json) · [Registro de señales](../results/order-flow-0.5.0/events/signals.csv)

## 1. Datos y procedencia

Se validaron los pares BTC/USDT y ETH/USDT desde agosto de 2017 hasta diciembre de 2024. Se leyeron exclusivamente ZIP mensuales previos al corte. Los 712 originales y sus CHECKSUM estaban en la caché local. Se contrastaron los SHA-256 y se inspeccionaron los campos en 682.822 filas de los cuatro intervalos. Se usaron únicamente velas de 15m en la investigación. No se descargaron operaciones individuales.

| Intervalo | ZIP | Filas originales | Volumen cero |
|---|---:|---:|---:|
| 15m | 178 | 516.092 | 214 |
| 1h | 178 | 129.050 | 10 |
| 4h | 178 | 32.292 | 0 |
| 1d | 178 | 5.388 | 0 |

Se encontraron los doce campos originales, entre ellos OHLCV, volumen cotizado, número de operaciones, compra agresora en activo base y su contravalor cotizado. Las posiciones 7, 8, 9 y 10 con índice desde cero corresponden a los cuatro campos añadidos a Candle. Se validan números finitos, cantidades no negativas, recuento entero, coherencia de actividad y volumen comprador acotado por el total de su unidad. Se mantiene la compatibilidad con los CSV OHLCV de seis columnas. Sus campos adicionales quedan ausentes y no permiten calcular flujo por sí solos. [Formato oficial de velas](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/market) · [Archivos públicos y checksums](https://github.com/binance/binance-public-data#spot)

La grilla de 15m presentó 64 secuencias sin aperturas esperadas, 30 cierres irregulares y 162 aperturas desalineadas. Las incidencias se superponen e incluyen la cobertura inicial incompleta. Se conservaron 510.528 velas de días íntegros en 62 tramos separados. No se corrigieron timestamps ni se rellenaron huecos. Cada tramo tiene su propio hash y reinicia CVD, volumen medio y calentamiento de régimen.

[Fuentes](../results/order-flow-0.5.0/inputs/sources.csv) · [Incidencias](../results/order-flow-0.5.0/inputs/issues.csv) · [Recortes de diez columnas](../results/order-flow-0.5.0/inputs/segments.csv)

## 2. Definiciones y causalidad

| Métrica | Cálculo al cierre de la vela t |
|---|---|
| Compra agresora B | Taker buy base asset volume en BTC o ETH |
| Venta agresora S | Volumen base V menos B |
| Delta | B − S |
| CVD | Suma de deltas desde el inicio del tramo, incluida t |
| Desequilibrio I | (B − S) / V. Indefinido si V es cero |
| Volumen relativo | V dividido por el promedio de las 96 velas anteriores, excluida t. Indefinido con historial insuficiente o denominador cero |
| Desplazamiento | Cierre / apertura − 1 de t |

Los volúmenes de cotización se preservan por separado en USDT. El flujo agresor resume operaciones ejecutadas según el lado que tomó liquidez. **No mide directamente la profundidad del libro**, las órdenes pendientes, las cancelaciones, el spread ni el orden intravela de las operaciones. Una venta agresora puede coincidir con una subida del precio. Por eso el diseño no presupone una caída inicial.

La señal exige I ≤ −0,60, equivalente a ventas agresoras de al menos 80 % del volumen base, y volumen relativo ≥1. La evaluación supone una compra en la apertura de t+1, tras el cierre observado, y una venta en la apertura de t+5. La exposición dura 60 minutos. No se opera al cierre que define la señal. El supuesto de acceso a la apertura inmediata sin latencia puede resultar optimista.

Se retiene la primera ventana disponible por activo. Se reservan las seis velas t a t+5 incluso sin emparejamiento. El control es la señal neutral anterior más reciente con |I| ≤0,20, el mismo piso de volumen relativo, mismo símbolo, tramo, año UTC, bloque horario de seis horas, tendencia, volatilidad y banda de desplazamiento. Los cortes son −25, 0 y +25 pb, con igualdad asignada a la banda superior. La antigüedad máxima es 28 días. Su salida debe preceder a la señal extrema. Ninguna ventana seleccionada se reutiliza o se superpone con otra del mismo activo.

Tendencia y volatilidad se fijan antes de cada día UTC según [0.4.1](informe-0.4.1.md), con 21 cierres diarios previos. Variación de 20 días superior a 10 % implica alza, inferior a −10 % implica baja y el resto es lateral. Desviación diaria muestral anualizada por √365 de al menos 70 % implica alta volatilidad. Los controles se eligen sin consultar sus retornos posteriores. El emparejamiento permite comparar períodos con características observables similares, sin garantizar que los desequilibrios causen las diferencias.

## 3. Potencia y calibración previas al histórico

Dos estimandos primarios en pb. El primero es el retorno neto del evento frente a efectivo. El segundo es ese retorno menos el neto del control. Se requieren al menos +10 pb en ambos. El estimador previsto asigna el mismo peso a cada uno de siete años naturales de 2018 a 2024. Dentro de un año se promedian los pares de ambos activos juntos. Las coincidencias BTC/ETH comparten el grupo temporal. El año incompleto 2017 se describe aparte.

En 0.4.1 el bootstrap móvil de 10 días cubrió la media en apenas 67,2 % de las series con deriva persistente. Esta versión agrupa a una escala anual para conservar dependencia intranual y evita encadenar retornos de fechas discontinuas. El intervalo previsto para cada estimando es media anual de los siete grupos ± 3,143 × desviación muestral entre años / √7. El multiplicador t de seis grados de libertad representa aproximadamente 98 % bilateral marginal, con cobertura conjunta nominal conservadora por Bonferroni. Presupone medias anuales aproximadamente normales y suficientemente independientes. Con siete grupos, heterogeneidad extrema o dependencia interanual, esa aproximación es frágil. [Tabla t de NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3672.htm)

La planificación asumió 120 pb de desviación por diferencial y una alternativa de 10 pb. La aproximación inicial de 2.820 pares se elevó a **2.940 pares, 420 por año y al menos 100 de cada activo por año**. Es un mínimo sujeto a calibración. Se simularon 5.000 paneles por escenario con semilla 5003, siete años y 210 fechas con ambos activos por año. No se observaron retornos posteriores reales para seleccionar el diseño.

Los shocks gaussianos de evento y control son independientes entre sí y tienen desviación individual de 120/√2 pb. El diferencial comparte el shock del evento con el primer estimando. La correlación entre activos es cero en el primer escenario y 0,6 en los demás. Se simula directamente la media de ambos mediante la varianza equivalente. El AR(1) usa coeficiente 0,45 con varianza marginal constante. El cambio de volatilidad usa factores 0,5 y 1,5 en mitades. La deriva persistente añade al evento ±20 pb con probabilidad de cambio por fecha del 1 % y signo inicial equiprobable, sin reiniciar por año. Son pruebas de tensión, no estimaciones de la dinámica real.

| Escenario | Cobertura conjunta | Algún falso positivo | Ambos falsos positivos | Potencia conjunta |
|---|---:|---:|---:|---:|
| Independencia | 95,90 % | 2,20 % | 0,14 % | 86,34 % |
| Shocks compartidos | 96,12 % | 1,92 % | 0,12 % | 67,06 % |
| Autocorrelación | 96,38 % | 1,86 % | 0,14 % | 22,92 % |
| Volatilidad cambiante | 97,60 % | 1,28 % | 0,10 % | 57,68 % |
| Deriva persistente | 94,82 % | 2,38 % | 1,06 % | 16,64 % |

Se mide cobertura cuando ambos intervalos contienen el valor verdadero. Se cuenta un falso positivo si un límite inferior supera cero bajo la nula global. La potencia mide cuántas veces los dos límites inferiores superan cero con un desplazamiento real de +10 pb en ambos estimandos. El filtro económico de estimaciones ≥10 pb es adicional. Las tasas simuladas tienen error estándar de hasta 0,71 puntos porcentuales con 5.000 paneles. La simulación no replica la escasez real de pares ni todo el proceso de emparejamiento, y no prueba una superioridad universal frente al bootstrap.

**El protocolo falló en potencia antes de evaluar los retornos.** Cumplió los pisos de cobertura de 94 % y error familiar máximo de 6 % en los cinco escenarios. Solo el independiente llegó a la potencia requerida de 80 %. Se conservó el diseño. Todo resultado histórico siguiente es exploratorio.

## 4. Estudio de eventos y comparación histórica

| Año | Señales | Calentamiento | Solapamiento | Sin control | Pares | Bruto pb | Neto pb | Exceso pb |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2017 parcial | 1.508 | 747 | 285 | 230 | 246 | +7,79 | −24,19 | −16,02 |
| 2018 | 116 | 43 | 5 | 11 | 57 | −7,48 | −39,41 | −19,20 |
| 2019 | 85 | 22 | 5 | 9 | 49 | +0,86 | −31,10 | −1,22 |
| 2020 | 12 | 0 | 0 | 0 | 12 | +3,61 | −28,36 | −3,53 |
| 2021 | 1 | 0 | 0 | 1 | 0 | s/d | s/d | s/d |
| 2022 | 6 | 0 | 1 | 1 | 4 | +92,67 | +60,43 | +48,49 |
| 2023 | 39 | 0 | 4 | 1 | 34 | −7,53 | −39,46 | −11,37 |
| 2024 | 29 | 0 | 2 | 0 | 27 | +1,28 | −30,68 | −13,73 |

No hubo señales censuradas por falta de horizonte después del calentamiento. La frecuencia de eventos fue muy distinta en el arranque del mercado. Incluir 2017 en el análisis principal habría dado a sus 246 pares más peso que a los 183 posteriores juntos.

En 2018–2024 se observaron 288 señales, con 65 de calentamiento y 17 superpuestas. De las 206 evaluables, 183 obtuvieron control (88,8 %). Corresponden a 144 fechas UTC y 180 instantes distintos. El control precedió al evento en promedio 51,08 horas. Los desplazamientos medianos de evento y control fueron −12,73 y −12,81 pb. Los volúmenes relativos medianos fueron 1,61 y 1,32. La diferencia de intensidad residual puede confundir la comparación.

**Falta 2021 y solo se alcanzó el 6,2 % de los pares requeridos.** No se reemplazó ese año por cero, no se incorporó 2017 y no se recalculó el estimador sobre seis años. Sin las siete medias, el contraste primario y sus intervalos quedan sin estimar. Las cifras agrupadas son medias por par disponible, sin interpretar los pares como ensayos independientes.

### Ejecución y relevancia económica

El retorno sobre el desembolso total es P_salida × (1−s) × (1−c_salida) / [P_entrada × (1+s) × (1+c_entrada)] − 1. Se expresan tasas en fracción y se convierte el resultado a puntos básicos multiplicando por 10.000. El control paga sus propios costos. El deslizamiento está incluido una sola vez. No hay apalancamiento, reinversión o simulación de cartera.

| Eventos emparejados | Pares | Bruto pb | Base pb | Estrés pb | Control base pb | Diferencia base pb |
|---|---:|---:|---:|---:|---:|---:|
| BTC/USDT | 74 | +1,99 | −29,97 | −87,63 | −23,01 | −6,96 |
| ETH/USDT | 109 | −3,11 | −35,05 | −92,68 | −23,63 | −11,42 |
| Ambos | 183 | −1,05 | −33,00 | −90,64 | −23,38 | −9,62 |

Base supone 10 y 12 pb de comisión de entrada y salida, más 5 pb de deslizamiento por lado. Estrés usa 25/25/20 pb. Son escenarios predefinidos, sin asumir la tarifa de una cuenta particular. El costo medio base respecto del bruto fue 31,95 pb. La mediana neta fue −32,29 pb. Hubo 89 retornos brutos positivos (48,6 %), 32 netos positivos (17,5 %) y 84 eventos que superaron al control neto (45,9 %). Al incluir también los 23 eventos sin control, la media de los 206 fue −0,58 pb bruta y −32,53 pb neta. Esta última comprobación solo describe el efecto de la disponibilidad de controles.

### Tendencia y volatilidad previas

| Condición | Pares | Bruto pb | Base pb | Exceso pb | Neto positivo |
|---|---:|---:|---:|---:|---:|
| Alcista | 29 | −7,20 | −39,13 | −17,14 | 17,2 % |
| Bajista | 46 | −10,86 | −42,77 | −27,48 | 26,1 % |
| Lateral | 108 | +4,78 | −27,19 | +0,01 | 13,9 % |
| Alta volatilidad | 83 | −3,36 | −35,30 | −12,55 | 26,5 % |
| Baja volatilidad | 100 | +0,87 | −31,09 | −7,18 | 10,0 % |

Los dos ejes se superponen. La modesta recuperación bruta lateral no cubrió los costos ni produjo una ventaja relevante frente a controles similares. Los seis cruces de tendencia y volatilidad tuvieron medias netas negativas. Algunos tienen solo seis observaciones. Las diferencias son descriptivas, sin pruebas de interacción ni búsqueda de filtros.

[Recuento por activo y año](../results/order-flow-0.5.0/events/counts.csv) · [Comparación por año, activo y régimen](../results/order-flow-0.5.0/events/comparison.csv) · [Versiones, costos y hashes](../results/order-flow-0.5.0/events/metadata.json)

## 5. Decisión y verificación

Para aprobar se requerían calibración y tamaño suficientes, ambas medias de al menos +10 pb, ambos límites inferiores positivos, retorno base positivo por activo y media de estrés positiva. El descarte económico formal exigía un diseño suficiente y algún límite superior inferior al umbral. Al faltar potencia, pares y un año, se aplica la categoría **evidencia insuficiente**, con resultados descriptivos adversos. No se propone una implementación operativa, no se modifican parámetros y no se justifica una descarga masiva de transacciones para esta hipótesis. La reserva de 2025 permanece cerrada.

Se ejecutaron las 144 pruebas anteriores antes de desarrollar y pasaron las 164 finales. La cobertura de sentencias y ramas del paquete fue 93 %. La verificación independiente recalculó el universo con volúmenes en unidades de 10⁻⁸, verificó la unicidad y ausencia de solapamientos por activo y reconstruyó retornos de eventos y controles por unidades compradas y vendidas. Se contrastaron los archivos anteriores con sus hashes y réplicas sin reevaluar las estrategias.

La verificación detectó en la primera pasada 31 extremos omitidos al expirar el último control posible. Se corrigió la salida del bucle y se añadió una prueba de regresión. Los 31 quedaron registrados sin control, 29 en 2017 y 2 en 2019. Los 429 pares, incluidos los del año parcial, coincidieron antes y después de la corrección. Las dos ejecuciones finales coincidieron byte por byte en 71 archivos. Se usaron exclusivamente rangos hasta diciembre de 2024. Los datos reservados no se abrieron para comprobarlos.

El directorio oficial es [order-flow-0.5.0](../results/order-flow-0.5.0/). La réplica final es `results/order-flow-replica-0.5.0/`. Las carpetas `flow-0.5.0` y `flow-check-0.5.0` conservan los registros preliminares anteriores a la corrección y quedan fuera de la publicación.
