# OFA-01 · ¿La presión agresora con poco avance anticipa una reversión?

**Decisión de 0.15.0 · Evidencia insuficiente.** En 92 fechas UTC se encontró un solo long, en BTC, y ningún short confirmado. El long perdió 0,1112 USDT por cada 100 USDT hipotéticos en 30 minutos. No hubo un control anterior comparable dentro del período. La observación describe un costo y un movimiento adverso. No permite estimar una ventaja ni concluir que el patrón sea económicamente desfavorable. Queda suspendido el desarrollo operativo para 0.16.0.

[Inspeccionar los 54 episodios](ofa-0.15.0.html) · [Recuento por sesión](../results/ofa-preflight-0.15.0/counts.csv) · [Resultados por contrato](../results/ofa-0.15.0/summary.csv) · [Decisión registrada](../results/ofa-0.15.0/decision.json)

## Diseño y alcance

Se conservó el [protocolo de 0.14.0](protocolo-0.14.0.md), SHA-256 `3f18bc7ab2c553c372782626a4542398de72dbcaac51d66e08002672c717b5c6`. Se documentaron las [aclaraciones previas](aclaraciones-0.15.0.md) y la [regla de calidad](calidad-0.15.0.md) antes de seleccionar. Se verificaron las 364 pruebas preexistentes. El período va del 1 de noviembre de 2023 al 31 de enero de 2024. Es nuevo para OFA-01, con contexto horario ya estudiado. Las dos jornadas piloto de febrero no se incorporaron. Todo 2025 sigue reservado.

Se estudió la misma regla en BTC, ETH, NEAR, AVAX y LINK, perpetuos USDT. El lado agresor se infiere de la marca del comprador como maker en operaciones individuales. Sin datos de órdenes pendientes, cancelaciones o reposición de profundidad, las ejecuciones no identifican absorción pasiva.

1. Al comenzar cada día se reiniciaron los indicadores. Se agregaron minutos cerrados a velas de cinco minutos. El pivote activo debía estar confirmado al cierre anterior con dos velas a cada lado. El extremo del contacto debía distar a lo sumo 5 pb del nivel.
2. Se exigieron volumen de al menos 1,5 veces la media previa de 20 velas, avance adverso máximo de un cuarto del rango medio previo y delta relativo ≤ −40 % para long o ≥ +40 % para short. Se verificó con ejecuciones la relación mínima de 3 a 1 en el cuarto inferior vendedor o superior comprador, incluida la frontera.
3. Para confirmar, la vela siguiente debía cerrar estrictamente más allá del nivel y del extremo opuesto de la candidata. Solo entonces existía señal. CVD, OI, VWAP, regímenes y puntas no participaron en esa decisión.
4. Los controles requerían la misma estructura, volumen, avance limitado y confirmación con |delta relativo| ≤ 10 %. Se buscó el más reciente disponible del mismo contrato, dirección y bloque UTC de seis horas dentro de los 28 días previos. Se reservaron ventanas completas por activo desde el contacto hasta la salida más dos segundos, sin solapamiento ni reutilización.
5. Se cerró el [preflight sin desenlaces](../results/ofa-preflight-0.15.0/preflight.json) y se fijó el hash de las [señales](../results/ofa-preflight-0.15.0/signals.json) antes de obtener cotizaciones. Solo se valoraron ventanas autorizadas a 30 minutos. Los rechazos carecen de retorno imputado. No se probaron variantes para cambiar la decisión.

## De los minutos a la muestra

Se leyeron 662.400 minutos de 460 sesiones contrato-día. Tras una exclusión quedaron 660.960 minutos en 459 sesiones, 132.192 velas de cinco minutos y 123.012 observaciones por sentido tras el calentamiento diario. Ambos sentidos usan las mismas velas.

| Etapa | Long | Short |
|---|---:|---:|
| Extremo próximo al pivote previo | 8.191 | 8.794 |
| Además volumen y avance admisibles | 277 | 279 |
| Además presión direccional | 4 | 5 |
| Además relación de 3 a 1 en el cuarto extremo | 1 | 3 |
| Señal confirmada | 1 | 0 |
| Señales superpuestas o censuradas | 0 | 0 |
| Señales sin control | 1 | 0 |
| Pares comparables | 0 | 0 |

