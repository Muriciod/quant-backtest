# Quant Backtest 0.8.0 · ¿Cuánto movimiento queda después de pagar la ejecución?

**La selección redujo la fricción y evitó objetivos deficitarios. La continuación en 4H siguió perdiendo dinero.** Con los costos base, de cada 100 operaciones de la nueva regla, aproximadamente 74 vencieron por tiempo, 19 terminaron en stop y 6 alcanzaron el objetivo. El avance bruto medio fue de 0,016 R frente a un costo de 0,155 R. El resultado neto fue de **−0,139 R por operación**.

[Distribuciones interactivas](costos-0.8.0.html) · [Registro previo](protocolo-0.8.0.md) · [Comparación completa](../results/trade-economics-0.8.0/comparison.csv) · [Mercados y fondeo](mercados-0.8.0.md)

## 1. Auditoría de 0.7.0

La muestra consta de 4.519 operaciones en seis cuentas de BTC y ETH. Las mismas referencias de ejecución se valoraron con tres estructuras de costos, para **13.557 registros**. Entre el 25 de marzo de 2023 y el 31 de diciembre de 2024 hay 648 días por activo. Se conservaron los recortes originales y la reserva de 2025.

Se revisaron las 27.114 órdenes históricas, el reloj de entrada y salida, los niveles, los precios ejecutados, la cantidad, los costos, el riesgo efectivo, el PnL y los saldos. **No apareció un error contable ni de ejecución que explique los TP negativos.** Los 8.232 stops ordinarios realizaron −1 R dentro de la tolerancia de conciliación. Las 74 velas ambiguas por escenario se resolvieron con stop. Sin gaps de salida en estos recortes. No se presupone que el máximo de pérdida esté garantizado fuera de ellos.

### Del precio señalado al efectivo

La señal se emite al cierre y la distancia geométrica se fija desde la apertura siguiente O. Es una compra a mercado con deslizamiento, sin promesa de ejecución al precio del cierre. Un punto básico (pb) equivale al 0,01 %. En la referencia base, los percentiles entre operaciones fueron los siguientes.

| Magnitud en pb | P10 | Mediana | P90 |
|---|---:|---:|---:|
| Cambio de cierre de señal a O | −0,031 | 0,000 | 0,033 |
| Cambio de cierre de señal a compra efectiva | 4,969 | 5,000 | 5,033 |
| Distancia de O a stop | 8,70 | 25,01 | 66,99 |
| Distancia de O a objetivo | 17,40 | 50,03 | 133,99 |
| Distancia de compra efectiva a stop de referencia | 13,70 | 30,00 | 71,96 |
| Distancia de compra efectiva a objetivo de referencia | 12,40 | 45,01 | 128,92 |

Se aplicaron 5 pb adversos en cada ejecución base, además de 10 pb de comisión al entrar y 12 al salir. En 27 operaciones el precio de compra efectivo ya superaba el disparador del TP. En 1.285 operaciones el TP estaba por debajo del equilibrio incluyendo ambas comisiones y ambos deslizamientos. Solo 361 de esas 1.285 salieron por objetivo. Se conservaron todas en la auditoría.

**Ejemplo reproducible.** BTC, regla A, compra 31, 2 de abril de 2023 a las 02:15 UTC. Apertura de 28.414,50 y compra a 28.428,71. Stop en 28.375,00 y objetivo en 28.493,50. El precio de equilibrio era 28.505,58. La salida por objetivo a 28.479,25 produjo 14,77 USDT brutos. Las comisiones sumaron 11,70 y el deslizamiento 5,32. El neto exacto redondeado fue **−2,25 USDT, equivalente a −0,0925 R**. Esta pérdida ya era previsible en la apertura.

### Objetivo teórico y riesgo efectivo

R es la pérdida monetaria planeada al stop con costos y cantidad realmente financiable. El objetivo se ubicó a dos distancias de precio. La relación neta potencial es el PnL al TP dividido por R. El R/R realizado de una cuenta se calcula aparte, dividiendo su ganancia media en R por la magnitud de la pérdida media en R.

