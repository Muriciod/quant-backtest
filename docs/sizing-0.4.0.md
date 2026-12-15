# Restricción de saldo y tamaño de entrada · 0.4.0

## Qué ocurrió con las órdenes

Sobre 288 experimentos originales de 0.3.0, el motor tomó 1.094.040 decisiones al cierre. Hubo 1.026.645 HOLD, 46.431 ENTER y 20.964 EXIT. Son señales ya condicionadas por la posición. Para la auditoría, una intención agrupa una secuencia contigua de ENTER hasta el primer cierre sin ENTER. Es una definición operativa. No permite reconstruir motivos subjetivos ni contar cruces internos que el indicador decidió omitir.

Las 46.431 señales de entrada representan **25.345 intenciones**. De las 67.395 órdenes generadas, 11 vencieron sin apertura siguiente. Se presentaron 67.384, de las cuales 46.423 fueron compras. Hubo 42.001 ejecuciones y 25.383 rechazos por efectivo insuficiente. Todas las órdenes históricas coincidieron en sus 14 campos originales. Se verificó una sola orden por apertura, siempre procedente del cierre anterior. La coincidencia temporal de un cierre y la apertura siguiente se resuelve por la secuencia de eventos.

| Regla | Señales ENTER | Intenciones | Rechazos | Consecutivos | Corridas afectadas de 48 |
|---|---:|---:|---:|---:|---:|
| EMA | 1.677 | 1.677 | 18 | 0 | 1 |
| Donchian | 2.632 | 2.602 | 155 | 30 | 3 |
| Bollinger | 4.287 | 3.747 | 1.030 | 540 | 9 |
| RSI | 1.332 | 1.332 | 0 | 0 | 0 |
| MACD | 6.930 | 6.930 | 1.298 | 0 | 12 |
| Momentum | 29.573 | 9.057 | 22.882 | 20.511 | 13 |

**Causa.** Cada intento exigía 5.000 USDT más comisión, es decir, 5.005 en base y 5.012,50 en estrés. El deslizamiento modifica el precio y la cantidad comprada con ese nominal. La cuenta quedó en efectivo por debajo del umbral en 9 corridas base y 29 de estrés. En seis de ellas el efectivo aún alcanzaba para el nominal solo. No hubo rechazos con costos cero. El primer rechazo dejó la cuenta sin posición ni otra fuente de fondos. En ningún caso hubo una ejecución posterior. En las reglas que reiteran ENTER mientras persiste la condición se acumularon intentos de distintas velas. No se hallaron órdenes duplicadas en una misma vela.

**Efecto aislado de los reintentos.** Suprimir exclusivamente los ENTER consecutivos en las 38 corridas redujo los rechazos de 25.383 a 4.302 y dejó idénticos todos los saldos, valuaciones y retornos. Los 21.081 intentos adicionales inflan la frecuencia de rechazo. El filtro solo se usó en la comprobación. Cinco entradas consecutivas terminaron vencidas, de ahí la diferencia entre el total de señales repetidas y los rechazos repetidos.

**Efecto del bloqueo.** Quedaron 101.960 velas desde el primer intento rechazado, incluida esa vela. Representan una mediana de 40,43 % de cada trayectoria afectada, con extremos de 7,08 % y 77,53 %. Treinta corridas afectadas son de desarrollo y ocho de validación. Las ocho de validación son de estrés. Ninguna de las 48 celdas base de validación quedó bloqueada. La pérdida previa y el cese de actividad introducen una ruptura en la serie. No cabe extrapolar a partir del tramo posterior de retornos cero.

## Diseño y contabilidad

El nominal se calcula al cierre de la señal con la estrategia sin posición. El equity disponible coincide entonces con el efectivo E. Para fracción f y tasa de compra c, en decimales, se usan las siguientes reglas.

