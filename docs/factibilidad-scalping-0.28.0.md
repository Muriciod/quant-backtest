# Scalping de 5 a 60 minutos · Factibilidad de datos en 0.28.0

**Resultado documental.** El inventario autorizado permite describir el costo que debería cubrir una operación. No alcanza para comprobar una estrategia de scalping ejecutable. No se hizo otro backtest, consulta de alta frecuencia ni reconstrucción de ticks. Tampoco se usaron pilotos L2.

## Cobertura y reloj

Los [metadatos verificados](../results/discovery-0.28.0/coverage.csv) cubren 17.520 intervalos horarios UTC por cada uno de cinco contratos lineales durante 2021 y 2022, tanto de precio negociado y volumen como de marca. Hay 2.190 instantes de financiación por contrato. Estos conteos describen archivos horarios. No se midió la existencia de series de menor intervalo en el proveedor.

| Tenencia | Resolución mínima propuesta para la señal | Cobertura verificable con este inventario | Demora ilustrativa de 1 s / 5 s como parte de la tenencia | Ejecución que falta |
| --- | --- | --- | --- | --- |
| 5 min | 1 min o eventos | Sin barras subhorarias auditadas | 0,333 % / 1,667 % | Bid/ask por evento, tamaño y profundidad |
| 15 min | 1 o 5 min | Sin barras subhorarias auditadas | 0,111 % / 0,556 % | Bid/ask al recibir y al ejecutar, tamaño |
| 30 min | 5 min | Sin barras subhorarias auditadas | 0,056 % / 0,278 % | Bid/ask y operaciones con secuencia |
| 60 min | 1 h para señales al cierre | Cinco series completas por tipo de vela. Falta secuencia intrahoraria | 0,028 % / 0,139 % | Bid/ask posterior al cierre, profundidad y marca intrahoraria |

La columna de demora divide supuestos de latencia de una punta por los segundos de tenencia. No son mediciones de Binance ni estimaciones de degradación. Habría que conservar hora de evento, recepción, disponibilidad, envío hipotético y ejecución, auditar desfases y huecos y aplicar por separado la latencia de salida. El próximo precio negociado puede ser inalcanzable para el tamaño de la cuenta. Harían falta límites de cantidad y precio vigentes, liquidez consumible, fills parciales, escenarios de salto y, para órdenes pasivas, prioridad en cola y probabilidad de no ejecutar. Una marca horaria tampoco resuelve el orden de los límites de riesgo dentro de la vela.

## Movimiento mínimo

Se conservan los [supuestos de ASD-02](protocolo-asd-02.md) como ejercicios de presupuesto. No se han estimado para scalping ni constituyen tarifas o liquidez observadas. En la base se cargan 5 pb de comisión y 1 + 1 pb de medio spread y deslizamiento por lado. En el adverso, 8 y 2 + 4 pb. A precio de referencia plano, la ida y vuelta cuesta 14 y 28 pb respectivamente. Sobre 2.000 USDT de nominal equivalen a 2,80 y 5,60 USDT. La provisión de 2 pb suma 0,40 USDT al presupuesto. Si se cruza un pago, el flujo real puede superar la provisión, ser cero o tener signo contrario.

Para un cambio favorable `g` en pb del precio de referencia, el cociente salida/entrada es `R = 1 + s·g/10000`, con `s = 1` largo y `s = −1` corto. Sean `f` la comisión y `k` la suma de medio spread y deslizamiento por punta, ambos en pb. El impacto de ejecución es `k(1+R)`. Las comisiones sobre fills son `f[(1+s·k/10000)+R(1−s·k/10000)]`. Con cargo de financiación `F` y objetivo neto `n` sobre nominal de entrada, el movimiento mínimo es

`g = [n + 2(k + f) + F] / [1 − s(k + f)/10000 + f·k/100000000]`.

| Objetivo neto en pb | Base sin pago | Base con provisión | Adverso sin pago | Adverso con provisión |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 14,01 / 14,00 | 16,02 / 15,99 | 28,04 / 27,97 | 30,05 / 29,96 |
| 2 | 16,02 / 15,99 | 18,02 / 17,99 | 30,05 / 29,96 | 32,05 / 31,96 |
| 5 | 19,02 / 18,99 | 21,02 / 20,99 | 33,05 / 32,96 | 35,05 / 34,96 |
| 10 | 24,02 / 23,99 | 26,02 / 25,99 | 38,06 / 37,95 | 40,06 / 39,95 |

Cada celda da la suba para largo y la baja para corto en pb, redondeadas hacia arriba a 0,01 pb. La ligera asimetría proviene del nominal de salida. La tabla sirve para los cuatro horizontes bajo el mismo costo supuesto y una operación completamente ejecutada. No informa la frecuencia con que se habría alcanzado el movimiento. El modelo de cuatro horas conserva su propia regla registrada de 16 pb estimados. No se modificó en función de esta cuenta.

Cualquier investigación con otro horizonte requiere autorización y registro previos, además de un inventario diseñado para la nueva resolución y costos. No se deduce que acortar el plazo haga viable el método.
