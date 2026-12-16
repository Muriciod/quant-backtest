# Microestructura USDⓈ-M · Piloto técnico 0.14.0

**Se puede reconstruir el flujo ejecutado con resolución de un minuto para los cinco contratos en las dos fechas verificadas.** Se usaron los trades individuales. Los agregados discreparon del volumen oficial en 759 de los 14.400 minutos. El estudio de reversión OFA-01 sigue pendiente de cobertura. Dos fechas no alcanzan para evaluar una ventaja económica.

[Abrir el panel interactivo](flujo-0.14.0.html) · [Protocolo OFA-01 para 0.15.0](protocolo-0.14.0.md) · [Inventario del piloto](../results/micro-0.14.0/inventory.csv) · [Auditoría](../results/micro-0.14.0/audit.json) · [Inventario histórico previo](microestructura-0.14.0.md)

## Cómo leer el panel

Abrí el HTML en un navegador moderno con soporte de `DecompressionStream`. Funciona localmente y contiene los datos, sin bibliotecas externas. Seleccioná activo, día y velas de 1, 5 o 15 minutos. Pulsá una vela, las flechas o el deslizador. El panel derecho muestra todas las ejecuciones agrupadas por precio de esa vela. El botón «Ir al POC» centra la fila de mayor volumen. Los gráficos comparten el eje horario y muestran hasta 64 velas. Se ven precios posteriores al cursor para inspección histórica. Las métricas de cada vela solo usan su prefijo, salvo el spread de ejecución identificado como posterior.

Dos ejemplos reales para inspeccionar el 3 de febrero de 2024 en cinco minutos, hora UTC de apertura de la vela.

- **AVAX a las 14:10.** Se vendieron agresivamente 52.810 AVAX frente a 22.588 comprados. Con volumen 3,95 veces el habitual y delta relativo de −40,08 %, la vela abrió en 35,535 y cerró en 35,559. El predominio vendedor coincidió con un cierre más alto.
- **ETH a las 20:50.** Las compras agresivas sumaron 2.614,731 ETH y las ventas 926,643. Con delta relativo de +47,67 %, el precio pasó de 2.302,54 a 2.302,15. Predominaron compras y el cierre quedó por debajo de la apertura.

Son observaciones dentro de la vela. Por sí solas no acreditan absorción, presencia de un participante específico o una reversión posterior. No se midieron retornos futuros.

## Fuentes y control de calidad

Se eligió un sábado y un martes, 3 y 6 de febrero de 2024, antes de procesar los datos. Se verificaron 60 ZIP diarios de los perpetuos BTCUSDT, ETHUSDT, NEARUSDT, AVAXUSDT y LINKUSDT. Cada uno tiene su checksum, URL, bytes, cabecera y huellas del archivo y del checksum en el [inventario](../results/micro-0.14.0/inventory.csv). Los [originales locales](../market-data/raw/micro-0140/) conservan los manifiestos de la descarga inicial y las dos ampliaciones. La publicación de archivos de 2023 y 2024 en el [catálogo anterior](../results/carry-0.13.0/catalog.csv) no garantiza validez intradía. Se verificó contenido solo en las fechas indicadas.

| Fuente | Observaciones del piloto | ZIP en MB | CSV en MB | Interpretación |
|---|---:|---:|---:|---|
| trades | 10.894.896 | 97,42 | 565,65 | ID, precio, cantidad base, importe cotizado, tiempo de operación y comprador maker |
| aggTrades | 3.113.258 | 43,07 | 201,64 | ID agregado, precio, cantidad, primer y último ID, tiempo del agregado, comprador maker |
| klines 1m | 14.400 | 0,54 | 1,50 | OHLC, volumen base y cotizado, compras taker, cantidad de operaciones, apertura y cierre |
| bookTicker | 99.465.314 | 927,54 | 9.329,52 | ID de actualización, precios y cantidades de ambas puntas, tiempo de transacción y de evento |
| metrics | 2.880 | 0,12 | 0,31 | Hora UTC, símbolo, OI y valor cotizado, más ratios del proveedor |
| bookDepth | 288.000 filas | 4,46 | 16,03 | Instante, distancia porcentual firmada, profundidad e importe nominal |
| Funding | 30 pagos | reutilizado | reutilizado | Tasa, instante efectivo y marca publicada |

