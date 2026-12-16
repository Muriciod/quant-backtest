# Funding Rate Crowding · Quant Backtest 0.10.0

**Decisión del 15 de diciembre de 2026 — evidencia insuficiente.** Los shorts tras tasas positivas extremas perdieron menos que sus controles a 8 horas. Ambos promedios pareados quedaron bajo cero después de costos. Para tasas negativas extremas solo se pudo formar un par válido entre los dos activos. No se promueve ninguna cola a estrategia. La investigación anterior queda archivada. Todo 2025 sigue cerrado.

[Registro previo](protocolo-0.10.0.md) · [Contrastes principales](../results/funding-0.10.0/primary.csv) · [Desgloses](../results/funding-0.10.0/summary.csv) · [Auditoría](../results/funding-0.10.0/audit.json)

## Cuánto se pudo medir

Cada activo tiene 2.193 momentos de financiación en 2023–2024. Se contó cada extremo antes de filtrar. De los 206 extremos se excluyeron 14 por borde de mes y 107 por proximidad temporal. Quedaron 85, de los que ocho carecían de marca de pago para algún cruce. De 37 emparejamientos previos a revisar las marcas, 32 quedaron completos. Los otros 45 eventos evaluables carecen de control compatible. El panel incluye todos los slots, incluso los de calentamiento.

| Contrato y extremo | Frecuencia | Retenidos | Evaluables | Pares útiles | Meses con pares |
|---|---:|---:|---:|---:|---:|
| BTC ≥ +3 pb | 91 (4,15 %) | 35 | 34 | 15 | 6 |
| ETH ≥ +3 pb | 108 (4,92 %) | 43 | 41 | 16 | 5 |
| BTC ≤ −1 pb | 3 (0,14 %) | 3 | 1 | 1 | 1 |
| ETH ≤ −1 pb | 4 (0,18 %) | 4 | 1 | 0 | 0 |

## Retorno a 8 horas

Medias en puntos básicos del nominal inicial. Cada fila compara largos y cortos sobre las mismas aperturas del **conjunto evaluable completo**. El bruto es la variación del contrato en la dirección de reversión, short para la cola positiva y long para la negativa. Un pb equivale al 0,01 %.

| Extremo | Long neto | Short neto | Long − short | Bruto reversión | Funding firmado | Comisión | Slippage |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC positivo | −45,95 | +17,99 | −63,94 | +28,21 | +3,76 | 9,99 | 3,99 |
| ETH positivo | −11,15 | −16,86 | +5,71 | −6,50 | +3,65 | 10,00 | 4,00 |
| BTC negativo, un caso | +141,24 | −169,46 | +310,70 | +154,60 | +0,75 | 10,08 | 4,03 |
| ETH negativo, un caso | +271,66 | −300,06 | +571,72 | +285,74 | +0,11 | 10,14 | 4,06 |

El contraste principal utiliza únicamente **pares completos**. Cada lado se compara con la misma dirección hipotética en el control. Los signos positivos del exceso pueden aparecer aunque el evento pierda dinero.

| Extremo | Neto pareado | Control neto | Exceso | IC 98,75 % del exceso | Potencia para +20 pb | Mínimo detectable al 80 % |
|---|---:|---:|---:|---:|---:|---:|
| BTC positivo | −1,43 | −47,85 | +46,41 | −6,67 a +165,70 | 3,37 % | 101,50 pb |
| ETH positivo | −26,02 | −56,26 | +30,24 | −219,78 a +126,58 | 1,75 % | 201,88 pb |
| BTC negativo | +141,24 | −622,11 | +763,35 | Sin estimación | — | — |
| ETH negativo | — | — | — | Sin estimación | — | — |

En BTC positivo, el cambio de +17,99 a −1,43 pb al exigir control muestra cuánto importa la selección. Los 15 shorts emparejados ganaron 9,19 pb por precio y cobraron 3,37 pb de funding, frente a 13,99 pb de fricción. En ETH fueron −15,55 pb por precio, +3,54 de funding y 14,01 de fricción. Importes redondeados por separado. No hay evidencia de que los episodios sin pareja sean intercambiables con los emparejados.

Se remuestrearon meses completos conservando los pares y su peso. De 10.000 sorteos, 9.990 en BTC positivo y 9.959 en ETH positivo contenían pares. Se usaron percentiles 0,625 y 99,375. Potencia bilateral aproximada con error estándar de esas medias, alfa 0,0125 y alternativa de 20 pb. El mínimo detectable se aproxima por la suma de los cuantiles normales de 0,99375 y 0,8 multiplicada por el error estándar. Con cinco o seis meses informativos, los intervalos y la potencia son orientativos. Hay dependencia entre activos, posible persistencia entre meses y posible solapamiento de un control con un evento distinto. No se suman BTC y ETH como evidencia independiente.

