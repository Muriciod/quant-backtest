# 0.11.0 · Funding continuo

**FRC-02 queda archivada.** A 8 h, 1 pb adicional de magnitud del funding se asoció con un retorno del perpetuo **5,23 pb menor** (IC 95 % de −15,15 a −0,60 pb). El ajuste por activo empeoró el pronóstico mensual frente a la media histórica de cada activo, con un R² de −0,664 %. En la muestra con marcas verificables, la comparación económica en la orientación que corresponde a la pendiente perdió **11,30 pb** por USDT expuesto. Todo 2025 sigue reservado.

[Protocolo previo](protocolo-0.11.0.md) · [Resultados predictivos](../results/funding-0.11.0/predictive.csv) · [Economía](../results/funding-0.11.0/economics.csv) · [Decisión](../results/funding-0.11.0/audit.json)

## Relación con retornos futuros

Se incluyeron los 4.386 slots disponibles de BTCUSDT y ETHUSDT en 2023–2024. A 8 h, 4.384 disponen de ambas aperturas dentro del período. El último slot de cada activo habría exigido un precio de salida de 2025. Los diagnósticos se ajustaron por separado. Cada comparación de pronóstico mide el ajuste lineal frente a la media del mismo historial y sobre las mismas observaciones de prueba.

| Horizonte | Observaciones | Pendiente por +1 pb de funding absoluto | IC 95 % | Correlación | R² predictivo |
|---|---:|---:|---:|---:|---:|
| 4 h | 4.386 | −3,81 | [−7,54; −0,88] | −0,034 | −0,102 % |
| **8 h** | **4.384** | **−5,23** | **[−15,15; −0,60]** | **−0,032** | **−0,664 %** |
| 24 h | 4.380 | −7,49 | [−32,93; +2,97] | −0,026 | −0,837 % |

A 8 h, el RMSE en las 3.844 predicciones entre abril de 2023 y diciembre de 2024 fue 151,18 pb frente a 150,68 pb de la media histórica. Los cuatro desgloses por activo y año mantuvieron la dirección negativa. Tres de sus cuatro intervalos abarcan cero. La asociación de BTC fue más marcada en 2023. Los dos contratos comparten shocks de mercado y el remuestreo de meses conserva esa dependencia, con posible persistencia entre meses.

| Activo y período | Observaciones | Pendiente a 8 h | IC 95 % | R² predictivo |
|---|---:|---:|---:|---:|
| BTC 2023 | 1.095 | −14,13 | [−46,38; −3,43] | −2,764 % |
| BTC 2024 | 1.097 | −3,63 | [−21,62; +4,21] | −0,286 % |
| ETH 2023 | 1.095 | −4,40 | [−35,70; +3,96] | −1,751 % |
| ETH 2024 | 1.097 | −4,74 | [−14,02; +1,91] | +0,005 % |

Los cinco tramos predefinidos del percentil histórico aportan contexto descriptivo. El retorno medio de ETH desciende de 12,70 a 0,93 pb del primer tramo al quinto. En BTC pasa de 18,14 a −0,52 pb, con un repunte intermedio de 7,48 a 10,08 pb entre los tramos tercero y cuarto. Los tamaños varían por los empates y la actualización histórica del percentil. [Distribución por percentil](../results/funding-0.11.0/percentiles.csv)

## Variables diagnósticas a 8 h

La pendiente se expresa en pb de retorno por una unidad en la escala indicada. Los intervalos son marginales y exploratorios. Se evaluaron los mismos diagnósticos a 4 y 24 h con los horizontes congelados. Los resultados no intervienen en la decisión de FRC-02.

| Variable y unidad | Observaciones | Pendiente | IC 95 % | Correlación | R² predictivo |
|---|---:|---:|---:|---:|---:|
| Funding absoluto normalizado, 1 z | 4.384 | −3,86 | [−8,81; +0,17] | −0,033 | −0,400 % |
| Percentil histórico, de 0 a 1 | 4.384 | −15,69 | [−31,53; −1,22] | −0,030 | −0,074 % |
| Diferencia marca–índice, 1 pb | 4.384 | −0,62 | [−2,21; +0,48] | −0,018 | −0,522 % |
| Tendencia previa, 1 pb logarítmico | 4.378 | −0,0056 | [−0,0281; +0,0136] | −0,010 | −0,189 % |
| Volatilidad previa, 1 pb | 4.378 | +0,24 | [+0,06; +0,39] | +0,040 | +0,088 % |
| Volumen relativo, 1× | 4.378 | −1,13 | [−9,09; +6,26] | −0,007 | −0,316 % |
| Cambio de interés abierto, 1 punto porcentual | 144 | +67,95 | [−102,21; +172,53] | +0,071 | −0,739 % |

