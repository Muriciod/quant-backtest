# CAR-01 · ¿Compensa el funding el costo de cubrir spot?

**B · Evidencia insuficiente. Hipótesis archivada.** Los cobros de financiación superaron los costos base en BTC y ETH a 30 días. Ambos rindieron menos del 3 % anual exigido y perdieron dinero con cada una de dos perturbaciones previstas por separado. En once de sus 46 ciclos faltó garantía aun agotando la reserva. El resultado incluye salidas hipotéticas tras esos incumplimientos.

[Panel de 120 gráficos](../results/carry-0.13.0/carry.html) · [Protocolo registrado](protocolo-0.13.0.md) · [Anexo de disponibilidad](addenda-carry-0.13.0.md) · [Método y fuentes](tecnica-0.13.0.md) · [Veredicto JSON](../results/carry-0.13.0/audit.json)

## De dónde salió el resultado

Cada serie comenzó con **10.000 USDT propios**. En cada ciclo se presupuestó 40 % para comprar spot, 40 % para respaldar el short lineal de igual cantidad y 20 % de reserva. Una unidad comprada y otra vendida compensan gran parte del cambio común de precio. Sigue importando cuánto se separan ambos mercados y cuál de las cuentas puede atender un pago.

En BTC, los 7.082,56 USDT ganados por el precio spot se enfrentaron a 7.100,74 perdidos en el perpetuo. Quedaron −18,19 por la variación del diferencial. El short cobró 677,79 de funding y pagó 20,37. Las cuatro ejecuciones por ciclo consumieron 365,83 entre comisiones y deslizamiento. La suma sin redondeos dejó **273,40 USDT**. En ETH las dos patas aportaron +5.050,65 y −5.065,99 antes de costos y financiación.

### Atribución a 30 días en USDT

| Activo | Cobros | Pagos | Funding firmado | Comisiones | Deslizamiento | Funding tras costos | Cambio de base | Final |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC |677,79|20,37|657,42|288,81|77,02|291,59|−18,19|10.273,40|
| ETH |696,94|14,32|682,62|286,30|76,35|319,97|−15,34|10.304,63|
| NEAR |69,46|1,48|67,98|39,19|10,45|18,33|+3,43|10.021,76|
| AVAX |114,85|0,00|114,85|67,41|17,98|29,46|−14,41|10.015,05|
| LINK |212,66|0,00|212,66|36,96|9,86|165,84|−1,54|10.164,30|

El [efectivo](../results/carry-0.13.0/benchmarks.csv) quedó en 10.000. La comparación ilustrativa al 3 % efectivo anual terminó en 10.609. Las diferencias de BTC y ETH frente a esa referencia fueron −335,60 y −304,37. Ninguna serie base la superó. Todas las tasas de retorno se calculan sobre el patrimonio completo, incluidos la reserva y los días en efectivo.

### Horizonte principal, 730 días de enero de 2023 a diciembre de 2024

| Activo | Neto acumulado | Anual compuesto | Sharpe | Sortino | DD máx. horario | Entradas de 23 | Pérdidas | Déficits | Días con short |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC |2,734 %|1,358 %|2,80|3,43|0,421 %|23|6|6|631,71|
| ETH |3,046 %|1,512 %|3,27|4,16|0,672 %|23|5|5|632,25|
| NEAR |0,218 %|0,109 %|0,63|0,87|0,201 %|3|1|2|43,96|
| AVAX |0,150 %|0,075 %|0,36|0,47|0,320 %|5|3|5|38,83|
| LINK |1,643 %|0,818 %|2,93|7,55|0,281 %|3|1|1|64,58|

Un déficit puede terminar en ganancia. Las columnas de pérdidas y déficits se superponen. En las tres alternativas la mayoría de las entradas excedió el límite de 10 pb del volumen horario anterior. En LINK dos salidas superaron ese umbral, con un máximo de 21,10 pb. Una reducción se procesa igual y queda señalada. Los pocos ciclos admitidos y los períodos en efectivo limitan la comparación de ratios.

## Qué cambia con las condiciones

Retorno total sobre las mismas fechas. Solo la columna de 30 días base decide junto con las condiciones de robustez registradas. Los escenarios a la derecha cambian un supuesto por vez.

| Activo | 7 d | 30 d | 180 d | 30 d costos ×2 | 30 d tasa ×½ | 30 d −1 pb por pago | 30 d demora 1 h |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC |−6,71 %|+2,73 %|+2,27 %|−0,92 %|−0,62 %|−10,94 %|+6,82 %|
| ETH |−6,24 %|+3,05 %|+3,67 %|−0,58 %|−0,41 %|−10,80 %|+8,37 %|
| NEAR |+0,11 %|+0,22 %|+1,39 %|−0,28 %|−0,12 %|−0,41 %|−0,21 %|
| AVAX |−0,24 %|+0,15 %|+2,10 %|−0,36 %|−0,42 %|−1,49 %|−0,30 %|
| LINK |−0,07 %|+1,64 %|+0,45 %|+1,17 %|+0,58 %|−1,25 %|+2,66 %|

A siete días, BTC perdió en 85 de 91 intentos y ETH en 79 de 91, con un rechazo en ETH. Hay menos tiempo para acumular financiación entre cuatro ejecuciones. A 180 días solo caben cuatro intentos por activo. En BTC los cuatro agotaron la garantía y en ETH fueron dos. El plazo previsto no equivale a la permanencia conseguida.