## Estabilidad y régimen

Retorno neto de reversión en todos los eventos evaluables y exceso en los pares. Solo se muestran las colas positivas con más de un par.

| Contrato | Neto 4 h | Neto 8 h | Neto 24 h | Exceso 4 h | Exceso 8 h | Exceso 24 h |
|---|---:|---:|---:|---:|---:|---:|
| BTC | +14,92 | +17,99 | −6,59 | +49,01 | +46,41 | +117,58 |
| ETH | −7,99 | −16,86 | +18,11 | +15,94 | +30,24 | +84,42 |

| Muestra a 8 h | Pares BTC | Neto pareado BTC | Exceso BTC | Pares ETH | Neto pareado ETH | Exceso ETH |
|---|---:|---:|---:|---:|---:|---:|
| 2023 | 7 | +2,16 | +4,36 | 8 | −67,37 | +6,78 |
| 2024 | 8 | −4,58 | +83,21 | 8 | +15,33 | +53,70 |
| Alcista | 11 | +0,08 | +34,59 | 14 | −19,82 | +39,79 |
| Bajista | 4 | −5,60 | +78,93 | 2 | −69,41 | −36,60 |

En 2023 la muestra con marcas corresponde solo al final del año. El neto cambia de signo entre años para ambos activos. El exceso bajista de ETH depende de dos pares. En la cola negativa ambos casos utilizables fueron bajistas en 2024. No se puede estimar estabilidad de esa cola. No se elige un nuevo horizonte con estos resultados.

## Datos y trazabilidad