| Escenario de 0.7.0 | Equilibrio pb | TP negativos / 1.166 TP | R/R potencial mediano | Costo real medio en R | Presupuesto medio USDT | R media USDT |
|---|---:|---:|---:|---:|---:|---:|
| Reducido 2/2/1 | 6,00 | 14 | 1,420 | 0,223 | 18,78 | 16,72 |
| Base 10/12/5 | 32,05 | 361 | 0,315 | 0,556 | 12,15 | 12,15 |
| Estrés 25/25/20 | 90,41 | 977 | −0,350 | 0,759 | 10,19 | 10,19 |

Tasas de entrada, salida y slippage por lado, en pb. El capital inicial de 10.000 USDT permitía un primer presupuesto de 25 USDT. Se recalculó el 0,25 % sobre la cuenta antes de cada entrada. La reducción del saldo explica buena parte de la caída del presupuesto medio. Con costos reducidos, 1.637 entradas tocaron el límite de efectivo, así que arriesgaron menos que el presupuesto. En base y estrés ninguna necesitó ese recorte. En base, la pérdida media de los trades negativos fue 0,855 R. Las salidas por tiempo y los TP deficitarios pueden perder una fracción de R.

### Distribución del costo realizado en base

| Distancia O a stop | Operaciones | P10 R | Mediana R | P90 R | TP negativos |
|---|---:|---:|---:|---:|---:|
| Hasta 10 pb | 580 | 0,774 | 0,819 | 0,906 | 174 |
| Más de 10 a 25 pb | 1.679 | 0,578 | 0,650 | 0,737 | 187 |
| Más de 25 a 50 pb | 1.409 | 0,409 | 0,480 | 0,546 | 0 |
| Más de 50 a 100 pb | 697 | 0,268 | 0,333 | 0,381 | 0 |
| Más de 100 a 200 pb | 141 | 0,164 | 0,210 | 0,236 | 0 |
| Más de 200 pb | 13 | 0,084 | 0,109 | 0,131 | 0 |

El costo mediano bajó de 0,676 R en operaciones de hasta 15 minutos a 0,427 R en las de más de dos horas. Por regla fue de 0,581 R en A, 0,522 en B y 0,490 en C. Duración y ancho del stop están asociados a la trayectoria y al tamaño de posición. Esto no demuestra que prolongar una operación o alejar su stop produzca ventaja. La duración realizada nunca formó parte del filtro.

[Percentiles de A, B y C](../results/trade-economics-0.8.0/audit_distributions.csv) · [Distribuciones de D y D0](../results/trade-economics-0.8.0/new_distributions.csv)

## 2. Qué cambió en la decisión

Se registró una sola hipótesis, D, con un control D0 sin filtro. Se exige tendencia positiva entre dos cierres de 4H, última ruptura horaria alcista y recuperación del VWAP diario en 15m con volumen, respetando el último swing low confirmado de 1H. Ese mínimo fija la invalidación. Se utiliza el pivote disponible aunque su distancia resulte inconveniente. No se busca otro más lejano.

En la siguiente apertura se dimensiona con el mismo riesgo del 0,25 %. Se rechaza si el costo al objetivo supera 0,25 R o si el beneficio potencial neto es inferior a 1,25 R. Con esta geometría, el primer criterio ya implica el segundo. La salida usa stop, dos distancias de precio, ocho horas o cierre a las 23:45 UTC. Se preservó el criterio conservador de 0.7.0 para dobles toques. El [protocolo](protocolo-0.8.0.md) fija las fórmulas y secuencia.

La regla D rechazó por costos 402 intentos en BTC y 290 en ETH bajo la referencia base. Se ejecutaron 528 de 1.220 intentos, el 43,3 %. Un rechazo deja libre la cuenta para la siguiente señal. Por eso el número de intentos cambia entre escenarios y no se puede restar sin más los rechazos del conteo de D0.

## 3. Comparación histórica

Cada cuenta comienza con 10.000 USDT y opera un único activo. Medias por trade en R, win rate sobre PnL neto y máximo drawdown de equity a cierres de 15m. La duración media usa la cota superior en salidas intravela. Cada ventana tiene 648 días. A es retroceso al VWAP, B barrido de liquidez y C recuperación con cambio de estructura.

