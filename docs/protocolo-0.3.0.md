# Protocolo de investigación 0.3.0

Plan previo a la corrida. Primero probar los indicadores y sus señales con series sintéticas. Integrarlos por la interfaz on_close, validar la reserva temporal y los controles pasivos, ejecutar la matriz completa del TOML y repetirla para comparar archivos.

## Diseño fijado antes de ejecutar

La [configuración](../examples/lab.toml) fija una parametrización por hipótesis, dos activos, dos frecuencias, cuatro ventanas independientes en su ejecución y tres escenarios. Son 288 corridas de estrategia. Los escenarios de entrada, salida y slippage por lado, en puntos básicos, son 0/0/0, 10/12/5 y 25/25/20. El nominal fijo es 5.000 USDT sobre 10.000 iniciales. Las operaciones y la valuación siguen las convenciones de 0.2.0.

Desarrollo en 2022 completo y del 25 de marzo de 2023 al fin de ese año. Validación interna en cada semestre de 2024. Estas ventanas cubren el último año calendario completo previo al hueco del 24 de marzo de 2023 y el tramo posterior hasta la reserva, con cortes por calendario. Cada una empieza en efectivo y con indicadores vacíos. Los resultados de 0.2.0 ya incluyen parte de estos datos. Queda reservado todo 2025. El límite UTC exclusivo es el 1 de enero de 2025. Se rechazan rangos posteriores, superpuestos y discontinuos dentro de una corrida.

## Hipótesis, señales y límites

Las ventanas se miden en velas. Las entradas requieren estar en efectivo y las salidas requieren una posición abierta. Cada decisión usa el cierre observado y se ejecuta en la apertura siguiente. Solo se emiten señales después del calentamiento indicado.

| Estrategia | Hipótesis y regla | Primera decisión posible | Limitación |
| --- | --- | --- | --- |
| EMA 20/50 | Una tendencia puede persistir por reacción gradual. Comprar si la diferencia rápida menos lenta pasa de ≤0 a >0. Vender en el cruce inverso. Ambas EMA parten del primer cierre. | Cierre 51 | Retraso y cruces repetidos en mercados laterales. |
| Donchian 20/10 | Una ruptura puede atraer demanda adicional. Comprar al cerrar sobre el máximo de los 20 máximos previos. Salir por debajo del mínimo de los 10 mínimos previos. Se excluye la vela actual de los dos canales. | Cierre 21 | Falsas rupturas y salidas tardías en gaps. |
| Bollinger 20/2 | Un desequilibrio transitorio puede revertir. Comprar si el cierre está por debajo de la media simple menos dos desviaciones poblacionales y salir al alcanzar o superar la media. La ventana incluye el cierre. | Cierre 20 | Una caída persistente puede prolongar la pérdida. |
| RSI 14/30/50 | Una presión vendedora extrema puede agotarse. Comprar con RSI ≤30 y salir con RSI ≥50. Medias iniciales simples de 14 cambios, luego suavizado de Wilder con peso 1/14. Sin movimiento se usa 50. | Cierre 15 | La sobreventa puede persistir y el indicador ignora la magnitud monetaria. |
| MACD 12/26/9 | La aceleración del movimiento puede persistir. Comprar en cruce ascendente del MACD sobre su EMA de señal, salir en cruce descendente, con la misma convención de signos de EMA. Inicializar la señal con el primer diferencial calentado. | Cierre 35 | Ruido y costos de rotación en mercados sin dirección. |
| Momentum 24 | La reacción gradual puede producir continuidad del retorno. Comprar si cierre/cierre de 24 velas atrás − 1 supera el umbral 0. Salir al volver a ese umbral o por debajo. | Cierre 25 | Vulnerable a reversiones y al efecto del precio que sale de la ventana. |

Cada EMA usa peso 2/(n+1). Los parámetros figuran en el TOML. El período de 24 velas representa duraciones distintas en 1h y 4h. La evaluación compara temporalidades incluyendo esa diferencia.

## Controles y decisiones

El efectivo devenga cero. Buy and Hold pleno destina el saldo disponible incluida la comisión a la primera entrada permitida. La referencia equivalente combina efectivo y esa misma compra para igualar a posteriori la media temporal del peso invertido al cierre, promedio de (equity − efectivo)/equity. La fracción se resuelve por bisección sobre el presupuesto, sin buscar rentabilidad. El cálculo es descriptivo y posterior a la simulación. Jamás alimenta las señales. Igualar el peso medio permite que difieran el tiempo expuesto, la secuencia de riesgo y el drawdown. Las tres referencias usan la misma ventana y costos. La exposición temporal de 0.2.0 se informa por separado.

Cada celda con menos de 30 operaciones cerradas se marca insuficiente. Es un umbral práctico de cribado. Se mide la concentración como participación de las tres mayores ganancias en la suma de ganancias netas positivas cerradas, y se marca alta si supera 50 %. También se muestra el PnL abierto. Se consideran alcistas sostenidas las ventanas con retorno del activo ≥20 % y al menos dos tercios de los meses UTC positivos, contando los fragmentos de mes incluidos. Se comparan resultados por activo, frecuencia, período y régimen. BTC y ETH pueden estar correlacionados. Las temporalidades y los escenarios sobre los mismos precios también son dependientes.

Para cada estrategia se usan todas las celdas de validación interna con igual peso. Se propone descarte de la configuración si las medianas de retorno base y exceso frente a Buy and Hold equivalente son ambas ≤0. Para pasar a revisión se exigen al menos 75 % de celdas con muestra suficiente, medianas positivas de exceso y retorno de estrés, mediana de drawdown base ≤25 %, concentración mediana ≤50 %, y mediana de retorno base positiva en ambos activos, ambas frecuencias y en ventanas sin alza sostenida. Si falta algún contraste o no se cumple el filtro, queda inconclusa salvo descarte. Los descartes con muestras pequeñas son decisiones operativas provisionales. Se muestran todas las pérdidas.

Los umbrales son heurísticos. La comparación múltiple, la dependencia temporal y las ventanas previamente observadas limitan la inferencia. No se afirma significación estadística ni robustez fuera de muestra. [Harvey, Liu y Zhu sobre comparaciones múltiples](https://doi.org/10.1093/rfs/hhv059)
