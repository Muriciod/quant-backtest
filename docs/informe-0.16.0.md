# FPR-01 · Flow-Price Response en cinco perpetuos USDT

**Decisión C · Económicamente desfavorable.** La presión agresiva con poco desplazamiento tuvo una asociación positiva débil con la reversión a 30 minutos. En diciembre y enero el bruto teórico de la exposición continua fue **+0,67 pb** por nominal desplegado. Solo con las comisiones supuestas y la financiación histórica quedó en **−9,34 pb**. Hasta el extremo superior del intervalo fue negativo. Se archiva la hipótesis sin reglas operativas para 0.17.0. OFA-01 permanece archivada como inconclusa.

[Protocolo](protocolo-0.16.0.md) · [Decisión, cortes, ajustes e intervalos](../results/flow-0.16.0/decision.json) · [Población](../results/flow-0.16.0/population_summary.csv) · [Evaluación](../results/flow-0.16.0/evaluation_summary.csv)

![Distribución, quintiles, presión, estabilidad y economía de FPR-01](flow-0.16.0.svg)

## Qué se midió

La pregunta fue si una proporción alta de compras o ventas agresivas con poco movimiento contemporáneo contiene información sobre un movimiento posterior en sentido opuesto. Las ejecuciones admiten varias explicaciones. No se observa reposición de liquidez ni se identifica absorción pasiva.