| Cuenta base | Trades | Trades/día | Bruta R | Costo R | Neta R | Acierto | R/R realizado | DD máx. | Minutos | Retorno |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A BTC | 1.362 | 2,10 | −0,008 | 0,591 | −0,599 | 19,8 % | 0,53 | 87,02 % | 76 | −87,02 % |
| A ETH | 1.287 | 1,99 | 0,017 | 0,559 | −0,542 | 23,9 % | 0,56 | 82,58 % | 72 | −82,57 % |
| B BTC | 905 | 1,40 | −0,017 | 0,547 | −0,563 | 22,1 % | 0,54 | 72,11 % | 82 | −72,11 % |
| B ETH | 908 | 1,40 | −0,041 | 0,514 | −0,555 | 20,8 % | 0,63 | 71,69 % | 81 | −71,69 % |
| C BTC | 22 | 0,034 | −0,072 | 0,475 | −0,547 | 18,2 % | 0,75 | 2,99 % | 125 | −2,97 % |
| C ETH | 35 | 0,054 | −0,018 | 0,497 | −0,515 | 25,7 % | 0,61 | 4,54 % | 87 | −4,41 % |
| D0 BTC | 462 | 0,71 | −0,028 | 0,270 | −0,298 | 27,9 % | 0,84 | 29,14 % | 333 | −29,14 % |
| D0 ETH | 460 | 0,71 | 0,026 | 0,237 | −0,211 | 33,0 % | 0,99 | 22,41 % | 335 | −21,60 % |
| **D BTC** | **242** | **0,37** | **−0,020** | **0,158** | **−0,178** | **34,7 %** | **0,87** | **10,22 %** | **388** | **−10,22 %** |
| **D ETH** | **286** | **0,44** | **0,047** | **0,153** | **−0,106** | **38,8 %** | **1,07** | **8,56 %** | **385** | **−7,35 %** |

En D0 el costo medio conjunto fue 0,253 R y el resultado neto −0,254 R. En D fueron 0,155 R y −0,139 R. El filtro redujo el costo medio un 38,7 % y elevó el bruto de −0,001 a +0,016 R. Las ventanas de exposición cambian y la comparación es descriptiva. El Profit Factor monetario de D quedó en 0,455 para BTC y 0,675 para ETH. En ETH, el bruto positivo de 0,047 R cubrió menos de un tercio de los 0,153 R de costos.

### Expectancy neta en R por escenario

| Regla | BTC reducido | BTC base | BTC estrés | ETH reducido | ETH base | ETH estrés |
|---|---:|---:|---:|---:|---:|---:|
| A | −0,278 | −0,599 | −0,786 | −0,196 | −0,542 | −0,753 |
| B | −0,263 | −0,563 | −0,757 | −0,260 | −0,555 | −0,749 |
| C | −0,306 | −0,547 | −0,720 | −0,238 | −0,515 | −0,714 |
| D0 | −0,114 | −0,298 | −0,495 | −0,032 | −0,211 | −0,419 |
| D | −0,116 | −0,178 | −0,101 | −0,032 | −0,106 | −0,229 |

La fricción reducida admitió 916 entradas de D, la base 528 y el estrés 125. Que BTC pierda menos por trade en estrés que en base refleja una selección distinta. La mediana del stop en BTC pasó de 160,71 pb en base a 380,94 pb en estrés. No es evidencia de que resulte beneficioso pagar más. **Ninguna de las 30 cuentas terminó con rentabilidad positiva.**

## 4. Recorrido favorable y captura

La MFE mide el máximo avance bruto desde la apertura de entrada. La MAE mide el máximo retroceso como magnitud positiva. Se multiplican por cantidad y se dividen por R. Se usan únicamente aperturas, velas completas en posición y el disparador conocido al salir. En una salida a mercado por tiempo se excluye el resto de esa vela. Las excursiones pueden estar subestimadas cuando falta el orden intravela. El tiempo es el límite superior de la primera vela donde se vio el extremo, o el instante de apertura cuando corresponde.

| Base | MFE media | MAE media | Mediana min a MFE | Mediana min a MAE | Bruto capturado medio |
|---|---:|---:|---:|---:|---:|
| D BTC | 0,449 R | 0,380 R | 105 | 165 | −0,020 R |
| D ETH | 0,507 R | 0,417 R | 135 | 120 | +0,047 R |