La [publicación oficial de Binance](https://github.com/binance/binance-public-data#checksum) describe los archivos y sumas SHA-256. Se guardaron [221 originales locales](../market-data/raw/um-0100/) por 5.407.463 bytes sin contar checksums. Los 192 ZIP mensuales y ocho ZIP diarios fueron contrastados con sus 200 CHECKSUM. Ocho respuestas de tasas, nueve respuestas de velas y cuatro catálogos tienen huella local, sin checksum independiente del proveedor. El [registro](../results/funding-0.10.0/registration.json) enlaza URL, ruta, tamaño, software, código y protocolo. Los checksums verifican bytes, no exactitud económica.

- **OHLCV, marca e índice** — 17.544 horas por serie y activo, desde 2023-01-01 00 UTC hasta 2024-12-31 23 UTC. Se valida el reloj en ms, cierres, cobertura, OHLC y volúmenes del contrato. Los ZIP de marca de ambos activos omitían 24 de febrero de 2023. Los índices omitían ese día y el de BTC también 13 de febrero y 7–8 de abril. Se recuperaron 168 horas mediante los endpoints oficiales de [marca, índice y contrato](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data). El índice se audita por separado, sin usarlo como precio de ejecución.
- **Corrección posterior a la corrida preliminar** — las dos velas de contrato del 28 de octubre de 2024 a las 20 UTC repetían el cierre con volumen nulo. La API devolvió 5.536,706 BTC y 47.283,244 ETH. Se conservaron los ZIP y las dos respuestas, y se usó la vela REST del mismo contrato e instante. Permanecieron idénticos los CSV de posiciones, pagos, marcas, resúmenes y contrastes. No se modificaron criterios.
- **Funding** — 4.386 tasas, intervalos de 8 h y tiempos coincidentes entre ZIP y [API histórica](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History). Desfase máximo de 29 ms respecto al slot. La marca de cargo está vacía en los primeros 910 pagos de cada activo. Hay 1.283 marcas por activo desde 2023-10-31 08 UTC. Se exige soporte común para todos los horizontes, incluso el de 4 h. Siete marcas de cargo de BTC y seis de ETH están fuera del rango horario de marca de la misma hora. Se registran en la auditoría. Binance advierte que la [marca de financiación](https://www.binance.com/en-AE/support/faq/detail/360033525031) puede diferir de la difundida periódicamente. Se conserva el valor específico del cargo y se comprueba también su exposición. No se imputa con precios spot, índice ni OHLC.
- **Interés abierto** — la [API estadística](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics) documenta un mes reciente. El [catálogo diario USDⓈ-M](https://data.binance.vision/?prefix=data/futures/um/daily/metrics/) lista 731 días con ZIP y checksum por activo. Se verificó el primer día de enero y julio de cada año en ambos contratos, 2.304 registros con interés abierto y valor positivos. El 1 de julio de 2024 ambos archivos estaban desordenados y contenían los 288 instantes únicos esperados. El inventario acredita disponibilidad de archivos. La integridad del resto de los días queda pendiente, sin descargar toda la serie ni utilizarla como señal.

## Contabilidad y causalidad

El registro SHA-256 `a93ece4a991853b5b1dc255eeca0f1e0edfc27e616d92bdc30fb36d61d242a59` se fijó localmente antes de calcular retornos. Sin sello temporal externo. Se supone conocida la tasa liquidada 30 minutos después del slot. El archivo indica el instante de funding, no el instante histórico de recepción ni las posibles revisiones del proveedor. Entradas a las 01, 09 o 17 UTC. El régimen y la volatilidad usan solo cierres anteriores al día UTC. Los controles se eligen por observables, antes de comprobar la cobertura de pagos futuros.

Para cantidad firmada q, la ganancia de precio es q por diferencia de fills. A cada cruce interior se suma −q × marca de cargo × tasa realizada. Se resta 0,0005 del nominal ejecutado en cada lado. El deslizamiento adverso de 0,0002 ya está en los fills. Para conciliar contra aperturas sin fricción se resta una sola vez. La valoración usa capital inicial menos comisión de apertura más flujos acumulados y q por diferencia entre marca y entrada. Los costos son supuestos, sin afirmar una tarifa de usuario. Cada simulación dispone de 10.000 USDT y abre hasta 2.500 USDT de referencia. Las cantidades fraccionarias son teóricas. No se modelan libro, filtros de lote, órdenes parciales ni latencia.

El límite de exposición se comprueba al abrir, en los extremos de marca de cada hora, alrededor de los cargos y al salir. Ante insuficiencia se detiene el estudio. No se simula liquidación forzosa. Faltan reglas históricas verificadas de mantenimiento por tramo, modo de margen, garantía, comisiones de liquidación y trayectoria intrahoraria para determinar el primer cruce. No se combina capital entre escenarios.

## Compatibilidad con fondeo

| Producto | Qué cambiaría |
|---|---|
| Perpetuo lineal USDⓈ-M | Aun si una firma admite perpetuos, habría que identificar venue, símbolo exacto, moneda de garantía, marca y traslado del funding. También validar límites por cuenta, comisiones, lotes y calidad de ejecución. |
| CFD de criptomonedas | [FTMO describe sus CFD cripto y spreads](https://ftmo.com/en/blog/ftmo-enhances-crypto-trading-new-instruments-and-better-spreads/). Se necesitarían bid/ask, contratos, calendarios y swaps del proveedor. Sus [objetivos](https://ftmo.com/en/trading-objectives/) incluyen PnL flotante, swaps y comisiones en el límite diario. Un cobro de Binance no acredita un abono en el CFD. |
| Futuro con vencimiento | [CME Micro Bitcoin](https://www.cmegroup.com/education/articles-and-reports/how-to-trade-micro-bitcoin-futures) se liquida financieramente en USD contra una referencia al vencimiento. Requiere series por vencimiento, base, multiplicador, ticks y roll. [Topstep](https://help.topstep.com/en/articles/8284206-when-and-what-products-can-i-trade) lista MBT y MET y exige cierre diario por sesión. Un horizonte de 24 h podría ser inadmisible. No corresponde sumar pagos periódicos del perpetuo. |

No se acredita compatibilidad con ninguna empresa. Faltan programa, fase y reglas fechadas, zona y horario de reinicio, pérdidas diarias y totales sobre saldo o patrimonio, drawdown móvil, restricciones de fin de semana y noticias, tamaño máximo y cotizaciones de la cuenta. Los eventos aislados y las marcas horarias no permiten comprobar cumplimiento continuo.

## Verificación y archivos

[Instrucciones de réplica](../TECHNICAL_GUIDE.md) · [Corrida](../results/funding-0.10.0/) · [Réplica](../results/funding-replica-0.10.0/)

- `calendar.csv` identifica cada tasa por símbolo y slot. Estados warmup, boundary, overlap, ordinary, matched y unmatched. Un falso en event_ok o control_ok indica falta de marca de cobro en el recorrido común. Un vacío indica que no correspondía calcularlo.
- `positions.csv` contiene 654 resultados para 109 orígenes (77 eventos y 32 controles), dos lados y tres horizontes. `funding.csv` y `marks.csv` almacenan cada recorrido de 24 h una vez por lado con 654 flujos y 5.232 cierres en total. Unir por symbol, event, role, origin y side. Filtrar por el intervalo de la posición antes de sumar. Importes en USDT. `summary.csv` y `primary.csv` usan pb para resultados y fracciones para frecuencia y potencia.
- Dos corridas en rutas distintas se comparan byte a byte. Sobre los mismos originales validados, el verificador recalcula elegibilidad, controles, referencias, financiación, costos, patrimonio y muestras. Reproduce incertidumbre y decisión ponderando cada par por el número de apariciones de su mes. Pasaron las 215 pruebas anteriores y 34 nuevas. Las huellas SHA-256 de los 846 archivos de resultados anteriores permanecieron idénticas.