Se congeló localmente la fórmula, el calendario, los escenarios y la decisión en el [commit b991035](https://github.com/Muriciod/quant-backtest/commit/b991035fc4cc4bac54c3dfb64ec19d0a11dc5073) antes del preflight y de medir retornos. La publicación remota se verificó después de la evaluación, al habilitarse el push. SHA-256 del protocolo `66d4e0a9896c4b2cd0fc9f370e74780f15b35f183546c6fe0e419c5e16a70c26`. No se exploraron otros parámetros.

### Auditoría de cobertura

- Se revisaron las instrucciones permanentes, el README, la hoja de ruta, el historial de cambios, el [informe de OFA-01](informe-0.15.0.md), su [protocolo](protocolo-0.14.0.md), aclaraciones y controles de calidad. Al inicio el árbol estaba limpio y main coincidía con GitHub en `48c3957`. Pasaron las 388 pruebas originales.
- El [inventario de minutos](../results/ofa-preflight-0.15.0/inventory.csv) comprende tres meses calendarios completos de [velas públicas USDⓈ-M de Binance](https://github.com/binance/binance-public-data#klines-1) por contrato. Se usó el volumen taker comprador en unidades base de cada minuto. El [detalle de operaciones y OI](../results/ofa-preflight-0.15.0/detail_inventory.csv) cubre solo 45 sesiones contrato-día elegidas por presión. El único día de puntas de OFA-01, sus 54 episodios y los dos días discontinuos del piloto tampoco representan el mercado completo. Los paneles horarios o spot de otras versiones no sustituyen al flujo de estos perpetuos a cinco minutos.
- Se verificaron hashes, relojes, precios, volumen y conciliación horaria. De 662.400 minutos se admitieron 660.960. La [regla de calidad](calidad-0.15.0.md) previa conserva las cuatro sesiones reparadas por REST el 14 de noviembre. La discrepancia de BTC del día 10 impide usar sus 1.440 minutos. Quedan 91 fechas comunes completas y otra con cuatro activos. No hubo descargas, relleno de huecos ni acceso a datos de 2025.
- De 132.192 velas de cinco minutos, los seis tramos consumen 120 observaciones de calentamiento. Hay 132.072 señales antes de exigir horizonte. Se pierden seis ventanas junto al hueco y siete por contrato al final, incluida la que saldría a medianoche del 1 de febrero. Quedan **132.031**. Se incluyen cruces de medianoche continuos. [Calendario sesión por sesión](../results/flow-0.16.0/coverage.csv).

| Contrato | Sesiones válidas | Con OI parcial o completo | Ventanas elegibles |
|---|---:|---:|---:|
| BTCUSDT | 91 | 9 | 26.155 |
| ETHUSDT | 92 | 7 | 26.469 |
| NEARUSDT | 92 | 15 | 26.469 |
| AVAXUSDT | 92 | 8 | 26.469 |
| LINKUSDT | 92 | 6 | 26.469 |

### Definición causal

Al cierre UTC t de cada intervalo de cinco minutos, B son compras agresivas, V el volumen total y S = V − B las ventas agresivas. Las presiones B/V y S/V suman uno. D = (B − S)/V. Se mide el movimiento m = 10⁴(C/O − 1) en pb. La escala σ es la raíz de la media de m² en las 20 velas previas. Mide magnitud contra cero y excluye la vela evaluada. El movimiento absoluto normalizado es M = |m|/σ.

**F = −D/(1 + M)** conserva en reposo la magnitud del delta y la divide por dos ante un movimiento típico. El denominador es adimensional y al menos uno. Por eso F pertenece a [−1, 1]. Un valor positivo anticipa alza. Sin V o σ positivos no se emite señal. Se rechaza una fuente inesperadamente incompleta. El cero de la señal queda en la muestra. Se usa Y = 10⁴(C a t+30 min / C a t − 1).

En el trimestre, F tuvo media 0,00777, desviación 0,10903, mediana 0,00801 y extremos −0,75182 y +0,62452. La correlación con Y fue 0,00878 y la pendiente 5,87 pb por unidad. El bruto agregado fue +0,94 pb. Estas cifras incluyen el período de ajuste inicial.

## Evaluación cronológica

Se ajustó cada regresión con constante sobre filas de los cinco contratos. Para diciembre se usaron 42.751 etiquetas de noviembre. Para enero, 87.391 de noviembre y diciembre. Cada ajuste termina con la última salida a las 23:55 UTC del mes anterior. Se purgan las 30 etiquetas que llegan al corte o lo cruzan en cada ajuste. Los cuantiles por activo permanecen fijos desde noviembre. Las señales de evaluación incluyen todas las ventanas elegibles de diciembre y enero. Ambos meses habían sido estudiados previamente, por lo que esta validación es exploratoria.

Los 89.250 registros de evaluación corresponden a 17.850 instantes y 62 fechas. Los retornos consecutivos comparten cinco de seis intervalos. Para los IC percentiles del 95 % se remuestrearon bloques móviles de siete días conjuntos para todos los contratos, 10.000 réplicas con semilla 1600, con las predicciones ya ajustadas. Se conservaron las relaciones intradía y entre símbolos. Los IC son condicionales a esos ajustes y a una historia corta, con pocos bloques semanales efectivos y menor representación de las fechas de borde.

| Magnitud en evaluación | Estimación | IC 95 % |
|---|---:|---:|
| Pearson entre F e Y | 0,00632 | [0,00140, 0,00863] |
| Pendiente por unidad de F, pb | 4,327 | [0,986, 6,217] |
| Reducción del error cuadrático medio al añadir F, pb² | 0,372 | [−0,114, 1,060] |
| Bruto por nominal, pb | 0,675 | [0,178, 0,913] |
| Con comisión y funding, pb | −9,336 | [−9,835, −9,097] |
| Neto base, pb | −11,336 | [−11,835, −11,097] |
| Neto en estrés, pb | −16,336 | [−16,835, −16,097] |

Una desviación típica de F en evaluación equivale a unos **0,46 pb** de movimiento estimado por la recta. El cuadrado de la correlación explica cerca del 0,004 % de la variación en esa misma muestra. La incertidumbre sobre la mejora incremental incluye cero.

| Quintil | Ventanas | F medio | Y medio en pb |
|---|---:|---:|---:|
| Q1 | 16.741 | −0,1422 | −0,322 |
| Q2 | 18.409 | −0,0535 | 1,032 |
| Q3 | 19.906 | 0,0087 | 1,513 |
| Q4 | 18.254 | 0,0702 | 2,062 |
| Q5 | 15.940 | 0,1609 | 0,771 |

La diferencia Q5 menos Q1 es +1,09 pb, con el mayor retorno en Q4. El efecto no crece de manera monótona. Con F positivo hay 47.021 filas e Y medio +1,603 pb. Con F negativo hay 42.228 e Y medio +0,433 pb. El único cero no toma exposición. Al ponderar por magnitud y orientar por signo, el bruto es +1,237 pb para largos y +0,006 para cortos. La deriva del mercado importa.

### Estabilidad

| Grupo | Pearson | Bruto pb | Neto base pb |
|---|---:|---:|---:|
| BTC | 0,0104 | 0,487 | −11,525 |
| ETH | 0,0051 | 0,288 | −11,715 |
| NEAR | 0,0060 | 0,876 | −11,136 |
| AVAX | 0,0101 | 1,497 | −10,527 |
| LINK | 0,0050 | 0,488 | −11,516 |
| Noviembre 2023, ajuste inicial | 0,0136 | 1,448 | −10,562 |
| Diciembre 2023 | 0,0051 | 0,717 | −11,296 |
| Enero 2024 | 0,0072 | 0,632 | −11,376 |

Cada activo tiene 17.850 ventanas de evaluación. Por mes son 42.781 en noviembre, 44.640 en diciembre y 44.610 en enero. Al separar por minuto de inicio módulo 30, las seis fases sin superposición interna por contrato tienen 14.875 filas cada una. En orden de 0 a 25 minutos el bruto es 0,30, 0,06, 1,15, 0,88, 0,21 y 1,40 pb. Pearson cambia de signo en una fase. Las fases siguen compartiendo historia entre sí.

- Con tendencia BTC alcista, lateral y bajista, el bruto es +0,59, +0,79 y −0,80 pb respectivamente. Solo hay dos fechas bajistas frente a 20 alcistas y 40 laterales. Se usaron los 21 cierres diarios de BTC anteriores al día. El régimen de volatilidad anualizada de BTC fue bajo en toda la evaluación. Falta contraste con alta volatilidad según ese criterio.
- Por tercil de σ local, de menor a mayor, el bruto es +0,59, +0,39 y +1,05 pb. Con volumen por debajo de la media de 20 velas previas es +0,87 pb y en el resto +0,27. Dentro del rango previo de 20 velas es +0,90 pb, por debajo −0,59 y por encima −2,35.
- Con CVD diario negativo y positivo, los brutos son +0,61 y +0,85 pb. Por debajo y por encima del VWAP acumulado UTC son +0,47 y +0,86 pb. El cambio de OI, demorado cinco minutos y reiniciado ante ceros, cubre 12.890 ventanas del trimestre y solo 7.176 en evaluación. Con caída y subida del OI se observan +2,27 y +0,49 pb en esa muestra seleccionada. No se extrapolan esas diferencias.
- En el [diagnóstico trimestral](../results/flow-0.16.0/diagnostic_summary.csv), las correlaciones con Y fueron −0,00885 para presión compradora y delta, +0,00885 para presión vendedora, −0,02029 para movimiento firmado, +0,01757 para M, +0,00982 para volumen relativo y +0,02050 para σ. Las proporciones de presión son transformaciones lineales del delta. El gráfico de presión representa desplazamiento simultáneo. Los extremos son muy escasos. Los desgloses son descriptivos, sin selección de reglas ni pruebas múltiples confirmatorias.

## Referencias y viabilidad

| Referencia | ECM en pb² | Bruto en pb | Neto base en pb |
|---|---:|---:|---:|
| Cero | 5.359,722 | 0,000 | 0,000 |
| Media histórica | 5.360,163 | 1,050 | −11,057 |
| Delta relativo | 5.360,130 | −0,664 | −12,654 |
| Delta invertido | igual al delta con pendiente libre | 0,664 | −11,347 |
| Momentum | 5.357,811 | −0,145 | −12,144 |
| Reversión simple | 5.357,811 | 0,145 | −11,857 |
| F | 5.360,075 | 0,675 | −11,336 |
| Delta y movimiento | 5.358,518 | — | — |
| Delta, movimiento y F | 5.358,147 | — | — |

El [ECM](../results/flow-0.16.0/forecast_summary.csv) compara pronósticos de Y. Cambiar el signo de un regresor con pendiente libre da el mismo ajuste. Para la [comparación económica](../results/flow-0.16.0/benchmark_summary.csv) se preservaron las direcciones fijas del registro. Las medias de ajuste eran positivas en ambos meses. El precio solo obtuvo menor error conjunto que el modelo ampliado. F apenas sumó 0,010 pb brutos frente a −D. Su correlación trimestral con D fue −0,9435.

Para pesos w se divide la suma de wY por la suma de |w|. Con F, |w| medio fue 0,08470. Se define resultado cero sin exposición. La financiación se aplica según el pago efectivo en (t, t+30 min], con signo contrario para cortos y marca del pago. Se observaron 5.550 ventanas con financiación distinta de cero. Su aporte fue −0,00989 pb. La comisión media fue 10,00033 pb al aplicar 5 pb a cada pata sobre el nominal correspondiente. Las tasas, marcas y comisiones unitarias se calculan con Decimal y las estadísticas ponderadas en coma flotante. El escenario base añade 1 pb por spread y 1 por deslizamiento en total. En estrés son 3 y 4. Son supuestos de investigación, sin mediciones de puntas en esta versión.

Después del funding solo quedarían unos 0,665 pb para cubrir todos los costos de ida y vuelta. La condición C ya se cumple antes de sumar spread o deslizamiento. Los cierres son teóricos y el precio que forma la señal puede no estar disponible para operar. Se desconoce el efecto de latencia, profundidad, lotes, impacto y compensación entre ventanas. No se construyó una cartera, no se sumaron ventanas como beneficios independientes y no hubo órdenes reales.

## Alcance y reproducción

La elección previa de cinco contratos líquidos y supervivientes limita la generalización. Son tres meses ya observados, con dos meses de evaluación, posible dependencia de más de una semana y costos supuestos. No se estima rentabilidad futura. No se justifica descargar Book Ticker ni iniciar una búsqueda retrospectiva de filtros. **2025 sigue reservado.**

[Instrucciones de reproducción](../TECHNICAL_GUIDE.md#reproducción-de-fpr-01). Python 3.11.8, NumPy 2.4.6 y pandas 3.1.2. Se replicaron los ocho CSV y el JSON byte por byte, además del SVG. El [control independiente](../research/verify_0160.py) volvió a agregar los minutos por reloj, calculó F e Y y asignó ventanas desde cada pago, obteniendo el mismo neto base. Los CSV de observaciones y predicciones se conservan localmente con hashes en el registro. Pasaron las 404 pruebas, 388 previas y 16 nuevas.

**Publicación.** Se creó el commit de versión y se hizo push a [Muriciod/quant-backtest](https://github.com/Muriciod/quant-backtest). Se verificó la sincronización de main con [838c1c531c25867b431af86aafa06b52e02fa61e](https://github.com/Muriciod/quant-backtest/commit/838c1c531c25867b431af86aafa06b52e02fa61e) antes de añadir esta constancia documental.