En conjunto D tuvo 0,480 R de MFE media frente a 0,016 R brutos capturados al cierre. El cociente de las sumas fue del 3,4 %. La columna individual `capture` divide el PnL bruto de cada operación por su propia MFE monetaria y queda vacía si no hubo avance. La MFE es un extremo conocido a posteriori, imposible de garantizar como precio de salida. Cuatro trades de D en base tuvieron MFE observable cero. El 25,8 % de D y el 86,5 % de A–C terminaron intravela, por lo que el sesgo de medición difiere entre reglas.

| Salida de D en base | Trades | Bruta media | Costo medio | Neta media | Suma de R netas |
|---|---:|---:|---:|---:|---:|
| Objetivo | 34 | 1,614 | 0,197 | 1,416 | +48,15 |
| Stop | 102 | −0,812 | 0,188 | −1,000 | −102,00 |
| Tiempo o fin de día | 392 | 0,093 | 0,143 | −0,050 | −19,50 |

**Los objetivos dejaron de ser deficitarios, pero resultaron infrecuentes.** La mediana de distancia al objetivo fue 321,42 pb en BTC y 344,21 pb en ETH. Solo 73 de 528 trades alcanzaron siquiera 1 R de MFE observable. La mayoría agotó la ventana disponible. El problema pendiente es capturar suficiente continuación antes del vencimiento. Estos diagnósticos no se usaron para reajustar niveles, filtros ni duración.

## 5. Estabilidad y decisión

Resultados netos en R por operación. Primer semestre parcial desde el 25 de marzo. El cálculo mantiene el saldo entre semestres.

| Cuenta | 2023 S1 | 2023 S2 | 2024 S1 | 2024 S2 |
|---|---:|---:|---:|---:|
| D0 BTC | −0,367 | −0,397 | −0,290 | −0,181 |
| D BTC | −0,268 (32) | −0,215 (47) | −0,269 (71) | −0,057 (92) |
| D0 ETH | −0,298 | −0,293 | −0,192 | −0,103 |
| D ETH | −0,138 (33) | −0,047 (64) | −0,125 (87) | −0,117 (102) |

Las ocho celdas de D en base dieron pérdida. También fueron negativas las 24 celdas de A–C en base. En D solo 1 de 24 combinaciones de activo, semestre y costo fue positiva, ETH con costos reducidos en 2024 S2 (+0,069 R). En base hubo operaciones en 84 semanas para BTC y 90 para ETH. Las tres mayores ganancias representaron el 13,1 % y el 7,4 % de las ganancias monetarias positivas, respectivamente. Sin esas tres, la suma de PnL bajó a −1.133,73 y −848,09 USDT, sin recalcular tamaños históricos.

Las 528 observaciones agrupadas no son independientes. Se solapan fechas entre activos, hay dependencia temporal y se reutiliza una muestra conocida. Las tasas alternativas y el control tampoco aportan datos independientes. No se estableció potencia confirmatoria, ni se interpreta el recuento como certificación de robustez. Los resultados son desfavorables en toda la referencia principal. **Archivar D en esta definición, conservar el filtro como control de ejecución y mantener cerrado 2025.** Cualquier nueva regla de salida requeriría otro registro antes de probarla.

## 6. Verificación y archivos

La suite pasó de 192 a 206 pruebas. Antes de modificar código se ejecutó el verificador independiente de 0.7.0 y se guardó una [copia del código anterior](../results/source-0.7.0.zip). El nuevo verificador reconstruyó aperturas, señales, filtros, stops, cantidades, PnL, R y excursiones de 17.892 operaciones, incluidas las 13.557 anteriores. El motor usa Decimal con 34 dígitos y la conciliación interna tolera 10⁻²⁰ USDT. El control externo usa punto flotante con tolerancia de 10⁻⁷ USDT en saldo.

En la primera presentación semestral, la columna de PnL realizado arrastraba los períodos previos. Se corrigió tomando la diferencia de saldos realizados y se añadió una regresión con un semestre vacío. Las órdenes, operaciones y comparaciones globales permanecieron idénticas byte por byte. Las carpetas preliminares `economics-*` se conservan fuera de la publicación. Los ocho archivos oficiales coinciden con su réplica.

[Registro y huellas](../results/trade-economics-0.8.0/registration.json) · [Órdenes y rechazos](../results/trade-economics-0.8.0/orders.csv) · [Operaciones](../results/trade-economics-0.8.0/trades.csv) · [Semestres](../results/trade-economics-0.8.0/periods.csv) · [Reproducción](../TECHNICAL_GUIDE.md)