Con una hora de demora, el desfase añadió 406,62 y 493,37 USDT de PnL de precio en BTC y ETH, pero restó 42,58 y 45,40 en NEAR y AVAX. El nominal residual máximo de BTC subió de 13,34 a 4.826,16 USDT y el de ETH de 58,62 a 5.130,80. Hay exposición temporal a una sola pata. Esa ganancia accidental queda fuera de la decisión.

## Estabilidad y dependencia

| Activo | 2023 | 2024 | Meses positivos de 24 | Mejor mes | Acumulado sin ese mes |
|---|---:|---:|---:|---|---:|
| BTC |+0,787 %|+1,932 %|18|mar 2024|+2,043 %|
| ETH |+1,128 %|+1,897 %|18|mar 2024|+2,349 %|
| NEAR |0,000 %|+0,218 %|3|abr 2024|+0,107 %|
| AVAX |−0,126 %|+0,276 %|2|feb 2024|−0,217 %|
| LINK |+0,581 %|+0,288 %|4|dic 2023|+0,964 %|

BTC perdió en enero, marzo, septiembre y octubre de 2023 y en agosto y septiembre de 2024. ETH perdió en enero, mayo, agosto y septiembre de 2023 y en mayo y agosto de 2024. El [calendario completo](../results/carry-0.13.0/periods.csv) conserva también períodos planos, negativos y todos los escenarios. Los años agrupan retornos por día de origen y cubren 365 intervalos cada uno.

En 56 días con tendencia previa bajista de BTC, los dos principales promediaron −0,264 pb diarios. En 212 días alcistas promediaron +0,525 y +0,698, respectivamente. En los 441 laterales fueron +0,419 y +0,403. Los primeros 21 días se informan aparte. La compensación de cantidades deja dependencia del contexto del mercado.

Las [series diarias](../results/carry-0.13.0/daily.csv) de BTC y ETH tuvieron [correlación 0,736](../results/carry-0.13.0/correlation.csv). Su media conjunta fue +0,391 pb por día, con intervalo percentil del 95 % de **+0,154 a +0,647 pb** al remuestrear meses sincronizados. Este intervalo evalúa la media frente a cero con solo 24 bloques. No prueba solvencia ni exceso sobre el costo de oportunidad. Las monedas comparten fechas, plataforma y riesgos.

## ¿Qué tan cerca estuvo de ser operable?

- **Garantía.** Los 23 ciclos de cada principal requirieron reserva. Los máximos transferidos fueron 2.042,92 USDT en BTC y 2.052,33 en ETH, con el 20 % recalculado al reinvertir. Los faltantes máximos adicionales fueron 325,27 y 688,83. Los picos de capital comprometido fueron 10.079,45 y 10.235,43. Sin contar los ciclos con déficit, la suma del PnL de los ciclos restantes fue +269,10 y +268,54. Es una atribución posterior sobre los saldos originales, sin eliminar ciclos del estudio.
- **Riesgo de base.** Entre los percentiles 1 y 99 de las aperturas horarias la base relativa de BTC osciló entre −6,58 y +11,14 pb. NEAR tuvo extremos más amplios, −18,48 y +18,16 pb. En el [choque de +5 % solo en futuro y marca](../results/carry-0.13.0/shocks.csv), el patrimonio inicial de BTC bajó a 9.792,64. Son ejercicios instantáneos sin probabilidades ni costos de salida.
- **Exposición común.** Ante una subida simultánea del 50 % al inicio, el patrimonio de BTC quedaría en 9.992,66, pero faltarían 1.992,11 de garantía plena después de agotar la reserva. El spot apreciado sigue en otra cuenta. Con una caída del 50 % quedarían 9.992,09 sin ese faltante. La barrera de 1× es propia del estudio. Identificar una liquidación real exigiría reglas y trayectorias históricas adicionales.
- **Marcas.** De 1.894 pagos mantenidos en cada principal, se aproximó la marca en 767 para BTC y 831 para ETH. Su aporte firmado fue 163,92 y 183,72. En los 13 ciclos por activo con todas las marcas publicadas, el neto sumó +272,26 y +278,38. Este subconjunto se concentra en la parte tardía del histórico e incluye cierres hipotéticos.

## Decisión según la regla registrada

Ambos principales terminaron positivos, por lo que no corresponde C. Superaron los controles de años positivos, exclusión del mejor mes, ciclos de marcas completas, entradas y límite inferior conjunto. Fallaron el umbral anual, los dos escenarios de sensibilidad exigidos y la cobertura de garantías. **Corresponde B y se archiva CAR-01.** La prueba es exploratoria en un tramo ya estudiado. No se reajustan parámetros ni se prepara un pase a confirmación. Se mantienen cerrados 2025 y los estudios anteriores.

Se conservaron las 313 pruebas previas y se añadieron 28. En las 75 series se programaron 2.950 ciclos, con 1.427 rechazos, 1.324 cierres ordinarios y 199 con déficit. La reconciliación independiente controló 59.926 movimientos de financiación y 96.641 observaciones horarias base. El mayor error de cierre fue 5,1 × 10⁻¹¹ USDT. Las dos corridas coincidieron byte a byte en los 15 archivos. Son conteos de simulaciones superpuestas.

[Resumen de las 75 series](../results/carry-0.13.0/summary.csv) · [Todos los intentos](../results/carry-0.13.0/cycles.csv) · [Requisitos de microestructura](microestructura-0.14.0.md)