La volatilidad previa redujo el error cuadrático un 0,088 % frente a su referente. La mejora fue marginal entre los diagnósticos explorados. Para el interés abierto se evaluaron 72 slots por activo, tres por día en los primeros días de mes. Solo 84 pares en total tenían suficiente historial para la prueba mensual. Esta muestra fija cubre el 3,3 % del panel a 8 h. Se comprobaron los 48 ZIP diarios con sus checksums y sus 288 timestamps de 5 minutos por archivo, además de valores positivos y símbolo correcto. Los primeros tres slots de 2023 por activo carecen de la ventana de 24 h para tendencia, volatilidad y volumen. [Históricos diarios oficiales](https://data.binance.vision/?prefix=data/futures/um/daily/metrics/) · [Estadísticas de interés abierto](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics)

## Por qué faltan marcas y qué muestra se pierde

En ambos activos, `markPrice` está vacío en los primeros **910 de 2.193** pagos (41,5 %). El último slot sin marca es 2023-10-31 00:00 UTC y el primero con marca es 2023-10-31 08:00 UTC. Los 1.283 siguientes la tienen. El changelog de Binance anunció el 1 de noviembre de 2023 la incorporación de `markPrice` al endpoint histórico de funding. El corte conjunto es consistente con el despliegue del campo. La política interna de relleno anterior y el momento exacto del despliegue siguen sin documentarse en las fuentes consultadas. La marca asociada al cargo es el dato que falta. Las tasas están completas y coinciden con los ZIP mensuales. [Changelog oficial](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/change-log) · [Histórico de funding de Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History)

| Activo | Magnitud media sin / con marca actual (pb) | Retorno absoluto medio 8 h sin / con marca (pb) | Pendiente 8 h sin / con marca (pb/pb) | Pendiente en muestra económica |
|---|---:|---:|---:|---:|
| BTC | 0,62 / 1,19 | 80,61 / 101,79 | −31,63 / −4,14 | −4,14 |
| ETH | 0,64 / 1,27 | 89,44 / 125,01 | −26,89 / −3,13 | −3,12 |

Exigir marca de pago cambia sistemáticamente el período y la distribución. La asociación de precio en la muestra económica es más débil que en el calendario entero (−5,88 para BTC y −4,62 para ETH). Estas comparaciones están confundidas por el tiempo. Para el precio principal se usan todas las tasas observables. Para economía se exige la marca **del pago posterior que cruza la ventana**, lo que deja 1.283 de 2.192 retornos por activo (58,5 %), desde 2023-10-31 00 UTC hasta 2024-12-31 08 UTC. Se registran 7 marcas específicas de BTC y 6 de ETH fuera del rango de su vela horaria de marca, ya auditadas en 0.10.0. Se preserva la marca publicada para el cargo, sin imputaciones. [Cobertura por mes](../results/funding-0.11.0/coverage.csv) · [Comparación de muestras](../results/funding-0.11.0/selection.csv) · [Auditoría 0.10.0](informe-0.10.0.md#datos-y-trazabilidad)

Dos ZIP oficiales de diciembre de 2022 aportaron 93 tasas verificadas por activo, solo para alimentar la primera ventana móvil de 90. Se fijó el período de retornos en 2023–2024 porque una ampliación anterior no resuelve la falta de marcas para conciliar el funding. Se conservaron los originales de 0.10.0 y se añadieron 42 ZIP con checksums en un directorio nuevo. De los 50 originales complementarios verificados, ocho archivos de interés abierto ya estaban en la caché previa. [Archivos y checksums de Binance](https://github.com/binance/binance-public-data#checksum) · [Manifiesto de la corrida](../results/funding-0.11.0/registration.json)

## Comparación económica a 8 h

Resultados en pb por USDT expuesto, ponderados por magnitud de la exposición teórica. La orientación inversa aumenta la exposición corta conforme sube el percentil histórico. Se reporta también la orientación opuesta, definida en el protocolo. Las comisiones y el deslizamiento son supuestos de 5 y 2 pb por lado, respectivamente. Los flujos usan tasas y marcas de cargo observadas. Son comparaciones de observaciones aisladas con fills teóricos y sin dinámica de cartera.

| Orientación y activo | Observaciones | Precio bruto | Funding | Comisión | Slippage | Neto | IC 95 % neto |
|---|---:|---:|---:|---:|---:|---:|---:|
| Inversa, conjunto | 2.566 | +2,12 | +0,59 | −10,00 | −4,00 | **−11,30** | [−18,85; −4,47] |
| Inversa, BTC | 1.283 | +4,46 | +0,56 | −10,01 | −4,00 | −8,99 | [−19,59; +1,38] |
| Inversa, ETH | 1.283 | −0,17 | +0,62 | −10,00 | −4,00 | −13,56 | [−21,10; −6,55] |
| Directa, conjunto | 2.566 | −2,12 | −0,59 | −10,00 | −4,00 | −16,72 | [−23,54; −9,18] |

El bruto más funding de la orientación inversa cubrió 2,71 pb de aproximadamente 14,01 pb de fricción. Su neto fue −12,03 pb en el tramo de 2023 con marcas y −11,19 pb en 2024. La decisión predefinida falla en mejora predictiva, límite inferior del neto y neto por activo. Se archiva la investigación de funding. La temporalidad se verificó con ventanas estrictas y con la disponibilidad de la tasa liquidada al minuto 30 como supuesto de 0.10.0. La hora de difusión histórica queda sin verificar. Los resultados son asociaciones exploratorias sin identificación causal ni evidencia de rentabilidad operativa.

## Registro del experimento y verificación

Se fijó el SHA-256 del protocolo antes de calcular retornos (`b2f5b2a77c19657f66f7fccc3c1f9678e580560b9a594585a924c16198f910dd`). El registro es local. Se ejecutó el ensayo principal, las sensibilidades temporales, los diagnósticos, la comparación por cobertura y las dos orientaciones económicas definidas allí. El panel conserva cada slot, aperturas, variables y cruces utilizados. `predictive.csv` documenta tamaño, correlación, pendiente, incertidumbre y errores de pronóstico para cada variable, horizonte y desglose. No hubo barridos de umbrales. [Protocolo](protocolo-0.11.0.md) · [Panel auditable](../results/funding-0.11.0/panel.csv) · [Réplica desde la raíz](../TECHNICAL_GUIDE.md#funding-continuo--0110)

Las nueve salidas se reprodujeron byte a byte en una ruta nueva. Un recálculo independiente sobre el panel concilió cobertura y frontera 2025, pendiente conjunta, R² predictivo y economía de las dos orientaciones. Pasaron las 249 pruebas heredadas y cinco nuevas de temporalidad, frontera de reserva, percentil histórico y conciliación económica.