Como diagnóstico adicional se conservaron 33 episodios long y 21 short con presión, volumen y avance limitado. De esos 54, 45 carecían de proximidad. En los nueve restantes se verificaron las cantidades por precio. Cinco no alcanzaron el desequilibrio. Por ejemplo, BTC short el 8 de diciembre tuvo recuperación aparente en sentido bajista pero solo 156,390 BTC de compras contra 118,397 de ventas en el extremo superior.

**Controles.** Hubo 108 contactos neutrales long y 84 short. Se confirmaron 40 y 22. Dos short de ETH del 3 y 8 de noviembre cruzaban medianoche, dejando 60 contactos con ventana intradiaria. Ninguno era equivalente a la señal. Los dos BTC long anteriores cerraron el 1 de noviembre a las 05:25 y el 12 a las 13:15, fuera de 06:00–12:00 UTC. El del 20 a las 06:45 era posterior. La ventana inicial está truncada por el 1 de noviembre. Para el evento del 19 faltan antecedentes del 22 al 31 de octubre. Esta restricción puede haber impedido un emparejamiento. Incluso recuperar un par dejaría 99 largos pendientes. Ver [selección completa](../results/ofa-preflight-0.15.0/selection.json).

### Por activo y sentido

En cada celda doble se indica **long / short**. El guion significa que no hubo señal valorable. En los diez grupos el exceso frente a controles es indeterminado.

| Activo | Días válidos | Presión | Próximos | Candidatas | Señales | Neutrales confirmados | Neto a 30 min, pb |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC | 91 | 6 / 3 | 1 / 1 | 1 / 0 | 1 / 0 | 10 / 8 | −11,12 / — |
| ETH | 92 | 4 / 4 | 2 / 2 | 0 / 1 | 0 / 0 | 13 / 6 | — / — |
| NEAR | 92 | 17 / 6 | 0 / 1 | 0 / 1 | 0 / 0 | 6 / 4 | — / — |
| AVAX | 92 | 5 / 3 | 1 / 0 | 0 / 0 | 0 / 0 | 4 / 2 | — / — |
| LINK | 92 | 1 / 5 | 0 / 1 | 0 / 1 | 0 / 0 | 7 / 2 | — / — |

Las tres candidatas short fallaron en el cierre siguiente. Los contactos empezaron en NEAR el 2 de diciembre a las 04:35, ETH el 29 de enero a las 06:10 y LINK el 30 de enero a las 19:55 UTC. El contacto próximo de AVAX del 1 de diciembre no alcanzó 3 a 1. Los 17 episodios de presión vendedora de NEAR quedaron lejos del pivote exigido.

| Mes UTC | Presión L / S | Próximos L / S | Candidatas L / S | Señales L / S | Neutrales confirmados L / S |
|---|---:|---:|---:|---:|---:|
| Noviembre 2023 | 19 / 9 | 1 / 1 | 1 / 0 | 1 / 0 | 8 / 6 |
| Diciembre 2023 | 5 / 5 | 1 / 2 | 0 / 1 | 0 / 0 | 12 / 7 |
| Enero 2024 | 9 / 7 | 2 / 2 | 0 / 2 | 0 / 0 | 20 / 9 |

Fuentes del recuento por [activo](../results/ofa-preflight-0.15.0/assets.csv) y [mes](../results/ofa-preflight-0.15.0/months.csv). La frecuencia observada fue una señal en 92 días del universo y cero pares en ambos sentidos. Los cinco contratos comparten fechas y factores de mercado.

## Caso BTC · 19 de noviembre de 2023