- `fixed` conserva el nominal N de 5.000 USDT sobre 10.000 iniciales. Su peso relativo aumenta tras pérdidas.
- `equity` fija N = f × E. Se paga N × (1 + c). Con f = 1 y comisión positiva puede rechazarse.
- `budget` fija N = f × E / (1 + c), redondeando hacia abajo en la división. N más comisión cabe en el presupuesto. La salida se financia con su propio producto. El modelo no retiene por anticipado una comisión de venta sobre un precio futuro desconocido.

Se compra N / [apertura × (1 + slippage)] en la vela siguiente. La fracción objetivo solo describe la entrada. El peso de mercado posterior varía. La venta cierra toda la posición, descontando comisión y slippage. Los 34 dígitos del motor se contrastaron con una reconstrucción de 55 dígitos de importes, cantidad, precios, costos, saldos, PnL, equity y rechazos en todas las velas. Tolerancia absoluta 10⁻²⁰, error máximo observado 8,454 × 10⁻²⁹. Las pruebas con aritmética racional y una apertura idéntica con cierres futuros distintos verifican el cálculo y la causalidad.

## Comparación emparejada

Cada fila incluye las mismas 288 condiciones, con costos cero, base y estrés. Se informan medianas por celda. Δ es la mediana de diferencias contra la referencia fija en puntos porcentuales. Generalmente difiere de restar medianas. El peso medio usa el valor de la posición al cierre sobre el equity. Tiempo es la proporción de velas con posición.

| Modelo | Retorno | Δ retorno | DD máximo | Peso medio | Tiempo | Costo USDT | Rechazos |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fijo | −6,00 % | 0,00 | 17,03 % | 21,53 % | 37,59 % | 604,19 | 25.383 |
| Equity 25 % | −3,14 % | +2,27 | 8,88 % | 11,02 % | 43,12 % | 311,25 | 0 |
| Presupuesto 25 % | −3,14 % | +2,27 | 8,88 % | 11,00 % | 43,12 % | 310,47 | 0 |
| Equity 50 % | −6,66 % | −0,14 | 17,09 % | 21,82 % | 43,12 % | 624,89 | 0 |
| Presupuesto 50 % | −6,65 % | −0,14 | 17,09 % | 21,79 % | 43,12 % | 623,32 | 0 |

En las **38 celdas originalmente bloqueadas** los cambios combinan exposición, capitalización, rotación y continuidad. Permitir la operación sin fondos habría violado el mandato spot. El efecto causal de financiar órdenes rechazadas a nominal constante queda sin identificar.

| Modelo | Retorno | Δ retorno | DD máximo | Cierres | Tiempo | Costo USDT |
|---|---:|---:|---:|---:|---:|---:|
| Fijo | −50,28 % | 0,00 | 50,89 % | 109 | 24,99 % | 4.150,00 |
| Equity 25 % | −29,18 % | +21,02 | 30,26 % | 177 | 48,19 % | 2.742,76 |
| Presupuesto 25 % | −29,13 % | +21,06 | 30,21 % | 177 | 48,19 % | 2.740,62 |
| Equity 50 % | −50,08 % | +0,11 | 51,57 % | 177 | 48,19 % | 4.478,26 |
| Presupuesto 50 % | −50,02 % | +0,18 | 51,51 % | 177 | 48,19 % | 4.472,89 |

Con presupuesto de 50 % mejoraron 19 de 38 y el cambio individual abarcó desde −38,85 hasta +19,11 puntos. Continuar también permitió seguir perdiendo. En las 48 celdas base de validación, la mediana de drawdown pasó de 13,25 % en fijo a 6,67 % con presupuesto de 25 % y 13,03 % con 50 %. Los pesos medios respectivos fueron 22,13 %, 11,90 % y 23,45 %. La reducción del riesgo al 25 % es coherente con el menor capital expuesto. Se conserva el fijo como referencia para decidir.

[Auditoría por celda](../results/study-0.4.0/tables/audit.csv) · [Tamaños y diferencias](../results/study-0.4.0/tables/sizing.csv) · [Resumen por grupo](../results/study-0.4.0/tables/sizing_summary.csv) · [Órdenes](../results/study-0.4.0/orders.csv)
