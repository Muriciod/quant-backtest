# 0.12.0 · Fuerza relativa entre perpetuos de Binance

**Decisión — archivar CSM-01.** Comprar el quintil fuerte y vender el débil dio **+1,32 puntos básicos diarios** después de costos y funding en el ejercicio hipotético. Su intervalo exploratorio del 95 % va de **−2,43 a +5,41 pb**. La relación entre el ranking y el rendimiento posterior fue negativa en cuatro de cinco años. El aporte de 2020 supera el de toda la muestra. La evidencia no justifica desarrollar un motor de carteras.

[Gráfico interactivo](momentum-0.12.0.html) · [Protocolo previo](protocolo-0.12.0.md) · [Decisión y cobertura](../results/momentum-0.12.0/audit.json) · [Fichas de BTC, ETH, NEAR, AVAX y LINK](activos-0.12.0.md) · [Reproducción](../TECHNICAL_GUIDE.md#reproducir-y-verificar-sin-red)

## Qué se estudió

La hipótesis era que los activos más fuertes de los últimos siete días seguirían superando a los más débiles durante las siguientes 24 horas. Se fijaron antes de medir los resultados el sentido del ranking, los grupos, los filtros, los costos y los criterios de decisión. El [protocolo registrado](../results/momentum-0.12.0/protocol.md) tiene SHA-256 `2fee6997b972c8d14c22b457ff15b2efdc7877a25b1e5a73e1a1b557769731a0`.

1. Para la apertura de referencia del día `d`, exigir 20 velas diarias UTC contiguas hasta `d−1`, con transacciones y volumen positivo, mediana de volumen cotizado ≥ 10 millones de USDT y último día ≥ 5 millones. Un hueco o una baja reinician la ventana.
2. Calcular `cierre(d−1) / cierre(d−8) − 1`. Ordenar de menor a mayor. Con al menos 20 contratos, asignar `piso(N/5)` a cada extremo y distribuir el resto en tres grupos. Empates en la frontera por símbolo en orden alfabético. Los cálculos de correlación y rangos centrados usan el rango medio.
3. Fijar los integrantes antes de observar la apertura, el funding o la salida. Medir el cambio simple de la apertura de `d` a la de `d+1`. Si faltara la entrada se conservaría su peso en efectivo, sin suplente. En las 215.256 observaciones clasificadas hubo **cero entradas sin precio**.
4. Separar el análisis predictivo del ejercicio económico. La composición diaria no usa la disponibilidad futura de marcas, el desempeño de BTC ni la supervivencia de un símbolo. El funding queda archivado como predictor. CSM-01 también es independiente de la propuesta semanal de 0.6.0.

Todo el calendario termina en 2024. La última señal usa el cierre del 29 de diciembre, la entrada de referencia es el 30 y la última salida es el 31. **2025 quedó reservado**, incluso para indicadores, controles, costos y salidas. BTC y ETH y parte de estos calendarios ya se estudiaron en versiones anteriores. La ampliación de contratos aporta series nuevas, pero no convierte el período en una prueba confirmatoria fuera de muestra.

## Universo histórico y supervivencia

Se reconstruyeron los **perpetuos lineales USDⓈ-M cotizados en USDT**, con una misma unidad de volumen y sin repetir la exposición bajo otras monedas de cotización. El [historial general de funding de REST](../market-data/raw/um-0120/sources.json) permite distinguir la cobertura de cada cotización hasta el corte.

| Cotización | Símbolos en REST | Primera tasa | Última tasa observada |
|---|---:|---|---|
| USDT | 393 | 10 sep 2019 | 31 dic 2024 |
| BUSD | 41 | 5 ene 2021 | 19 dic 2023 |
| USDC | 27 | 2 ene 2024 | 31 dic 2024 |
| BTC, solo ETHBTC | 1 | 24 abr 2023 | 31 dic 2024 |

Son extremos de registros de tasas por moneda, sin garantía de negociación continua. Se cruzó la primera fila con los directorios históricos de Binance Vision. Cuatro símbolos con precios obtuvieron las tasas del archivo porque faltaban en REST (ANT, LIT, MDT y NU). Se excluyeron entregables, índices de dominancia y compuestos, incluido [DOTECO](https://www.binance.com/en/support/announcement/detail/9381a09f6dae4899b8c00046a4afc08b). Un símbolo distinto se conserva por separado, incluso en redenominaciones. USDCUSDT entra como subyacente si cumple los filtros.

| Etapa | Recuento | Interpretación |
|---|---:|---|
| [Inventario de candidatos](../results/momentum-0.12.0/inventory.csv) | 927 | Directorios y nombres candidatos. 535 sin actividad verificable en el período y un índice adicional identificado en la auditoría |
| [Símbolos con transacciones](../results/momentum-0.12.0/contracts.csv) | 391 | 338 con operaciones al 31 dic 2024 y 53 con cese anterior |
| [Episodios históricos](../results/momentum-0.12.0/episodes.csv) | 395 | 57 ceses y 338 tramos abiertos al corte. BNX, ICP, MINA y TLM vuelven a aparecer |
| [Velas diarias](../results/momentum-0.12.0/ohlcv.csv.gz) | 274.455 | OHLC, cantidades base y cotizada, número de operaciones y compras agresoras |
| [Registros de funding](../results/momentum-0.12.0/funding.csv.gz) | 982.872 | Instante de referencia y del cargo en milisegundos UTC, tasa y marca si existe |
| [Contratos que pasaron los filtros](../results/momentum-0.12.0/eligibility.csv.gz) | 372 | 217.526 combinaciones elegibles de fecha y símbolo, incluidas fechas con menos de 20 |
| [Observaciones con grupos](../results/momentum-0.12.0/ranking.csv.gz) | 215.256 | 1.626 fechas y 42.411 observaciones en cada extremo |

El alta general es el primer día con negociación verificable. El último día de actividad y la **fecha efectiva de exclusión** son campos distintos. El [registro de 57 ceses](../results/momentum-0.12.0/settlements.csv) enlaza cada aviso. Un aplazamiento importa, como en [OMG](https://www.binance.com/en/support/announcement/detail/eedac7aff5b849d58efda6c4b3cec01b), aún activo al corte. Los directorios generales sirven para localizar archivos históricos y pueden incluir nombres de incorporaciones posteriores. Ni el estado actual de negociación ni la sola presencia de un directorio habilitan un activo.

**Control de supervivencia.** De los 53 símbolos ya ausentes al corte, 52 entraron al ranking en 23.479 ocasiones. BTCST solo tuvo nueve días de actividad. La suma de aportes de esos contratos al ejercicio principal fue **−532,97 USDT** con el presupuesto fijo. Esta atribución se calculó después de formar los grupos, sin reordenar el pasado. El 12 de mayo de 2022 [LUNA fue liquidado a las 15:30 UTC](https://www.binance.com/en/support/announcement/detail/ef3ce76d5c2d45ee9b6dc3f281cde744). El protocolo lo mantuvo en Q1 y registró una caída aproximada del 99,27 % entre 1,09 y 0,008 USDT.

**Límite.** Es posible que Binance haya eliminado completamente alguna serie, omitido su historia inicial o revisado sus datos después de una sesión. No hay una fotografía diaria exhaustiva de las condiciones de negociación. Los 535 nombres sin velas negociadas al corte no acreditan 535 bajas. Por ejemplo, OGUSDT tiene 37 registros de funding y carece de precios negociados verificables en la ventana. Los 338 símbolos presentes al final quedan censurados en esa fecha. No se infiere su destino posterior.

### Calendario y tamaño de la muestra

El [calendario diario](../results/momentum-0.12.0/calendar.csv) empieza el 1 de septiembre de 2019. Hubo 20 elegibles el 14 de julio de 2020, entre 18 y 19 del 15 al 19, y al menos 20 desde el día 20. Se computó el costo de volver a efectivo. La economía cubre 1.631 fechas consecutivas y la predicción las 1.626 con grupos. La mediana fue de 131 contratos por día activo.

| Año de origen | Días con grupos | Elegibles mín. / mediana / máx. | IC medio | Q5 − Q1, pb | Neto diario, pb |
|---|---:|---:|---:|---:|---:|
| 2020, desde 14 jul | 166 | 20 / 36 / 55 | +0,0255 | +101,11 | +22,84 |
| 2021 | 365 | 45 / 111 / 131 | −0,0758 | +17,75 | +2,37 |
| 2022 | 365 | 85 / 132 / 141 | −0,0458 | −4,01 | −3,47 |
| 2023 | 365 | 83 / 139 / 212 | −0,0631 | −1,73 | −1,48 |
| 2024, hasta 30 dic | 365 | 140 / 183 / 303 | −0,0463 | −1,58 | −2,22 |
| **Total** | **1.626** | **20 / 131 / 303** | **−0,0492** | **+12,66** | **+1,32** |

El neto de 2020 incluye cinco días en efectivo y un costo de cierre. Ese tramo aportó +3.905,59 USDT. En 2021–2024 la suma fue −1.754,62 USDT, con IC medio −0,0577, diferencial +2,61 pb y neto **−1,20 pb diarios**. Esta última partición es una lectura descriptiva de la concentración temporal, sin recalibrar el protocolo.

## Capacidad predictiva

El IC es la correlación de Spearman, calculada cada día entre la fuerza y el rendimiento posterior de los contratos de ese día. Cada fecha pesa una vez. El diferencial mide la diferencia de retornos medios de los extremos. Un punto básico equivale a 0,01 %.

| Medida | Media diaria | Intervalo exploratorio 95 % | Días positivos |
|---|---:|---:|---:|
| IC de rangos | −0,0492 | −0,0606 a −0,0372 | 39,36 % |
| Q5 − Q1 | +12,66 pb | −2,29 a +28,91 pb | 49,38 % |
| Aporte neto de la cartera hipotética | +1,32 pb | −2,43 a +5,41 pb | 47,95 % |

| Rendimiento posterior de precio | Q1 débil | Q2 | Q3 | Q4 | Q5 fuerte |
|---|---:|---:|---:|---:|---:|
| Media diaria en pb | +13,76 | +19,12 | +22,03 | +25,69 | +26,43 |

**Por qué difieren el IC y los extremos.** El IC considera la posición relativa de todos los contratos, independientemente del tamaño de las variaciones. Las medias de los quintiles son sensibles a magnitudes extremas. El diferencial mediano fue **−3,45 pb**. Cuando fue positivo promedió +221,73 pb, frente a −191,32 pb cuando fue negativo. Unos movimientos grandes pueden levantar la media sin que el orden de rendimientos se repita de forma consistente.

Se remuestrearon 10.000 veces los 54 meses UTC de origen, con semilla 1200 y conservando juntas las fechas de cada mes y los activos de cada fecha. Se mantuvieron el primer y último mes parciales, la ponderación por días y los mismos índices para calendarios coincidentes. Los percentiles 2,5 y 97,5 son exploratorios. Los meses aún pueden depender unos de otros. No se trataron las 215.256 filas como observaciones independientes.

Como control de la interpretación de «meses completos», repetimos el remuestreo sobre los 52 meses civiles íntegros, desde agosto de 2020 hasta noviembre de 2024, sin cambiar la selección ni recomponer posiciones. En esas 1.583 fechas, el IC fue −0,0500 [−0,0614 a −0,0377], el diferencial +12,71 pb [−2,19 a +28,94] y el neto +1,33 pb [−2,45 a +5,42]. Se conserva la decisión sobre el calendario original.

### BTC y dependencia entre activos

En [40.216 pares](../results/momentum-0.12.0/pairs.csv) con al menos 60 retornos comunes, la correlación contemporánea de Pearson tuvo mediana **0,524** y cuartiles 0,436 y 0,603. Se usaron días coelegibles sin rellenar ceros. Los pares comparten contratos y tienen ventanas distintas. Tampoco representan 40.216 experimentos independientes.

El diferencial tuvo correlación **−0,157** y beta **−0,149** respecto del retorno contemporáneo del perpetuo de BTC. Para el neto sobre capital fueron **−0,155** y **−0,037**. Los dos lados empiezan con el mismo nominal, pero subsisten exposición a BTC y riesgo de otros factores.

| Régimen de BTC al inicio | Fechas con grupos | IC medio | Q5 − Q1, pb | Neto, pb | Intervalo del neto al 95 %, pb |
|---|---:|---:|---:|---:|---:|
| Bajista | 269 | −0,0845 | −65,21 | −18,47 | −27,15 a −10,14 |
| Lateral | 895 | −0,0405 | +25,09 | +4,53 | +0,27 a +9,04 |
| Alcista | 462 | −0,0457 | +33,93 | +6,59 | −1,43 a +14,24 |
| Volatilidad alta | 398 | −0,0624 | +7,13 | −0,39 | −9,21 a +9,20 |
| Volatilidad baja | 1.228 | −0,0450 | +14,46 | +1,87 | −2,20 a +6,21 |

La [clasificación anterior del proyecto](../src/quant_backtest/regimes.py) usa los 21 cierres previos. Tendencia alcista si el cambio de 20 días supera +10 %, bajista si cae por debajo de −10 % y lateral en el resto. Volatilidad alta si la desviación muestral de los 20 retornos por √365 alcanza el 70 %. Las dos particiones se solapan entre sí. El retorno posterior de BTC solo se usa para medir dependencia. Los regímenes son diagnósticos exploratorios sin ajuste por comparaciones múltiples y no activan ni desactivan la señal.

## Viabilidad económica

Se analizaron aportes diarios sobre **10.000 USDT constantes**, con 2.500 largos en Q5 y 2.500 cortos en Q1, repartidos uniformemente por lado. Se mantuvo el 50 % de holgura. Cada día activo, el aporte de precio equivale a un cuarto del diferencial. Los cinco días sin grupos reducen la media de precio del calendario a **+3,157 pb diarios**.

| Componente de CSM-01 | Media diaria en pb de capital |
|---|---:|
| Precio | +3,157 |
| Comisiones | −1,623 |
| Deslizamiento | −0,649 |
| Funding con marca del cargo | +0,126 |
| Funding con nominal de apertura estimado | +0,309 |
| **Neto** | **+1,319** |

La comisión es de 5 pb por lado sobre el precio con deslizamiento adverso de 2 pb. Se aplican al cambio neto de cantidad después de la deriva de precio, incluidos ingreso, salida del grupo, cambio de signo, regreso al efectivo, baja y último cierre. La rotación es la suma absoluta de esos cambios valorados a la apertura o salida correspondiente, sin dividir por dos. La media fue del **32,47 %** del capital por día. La contabilidad usa Decimal con precisión 34 y cantidades fraccionarias.

El objetivo bruto máximo fue de 5.000 USDT. La mayor suma de nominales valorados a los máximos diarios fue de 6.659,25 USDT. La participación máxima de un ajuste fue **1,141 pb** del volumen de referencia previo, por debajo de la alerta de 10 pb. Estos controles no prueban profundidad al abrir ni solvencia intradía.

### Referencias en los mismos 1.631 días

| Referencia | Precio a exposición unitaria, pb/día | Bruto, pb/día | Neto, pb/día | Intervalo neto 95 %, pb | Beta neta con BTC |
|---|---:|---:|---:|---:|---:|
| CSM-01, extremos | +6,31 | +3,16 | **+1,32** | −2,43 a +5,41 | −0,037 |
| Rangos centrados | +5,40 | +2,70 | +1,22 | −1,55 a +4,21 | −0,027 |
| Universo equiponderado largo | +21,30 | +10,65 | +8,62 | −2,84 a +20,59 | +0,577 |
| Comprar y mantener BTC spot | +19,34 | +19,34 | +19,33 | +2,54 a +35,45 | +0,998 |
| Efectivo sin rendimiento | 0,00 | 0,00 | 0,00 | 0,00 a 0,00 | 0,000 |

Las tres alternativas rebalanceadas usan 5.000 USDT brutos y las mismas reglas económicas. La referencia centrada resta a cada rango medio la media transversal y divide por la suma de valores absolutos. Su suma firmada es cero en el reajuste. El equiponderado mantiene exposición direccional. La columna unitaria expresa el retorno de precio por unidad bruta como normalización analítica, sin aumentar el nominal.

La compra pasiva invierte el capital disponible en BTC spot, conserva las unidades y paga fricción en ambos extremos. Su tasa diaria se mide sobre el valor anterior de esa tenencia. Las contribuciones de futuros se dividen por el capital constante. Son exposiciones y riesgos diferentes. La suma sin capitalización de CSM-01, **+2.150,97 USDT**, agrega aportes hipotéticos. No es una curva de saldo reinvertido ni valida una cuenta operable.

### Funding, bajas y observaciones incompletas

Una tasa positiva se paga en largos y se cobra en cortos. Se asigna cada slot UTC al tenedor anterior al rebalanceo, excluyendo el instante de apertura e incluyendo la salida, hasta el cese si corresponde. Se usan los pagos registrados, incluso cambios de frecuencia a 4 y 2 h. No faltaron slots de control de 00:00, 08:00 o 16:00 durante las tenencias. Ese control no descarta la omisión de un cargo intermedio cuando cambió la frecuencia.

El verificador también busca un intervalo de duración doble entre dos intervalos iguales de 1, 2 o 4 horas. No se detectaron huecos aislados de ese tipo. El control señala posibles omisiones sin imputar tasas. Una secuencia de ausencias o un cambio de frecuencia en el borde de la serie pueden pasar inadvertidos.

- De 294.520 cargos asociados a posiciones de CSM-01, **137.556** tenían marca y **156.964 (53,3 %)** usaron el precio de apertura para aproximar el nominal. Se mantuvo la tasa registrada. Ocho marcas cero en los originales de SAGA y CATI se [identificaron como inválidas](../results/momentum-0.12.0/invalid_marks.csv). En el universo completo, 39.006 registros de tasa caen en fechas UTC sin vela negociada de su símbolo. Una tasa por sí sola no demuestra actividad.
- En **37 observaciones de 30 fechas** se usó el último cierre negociado del día por cese o ausencia de la apertura siguiente. CSM-01 mantenía exposición en 28 de ellas. Esas ventanas pueden ser más cortas que 24 h. El cierre es una aproximación al desenlace y puede diferir del precio de liquidación oficial.
- El análisis supone acceso inmediato al primer precio tras el cierre diario. No reproduce latencia, órdenes, lotes, límites de precio, libro, prioridad, cambios de margen, liquidaciones ni todas las restricciones previas a una baja. Los costos son hipótesis fijas. Una simulación ejecutable requeriría comprobar esas condiciones históricas y la disponibilidad de capital en el tiempo.

| Corte de cobertura, sin volver a seleccionar | Fechas | IC medio | Q5 − Q1, pb | Neto, pb | Intervalo neto 95 %, pb |
|---|---:|---:|---:|---:|---:|
| Fechas activas sin salidas aproximadas | 1.596 | −0,0482 | +13,55 | +1,56 | −2,32 a +5,75 |
| Además, todas las marcas de CSM-01 observadas | 328 | −0,0464 | −7,23 | −3,61 | −10,65 a +2,67 |

El segundo corte empieza el 31 de octubre de 2023. Contiene 31 fechas de 2023 y 297 de 2024. Cambian a la vez la calidad de datos, los contratos y el período. La diferencia de medias no identifica el efecto aislado de sustituir marcas. Ambos cortes conservan los aportes calculados en el calendario original.

## Fuentes y controles de reproducción

Los datos provienen de los [directorios de Binance Vision](https://data.binance.vision/?prefix=data/futures/um/monthly/klines/), las [velas públicas de futuros](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Kline-Candlestick-Data) y el [historial de funding](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History). Se usaron consultas acotadas hasta el milisegundo 1735689599999. Las fechas de publicación o revisión de un archivo no son observaciones de mercado.

- Se conservaron los manifiestos de [REST](../market-data/raw/um-0120/sources.json), [directorios y primeras velas](../market-data/raw/um-0120/vision/sources.json) y [complementos](../market-data/raw/um-0120/supplements/sources.json), con URL, cantidad de bytes y SHA-256. Los ZIP se contrastaron con el [CHECKSUM oficial](https://github.com/binance/binance-public-data#checksum). Se reutilizaron 64 meses de BTC spot.
- Los archivos recuperaron la actividad de 12 símbolos que no tenían velas en REST bajo su nombre ordinario. Se consultaron 635 ZIP mensuales de velas y 97 de tasas, con 8.170 registros de funding añadidos. Los alias de contratos liquidados aportaron otros 22 días de negociación sin contar un contrato dos veces. Se descartaron 10.941 filas sin volumen.
- Los precios diarios del símbolo ordinario tienen prioridad, con sus ZIP para completar ausencias y el alias `SETTLED` solo para rellenar huecos. Las 7.603 velas de alias con transacciones coinciden en OHLC con los datos publicados, incluidos los 22 días añadidos. Hubo 19 diferencias en volumen y operaciones para siete símbolos (10 nov 2023 y 27–28 mar 2024). Recalcular el filtro con esas cantidades no cambió ninguna elegibilidad.
- En [38 velas de 31 símbolos](../results/momentum-0.12.0/repairs.csv) se reconstruyeron cantidades y operaciones con los 1.440 minutos del día. Ocho archivos de transacciones permitieron resolver minutos defectuosos. Se exigió que apertura, máximo, mínimo y cierre diarios coincidieran exactamente con el original.
- Para BTC y ETH también se contrastaron los [históricos horarios de 0.10.0](informe-0.10.0.md). Coincidieron los 1.462 OHLC diarios de 2023–2024 y las 4.386 tasas con sus marcas disponibles. La agregación horaria difiere del volumen diario en cuatro sesiones por activo (16 ago 2023, 27–28 mar y 28 oct 2024). Se mantuvo la fuente diaria. Los dos contratos superaron los umbrales por amplio margen. Puede haber diferencias similares entre granularidades de otros contratos.
- El [registro de ejecución](../results/momentum-0.12.0/registration.json) conserva versiones y huellas de los insumos y código. El [verificador independiente](../research/verify_0120.py) recompone selección, grupos, retornos, pares, costos, funding, atribución, intervalos y decisión. Los [resultados diarios](../results/momentum-0.12.0/daily.csv), [por período](../results/momentum-0.12.0/periods.csv), [por estrategia](../results/momentum-0.12.0/economics.csv), [por símbolo](../results/momentum-0.12.0/attribution.csv) y [por posición](../results/momentum-0.12.0/contributions.csv.gz) permiten comprobar el recorrido hasta los [benchmarks](../results/momentum-0.12.0/benchmarks.csv).

La [corrida principal](../results/momentum-0.12.0/) y su [réplica](../results/momentum-replica-0.12.0/) coinciden byte por byte en los 22 archivos. Se verificaron 10.267 originales de futuros y los ZIP y checksums de BTC spot. Pasaron las 254 pruebas anteriores y 59 nuevas. Las huellas de 1.499 archivos históricos controlados se conservaron.

## Decisión registrada

Se exigían límites inferiores positivos en las tres medidas y coincidencia de las tres medias positivas en la mayoría estricta de los años con al menos 90 fechas. **Ningún límite inferior supera cero.** El IC fue positivo en 1 de 5 años, el diferencial en 2 de 5 y el neto en 2 de 5. Solo 2020 cumplió las tres condiciones a la vez. Los cortes de cobertura tampoco conservaron simultáneamente las tres medias positivas. La media neta total alcanzó a cubrir los costos supuestos, pero la ventaja no fue estable. Se archiva la hipótesis en el sentido probado. No se invirtió el ranking, no se buscaron otros plazos ni se abrió la reserva para rescatarla.