De 09:15 a 09:20 UTC, BTC tocó 36.587,2 frente a un mínimo previo confirmado de 36.604,7, una distancia de 4,78 pb. Abrió en 36.607,0 y cerró en 36.603,9. El volumen de 573,444 BTC equivalió a 1,984 veces la media anterior. Delta relativo de −49,32 %, avance adverso de 0,119 rangos medios y 128,921 BTC de ventas contra 40,794 de compras en el cuarto inferior. A las 09:25, la vela siguiente cerró en 36.628,0, por encima del nivel y del máximo de 36.607,1.

La [cotización elegida](../results/ofa-0.15.0/quotes.csv) es la primera por tiempo de evento e ID con ambos relojes posteriores al objetivo más la latencia, evento igual o posterior a transacción y tope fijo de dos segundos desde el objetivo. Latencia adicional base de 0 ms. La demora observada pertenece a los relojes del mercado. Desconocemos el tiempo de recepción del cliente.

| Objetivo UTC | Transacción / evento | Bid × BTC | Ask × BTC | Spread, pb |
|---|---:|---:|---:|---:|
| 09:25 | +181 / +186 ms | 36.627,9 × 1,757 | 36.628,0 × 8,062 | 0,027302 |
| 09:55 | +106 / +120 ms | 36.623,9 × 13,689 | 36.624,0 × 0,139 | 0,027305 |

Referencia de 100 USDT dividida por el ask de entrada, unos 0,00273015 BTC. La misma cantidad cabe en ambas puntas en ambos momentos. La profundidad visible puede cambiar y no garantiza ejecución. No se modelaron redondeo a lotes, órdenes reales, prioridad en cola, impacto o liquidaciones.

| Componente sobre 100 USDT | Puntos básicos |
|---|---:|
| Movimiento a precios medios con la cantidad común | −1,09206 |
| Costo de cruzar ambas puntas, ya incluido en el bruto | 0,02730 |
| Bruto al comprar al ask y vender al bid | −1,11936 |
| Comisiones totales | 9,99944 |
| Financiación | 0,00000 |
| **Neto base** | **−11,11880** |
| **Neto en estrés** | **−15,11858** |