Se contrastaron los esquemas de negociación con [Binance Public Data](https://github.com/binance/binance-public-data). Los IDs ordenan operaciones con el mismo milisegundo. `is_buyer_maker=true` identifica comprador pasivo y vendedor agresor. El signo opuesto corresponde a compra agresiva. La cantidad indica unidades del subyacente. Los totales de volumen se consideran una sola vez. El archivo de agregados permite estudiar actividad agrupada pero pierde detalle temporal de las ejecuciones que componen cada grupo.

**Control de elección de fuente.** Se contrastaron ambos archivos con cada minuto oficial y se conservan los [recuentos de diferencias por campo](../results/micro-0.14.0/reconciliation.csv). Las columnas OHLC y de volumen del informe de reconciliación cuentan minutos discrepantes. `volume_difference` es la diferencia de volumen total de la jornada, en moneda base.

| Contrato | Minutos con volumen distinto en agregados, día 3 | Día 6 | Minutos con diferencia en individuales | Saltos de ID individuales, posiciones ausentes |
|---|---:|---:|---:|---:|
| BTC |108|163|0|16|
| ETH |121|224|0|13|
| NEAR |2|3|0|0|
| AVAX |25|16|0|2|
| LINK |47|50|0|86|

Los agregados difirieron también en compras taker en 362 minutos. El día 6 faltaron 0,118 BTC y 152 NEAR en su total respecto de las velas. La coincidencia diaria en las otras series no aseguró su distribución por minuto. La descarga adicional de individuales del martes costó 59,11 MB y resolvió las diferencias. No se desplazaron timestamps ni se imputaron operaciones. Los 117 IDs saltados se registran como anomalías de numeración. No prueban que falten 117 operaciones económicas. Los individuales conciliaron OHLC, cantidad negociada en ambas unidades, compras en ambas unidades y número de trades en todos los minutos. Estas fuentes comparten proveedor.

Los tiempos de trades, agregados, puntas y velas se procesan en milisegundos UTC. La vela incluye la apertura y excluye el límite siguiente. El último milisegundo oficial debe ser ese límite menos uno. `time` en [features.csv](../results/micro-0.14.0/features.csv) es el límite de cierre y `minute` el minuto inicial desde medianoche. Los campos de texto de métricas y bandas se leen en UTC. Los [pagos](../results/micro-0.14.0/funding.csv) se extraen del panel verificado de 0.13.0 con SHA-256 fijado, tres por símbolo y fecha, todos con marca. Su disponibilidad económica empieza en `paid_at`, sin convertir la tasa realizada en señal. [Reglas oficiales de funding](https://www.binance.com/en-AE/support/faq/detail/360033525031).

## Motor de flujo y estructura

El [módulo de microestructura](../src/quant_backtest/microstructure.py) agrega transacciones verificadas por instante y precio. [Footprint comprimido](../results/micro-0.14.0/footprint.csv.gz) contiene 1.681.043 filas de nivel y vela en las tres escalas. Las 18.240 velas incluyen los mismos trades reagrupados. No son observaciones independientes.

- Se mantienen precios exactos del archivo, sin agrupar ticks vecinos. El piloto exige que precio × 100.000 y cantidad × 10.000 sean enteros dentro del error numérico de lectura. El producto y los volúmenes se suman en enteros dentro de cada bloque, con protección de capacidad. Las métricas descriptivas se calculan en coma flotante. Se rechaza una precisión no admitida. Las escalas no representan un tick o lote contractual. No se lleva contabilidad de una cartera.
- En cada nivel, `buy` y `sell` son las cantidades de compra y venta agresiva. Delta es compra menos venta. `imbalance` vale +1 o −1 cuando un lado alcanza tres veces al opuesto al mismo precio, incluidos niveles unilaterales. `share` es la fracción del volumen de la vela. POC maximiza la suma y el empate se resuelve al precio inferior. El visor reagrupa los niveles de 1 min de la vela seleccionada.
- CVD acumula deltas desde las 00 UTC. VWAP divide importe cotizado acumulado entre cantidad acumulada. Delta relativo divide delta entre volumen. `pressure_change` mide el cambio de ese cociente. Volumen relativo usa la media de las 20 velas previas. `divergence` identifica signos opuestos del cambio en cierre y en CVD a cinco velas, con signo del movimiento de precio. Se dejan vacíos los tramos sin historia suficiente para las variables continuas.
- `buy_stall` y `sell_stall` marcan presión de al menos 40 % en el sentido correspondiente con volumen relativo ≥ 1,5 y avance en esa dirección ≤ 0,25 del rango medio anterior de 20 velas. Incluyen retroceso. `buy_fade` y `sell_fade` identifican caída de presión desde ≥ 40 % a menos de 20 % sin avance del cierre en ese sentido. A cinco minutos hubo una marca de presión sin avance por sentido, 55 de agotamiento comprador, 60 vendedor y 622 divergencias. Son aproximaciones descriptivas y no constituyen el evento completo.
- Se reutiliza [Structure](../src/quant_backtest/context.py) con dos velas a cada lado. Pivotes activos, ruptura, cambio de carácter y barrido aparecen en la vela de confirmación. Para evaluar un contacto se debe consultar el nivel ya conocido al cierre anterior. Cada sesión inicia sin estado de la jornada previa.

## Interés abierto

El [histórico de OI](../results/micro-0.14.0/oi.csv) contiene 288 mediciones por activo y día, espaciadas cinco minutos. La hora de generación no identifica la de recepción en el algoritmo. Se supone disponibilidad a `create_time` + 5 min y vigencia inferior a otros cinco minutos. Se selecciona hacia atrás el último dato disponible al cierre. No se adelanta ni interpola. El dato de las 23:55 entra en el cierre de medianoche. Para validación operativa habría que registrar la latencia de publicación. [Referencia oficial de OI](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics).

Se calculan cambio absoluto, fracción sobre la medición anterior y z del cambio porcentual contra la media y desviación muestral de los 20 cambios previos. Los cuadrantes cruzan el signo de esa variación con el cambio del precio entre los cierres inmediatamente anteriores a las dos mediciones. Quedan sin cuadrante las dos primeras filas por sesión. Se observaron 744 casos de precio y OI en alza y 682 de precio en baja con OI en alza. El OI agregado por sí solo no identifica quién inició una operación ni distingue apertura exclusiva de largos o cortos.

## Spread y costo de cruce

Se descargó `bookTicker` del martes después de comprobar coberturas superiores al 99,6 % en los cinco contratos del sábado. Añadió 570,68 MB para contrastar distribución horaria y la validez del reloj en otra sesión. [Cotizaciones elegidas](../results/micro-0.14.0/quotes.csv) · [Distribuciones por contrato, fecha y hora UTC](../results/micro-0.14.0/spread.csv).

Los archivos de BTC y ETH del martes alternaban dos secuencias de IDs disjuntas. Se detectaron 8.812.057 y 7.161.315 retrocesos del reloj de evento en el orden físico. Se separaron por ID, comprobando crecimiento estricto de IDs y tiempos no decrecientes en cada tramo, incluso entre bloques, y ausencia de solapamiento temporal entre tramos. Se retuvo la primera candidata de cada bloque y tramo, ordenando las candidatas por instante de evento y luego ID. No se exige que los IDs del BBO sean consecutivos.

Se tomó cada cierre de minuto como instante de observación. Se exigieron transaction_time y event_time estrictamente posteriores, con evento ≥ transacción, dentro de dos segundos y de la jornada, cantidades positivas y bid menor que ask. De 14.400 cierres se obtuvieron 14.382 cotizaciones. Diez cierres de medianoche quedan fuera por diseño y otros ocho no tuvieron punta admisible. No se arrastran precios. En 14.156 cotizaciones ambas puntas mostraban al menos 100 USDT cada una. Cantidad visible y tiempo de evento no garantizan ejecución ni representan la latencia real de red.

| Activo | Mediana día 3, pb | Mediana día 6, pb | P95 conjunto, pb | Demora mediana día 3 / 6, ms |
|---|---:|---:|---:|---:|
| BTC |0,0232|0,0233|0,0234|21 / 16|
| ETH |0,0433|0,0429|0,0435|17 / 13|
| NEAR |3,5205|3,6503|3,6934|84 / 80|
| AVAX |0,2776|0,2926|0,5533|39 / 63|
| LINK |0,5623|0,5340|0,5670|47 / 32|

Spread en pb = 10.000 × (ask − bid) / punto medio. Se descompone en costo comprador al ask y vendedor al bid respecto del mismo punto medio. Si se usa el precio de la punta, el spread ya está incorporado. Cualquier penalización adicional debe tener una fuente distinta. No se aplicó un segundo cargo. Las columnas `post_spread_bp` y `delay_ms` son posteriores al cierre y quedan fuera de los predictores.

Se estimó la correlación de Spearman del spread posterior con el rango relativo (máximo − mínimo sobre apertura, aproximación a volatilidad intraminuto) y el volumen base del minuto terminado. En ETH el martes fueron −0,334 y −0,205. En NEAR fueron +0,337 y +0,213. En AVAX la mediana horaria fue de 0,270 a 0,281 pb el sábado y de 0,289 a 0,295 el martes. Son muestras en las fronteras temporales, sin ponderación por duración. En mercados con spread de un tick, la normalización por precio puede dominar la correlación. No se infiere estacionalidad con dos jornadas.

## Qué mapas son posibles

| Información | Lo que permite observar |
|---|---|
| A · Volumen negociado | Las filas de Footprint y su intensidad muestran ejecuciones reales por precio e intervalo. |
| B · Profundidad agregada | Se validaron [28.800 instantáneas](../results/micro-0.14.0/depth.csv) con diez bandas firmadas de ±1 a ±5 %. Permiten representar profundidad acumulada por banda y tiempo, sin sumar bandas anidadas. El archivo de resultados resume las bandas. Los ZIP conservan cada medición. [Binance explica los rangos](https://www.binance.com/en-KZ/support/faq/detail/afd1ccded7ca41108b281c927fefa3a0). |
| C · Libro L2 histórico | Falta una instantánea de niveles seguida de actualizaciones secuenciales de cantidad por lado y precio, comprobación de `U/u/pu`, hora de recepción y reinicio ante pérdidas. [Procedimiento oficial](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly). Una reducción agregada no identifica cancelaciones individuales. |
| D · Liquidaciones | Haría falta una fuente de cierres forzosos con reglas de muestreo verificadas. Los niveles futuros de liquidación requerirían información privada de posiciones y garantías o un modelo explícito. No se reconstruyeron con OI, precios o volumen. |

## Recursos, reproducción y próxima decisión

Se midieron 48,53 GB libres antes de descargar. El [plan inicial](protocolo-0.14.0.md) estimó unos 444 MB más velas y 1,8–4,5 GB descomprimidos. Con las dos ampliaciones justificadas se conservaron **1,073 GB de ZIP** equivalentes a **10,115 GB de CSV** sin extraerlos a disco. Cada corrida genera 41,89 MB y el HTML autónomo 10,72 MB. Se usaron bloques de 100.000 filas y CSV comprimido para el detalle de precios. El tamaño del piloto y el uso secuencial permitieron evitar una dependencia adicional de Parquet.

En este equipo la primera lectura directa con Pandas alcanzó 5,30 GB por proceso porque el lector ZIP materializaba el miembro antes de formar bloques. Abrir el miembro en flujo redujo el máximo de memoria residente a **158 MB**. Dos corridas locales concurrentes con los originales ya descargados tardaron **110,7 y 111,8 segundos** por proceso, sin incluir el armado del visor. Los datos numéricos se mantuvieron idénticos al cambiar de lector.

El [verificador](../research/verify_0140.py) recalcula desde las velas oficiales las tres escalas, suma los niveles por lado, comprueba POC, CVD y VWAP y contrasta OI y tiempos de puntas. A 15 minutos compara también con el componente histórico de flujo de 0.5.0, sin reabrir su hipótesis. Las dos corridas coincidieron byte a byte en sus diez archivos y se verificó el panel con datos de ambas fechas. Las [instrucciones de reproducción](../TECHNICAL_GUIDE.md) mantienen las salidas separadas.

**OFA-01 se reserva para 0.15.0.** Se pidieron como mínimo 60 sesiones comunes de tres meses y 100 pares por sentido en al menos 30 fechas y tres activos. Solo se tienen dos sesiones. Las marcas de presión sin avance fueron escasas incluso antes de filtrar por pivote y confirmación. Conviene contar candidatos y controles posibles antes de ampliar las puntas. El catálogo de noviembre de 2023 a enero de 2024 suma 7,69 GB en individuales y 40,07 GB en BBO, sin contar velas, procesamiento ni réplicas. El conjunto completo consumiría casi todo el espacio inicial. Revisar capacidad y hacer primero el recuento causal con velas de un minuto y flujo taker verificados. Si ya falla el mínimo, documentarlo y evitar descargas adicionales. Si lo supera, verificar el detalle por precio y las puntas necesarias antes de medir desenlaces. Mantener cerrado 2025, sin optimizar umbrales y sin construir aún una estrategia ejecutable.