Se calculó con `Decimal`. La comisión supuesta de 5 pb por lado se aplicó al nominal efectivo de cada pata. Es una hipótesis del protocolo, sin reconstrucción de tarifas históricas individuales. El escenario base no agrega deslizamiento al cruce. En estrés se deteriora cada precio 2 pb, manteniendo cantidad y recalculando comisiones. Para funding se usa la marca del pago en (entrada, salida], con signo opuesto entre sentidos. No hubo pagos dentro del intervalo. Ver [desglose completo](../results/ofa-0.15.0/returns.csv), [ejemplo de comisiones de Binance](https://www.binance.com/en/support/faq/detail/360033544231) y [mecánica del funding](https://www.binance.com/en-AE/support/faq/detail/360033525031).

**Favorabilidad y estabilidad.** El precio medio cayó de 36.627,95 a 36.623,95. Hubo 0 de 1 movimientos favorables long y ningún movimiento short evaluable. El 100 % de la pérdida corresponde a BTC en una fecha de noviembre con tendencia lateral y volatilidad baja, clasificadas con los 21 cierres diarios anteriores de BTC. No hay ganancias para medir concentración. Retirar el mejor y único día deja cero observaciones. No se puede determinar estabilidad entre meses, dependencia de régimen ni una diferencia frente a controles.

## Tamaño efectivo y viabilidad

La muestra sin emparejar contiene una fecha. Para cada dirección hay cero pares, cero fechas y cero activos emparejados. El recuento efectivo de fechas de Kish, (Σ n diarios)² / Σ n diarios², se registra como cero por convención cuando no hay pares. Sin diferencias observadas no corresponde calcular intervalos ni ejecutar las 10.000 réplicas de bloques sincronizados de siete días. El exceso neto y la diferencia de favorabilidad están ausentes, sin sustituirlos por cero.

| Mínimo registrado | Verificado | Falta |
|---|---|---|
| 60 fechas comunes completas en al menos tres meses, cobertura de puntas ≥ 95 % por sesión | 91 fechas potenciales, ninguna verificada en los cinco contratos | Verificar 60 fechas comunes, al menos 300 sesiones contrato-día en total |
| 100 pares long en ≥ 30 fechas y ≥ 3 activos | 0 | 100 pares, 30 fechas, 3 activos |
| 100 pares short en ≥ 30 fechas y ≥ 3 activos | 0 | 100 pares, 30 fechas, 3 activos |

Las fechas y los activos pueden coincidir entre sentidos. Estos mínimos no garantizan potencia. Los 460 ZIP de puntas del trimestre figuraban en el catálogo. Solo se justificó validar uno. En BTC el 19 de noviembre se observaron [1.439 de 1.440 límites](../results/ofa-0.15.0/coverage.csv) con cotizaciones admisibles, 99,93 % con el límite inicial excluido del numerador. Esa cobertura no se extiende a otros días.

Con cero pares observados falta una tasa positiva para proyectar una fecha de finalización. **Escenario deliberadamente optimista** si se mantuviese la frecuencia de candidatas y cada nueva candidata se confirmara y emparejara, harían falta unos 9.200 días adicionales para largos y 3.067 para cortos (25,2 y 8,4 años). Es una escala ilustrativa, sin valor de pronóstico.

Los inventarios históricos de puntas de 2023 y 2024 con checksum muestran 320 fechas comunes del 16 de mayo de 2023 al 30 de marzo de 2024. Quedan 228 fuera del estudio, incluidas dos ya usadas en el piloto. Alcanzar 100 pares en 228 días exigiría 0,439 pares por día por sentido, frente a 0,011 y 0,033 **candidatas** diarias observadas. No se justifica descargar las puntas restantes. Se conserva el caso adverso y se detiene la ampliación sin relajar la definición ni proponer una estrategia.

## Datos, almacenamiento y limitaciones

El origen es [Binance Public Data](https://github.com/binance/binance-public-data), con [inventario de velas y reparaciones](../results/ofa-preflight-0.15.0/inventory.csv), [detalle de operaciones y OI](../results/ofa-preflight-0.15.0/detail_inventory.csv) y [fuente de puntas](../results/ofa-0.15.0/inventory.csv). Los inventarios registran URL, tamaños y SHA-256. Se reutilizaron catálogos, métricas ya presentes cuando correspondía y el [panel de 0.13.0](../results/carry-0.13.0/market.csv.gz). En el trimestre se verificaron 1.380 pagos con marca. Las velas mensuales permiten descartar condiciones necesarias. Solo se conoce la distribución por precio de las sesiones con detalle. No se usaron Aggregate Trades.

| Material único | Archivos | MB decimales |
|---|---:|---:|
| Velas mensuales de 1 min | 15 ZIP | 25,508 |
| Operaciones individuales | 50 ZIP | 561,241 |
| Métricas de mercado | 45 ZIP | 0,516 |
| Book Ticker | 1 ZIP | 74,355 |
| Consultas REST de contraste | 16 JSON | 1,461 |

La previsión con 47,82 GB libres fue de unos 82 minutos de procesamiento más red para leer el volumen completo de operaciones y puntas. El catálogo de puntas solo ya sumaba 40,069 GB comprimidos. Se leyó el 0,186 % de esos bytes. Los 111 ZIP utilizados sumaron 661.619.420 bytes y 3.829.438.172 bytes nominales de CSV. Se leyeron en bloques de hasta 100.000 filas, sin materializar los CSV completos. La caché externa ocupó 663.079.178 bytes con comprobantes, descontando material reutilizado fuera de ella. Cada corrida procesada ocupa 6.625.288 bytes entre ambas fases, más el HTML. Se conservaron los originales y solo dos filas de cotizaciones en la salida. El presupuesto de tiempo fue una estimación previa, sin cronometraje integral de descarga.

- Los [cinco días auditados](../results/ofa-preflight-0.15.0/repairs.csv) por minutos vacíos en velas mensuales se contrastaron con REST e individuales. El 14 de noviembre ETH, NEAR, AVAX y LINK tenían tres minutos afectados cada uno. Se usó REST tras conciliar los días completos. BTC el día 10 tenía 99 vacíos y persistió una discrepancia de 212,925 BTC en un minuto entre REST e individuales. Se excluyó esa sesión completa. No se interpoló.
- Las 45 sesiones de presión reúnen 50.169.219 ejecuciones. Con los cinco días de calidad se leyeron 61.223.044 operaciones únicas por archivo. Los saltos de numeración abarcan 12.804 posiciones de ID. Por sí solos no acreditan operaciones ausentes. En cuatro registros BTC el nominal publicado difería de precio por cantidad. Se reconstruyó el nominal y se verificó la conciliación por minuto tanto con REST como con las velas mensuales, incluidas compras agresoras. Los identificadores quedan en la [auditoría individual](../results/ofa-preflight-0.15.0/individual.csv).
- Dos observaciones de interés abierto en cero de BTC el 23 de noviembre y dos de NEAR el 26 quedaron como huecos. Los cambios se reinician tras el hueco y se supone una demora de cinco minutos. No se infirió liquidez a partir del OI.

## Visor

Abrí el [HTML local](ofa-0.15.0.html) en un navegador moderno con `DecompressionStream`. Filtrá por activo y clasificación. Se muestran todos los episodios, con señal primero y luego proximidad, desequilibrio y fecha. La clasificación es favorable si el neto sigue positivo bajo estrés, desfavorable si ya es negativo en base y ambigua si es cero o pierde el signo. Hay un caso desfavorable y ninguno favorable o ambiguo. Las clases vacías quedan visibles. Las exclusiones no se valoran como operaciones.

Las marcas P, S y +30 localizan la presión, la confirmación y el horizonte. Usá el gráfico, las flechas o el deslizador para revisar precio, pivotes, volumen por nivel, CVD, interés abierto y las dos mediciones de spread. El Footprint cubre una ventana acotada alrededor del contacto. El visor muestra también la trayectoria posterior para inspección histórica. La tabla inferior permite revisar los contactos neutrales confirmados por activo y dirección. Ninguno se utilizó como control.

## Reproducción

Con el entorno de la [guía técnica](../TECHNICAL_GUIDE.md) activado desde la raíz, `python -m research.verify_0150` comprueba los archivos originales usados y compara las dos corridas publicadas. Un segundo recuento con enteros escalados reconstruyó la estructura y la selección sobre los minutos validados, releyó los nueve cuartos extremos desde operaciones originales y contrastó las dos primeras puntas y el neto. Coincidieron los 246 registros de presión o neutrales, cuatro candidatas, una señal y cero pares. Las réplicas coincidieron byte por byte en los 15 archivos del preflight y los seis de evaluación. Pasaron 388 pruebas, incluidas las 364 preexistentes.

La caché está en `~/AppData/Local/QuantBacktest/um-0150`, fuera del proyecto y de OneDrive. Si ya existe, usá directamente la reproducción sin red del README. Para reponer originales faltantes con los manifiestos publicados, ejecutar en orden con acceso a las fuentes públicas y con los catálogos locales de 0.13.0. Elegir carpetas de salida inexistentes. Comprobar que el preflight coincide antes de solicitar puntas.

```powershell
python -m research.ofa_data_0150 minutes --fetch
python -m research.ofa_data_0150 repair --fetch
python -m research.ofa_data_0150 detail results/ofa-preflight-0.15.0/detail.json --fetch
python -m research.ofa_data_0150 nominal --fetch
python -m research.preflight_0150 results/ofa-nueva-pre
python -m research.ofa_data_0150 quotes results/ofa-nueva-pre/signals.json --fetch
python -m research.study_0150 results/ofa-nueva-pre results/ofa-nueva --latency-ms 0
python -m research.panel_0150 results/ofa-nueva-pre results/ofa-nueva results/ofa-nueva.html
```

Las respuestas REST pueden variar con revisiones del proveedor. Conservar los cuerpos y comparar sus hashes. La implementación es descriptiva y específica de este registro. Una muestra que alcanzara el umbral exigiría implementar y validar la inferencia emparejada antes de adoptar una decisión favorable.
