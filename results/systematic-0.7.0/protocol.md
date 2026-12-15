# Systematic Trading Lab · registro 0.7.0, revisión 1

Registro previo al experimento. La unidad de decisión es una regla de day trading programable. Se permite describir resultados aun con baja potencia. Esta vía exploratoria se separa del preflight confirmatorio de 0.6.0. Siguen archivados los resultados y criterios de las versiones anteriores.

## Universo y calendario congelados

BTC/USDT y ETH/USDT Binance Spot, por separado. Último tramo continuo común completo de los recortes 0.5.0 de 15 minutos, desde 2023-03-25 00:00 UTC hasta el final de 2024, 648 días por activo. Ya estudiados. Sin descargas, posiciones cortas, interpolaciones ni datos de la reserva. Los primeros valores se inicializan dentro del tramo. Guardar huellas del protocolo, código y CSV. Un experimento por combinación de regla, activo y costos. Sin optimización, filtros de flujo ni selección posterior.

## Observables

Cada fila se identifica por apertura UTC t y se entrega en t + 15 min. La base de 5 min se admite para construir contextos, sin simularla en este estudio. Se exige inicio a medianoche. A cada cierre se actualiza la última hora completa y cada bloque de cuatro horas anclado a 00 UTC que haya terminado. Se conservan sus valores hasta el siguiente cierre. Tendencia positiva si el último cierre 4H supera estrictamente al anterior.

En 1H, con w=2 configurable, swing high exige máximo estrictamente mayor que cada uno de los w máximos a cada lado. Swing low invierte la desigualdad. Se publican al cerrar la segunda hora derecha. Se comparan con el pivote anterior de su tipo incluso si se rompió. SH/SL marcan el primero, HH/LH máximos mayor/menor, HL/LL mínimos mayor/menor y EQH/EQL empates. Cada lado mantiene el último nivel confirmado sin ruptura. Antes de incorporar nuevos pivotes, un cierre estricto fuera del nivel consume ese lado. BOS inicia o continúa dirección, CHoCH invierte la última ruptura. Barrido inferior exige mínimo por debajo y cierre por encima, superior exige máximo por encima y cierre por debajo. Se admite barrido doble y se conserva el nivel recuperado. La igualdad al cierre no cuenta. Los eventos de cada hora permanecen identificados por esa hora.

VWAP diario o semanal = suma de volumen cotizado / suma de volumen base, por día UTC o semana ISO desde el lunes. La primera semana puede ser parcial. Con solo OHLCV se etiqueta typical y se sustituye cada precio medio p por (H+L+C)/3. Bandas ±1 sigma configurable, sigma² = suma(v p²)/suma(v) − VWAP², con v base y p media de cada vela, sin dispersión interna de transacciones. Desviación en % = 100(C/VWAP − 1). Peso cero no actualiza sumas, sin volumen acumulado no hay valor. Cruce arriba si la diferencia C−VWAP pasa de ≤0 a >0 dentro de sesión, abajo para ≥0 a <0. Recuperación exige además mínimo ≤ VWAP actual. Sin cruces en reinicio ni en vela vacía.

## Tres cuentas independientes por activo y escenario

En cada cierre plano con volumen y apertura siguiente antes de 23:45 UTC, evaluar solo la regla correspondiente.

- **A · VWAP Trend Pullback**. Tendencia 4H positiva y recuperación del VWAP diario en 15m.
- **B · Liquidity Sweep Reversal**. El mínimo 15m perfora el swing low 1H activo que ya se conocía al abrir la vela y el cierre 15m vuelve estrictamente encima. Sin condicionar por tendencia ni VWAP.
- **C · Structure and VWAP Reclaim**. Recuperación del VWAP diario en 15m y último evento de la última hora completa igual a CHoCH alcista. La ventana incluye el cierre de confirmación y los tres cierres de 15m siguientes.

Invalidación común S = mínimo de la vela de señal. Comprar a mercado en la apertura siguiente O únicamente si O>S. Objetivo T=O+2(O−S). Elegimos dos distancias para estudiar asimetría con equilibrio teórico de 1/3 de aciertos si solo hubiera dos desenlaces sin costos ni gaps. Mantener los mismos niveles en todos los escenarios aísla los costos. No se supone un beneficio neto de 2R. Cerrar tras 16 velas (una ventana de contexto de 4H) o a las 23:45 UTC, lo primero que ocurra. Sin posiciones nocturnas. Se admite nueva señal al cerrar la vela de salida.

## Ejecución y límites

10.000 USDT iniciales por cuenta. Una posición long spot, sin deuda. Presupuesto y límite principal 0,25 % del equity plano, con tope monetario opcional. Tasas en pb de entrada/salida/slippage por lado. Referencia histórica del proyecto para Binance Spot 10/12/5, hipotético reducido 2/2/1, hipotético estrés 25/25/20. No representan tarifas verificadas de fondeo. Compra a O(1+s), venta a referencia × (1−s). Comisión sobre cada nominal efectivo. Riesgo unitario L = O(1+s)(1+fEntrada) − S(1−s)(1−fSalida). Nominal de compra limitado por presupuesto/L × O(1+s) y por efectivo/(1+fEntrada), redondeo hacia abajo con 34 dígitos. 1R = cantidad efectiva × L. Cada trade registra PnL neto/1R.

Stop y objetivo son disparadores de órdenes de mercado, sin órdenes límite. En apertura, gap bajo stop se vende sobre O, gap sobre objetivo se acredita como máximo T. Después se procesa vencimiento en O. Luego se evalúa el rango, incluida la vela de entrada. Si ambos niveles se alcanzan sin orden conocido, se registra ambigüedad y se aplica stop. El instante intravela queda acotado a la vela registrada. Los gaps pueden superar 1R. Se supone liquidez para ejecución plena. La interfaz Protection define el contrato long spot. Shorts y futuros exigirán otra política de dimensionamiento, disparadores y contabilidad de garantías.

## Medición y decisión

Registrar por cuenta expectancy en R, acierto, razón de medias de ganancias/pérdidas absolutas en R, PF monetario, retorno, costos, fracción de ganancias positivas de los tres mejores trades, racha, frecuencia por día y duración media hasta el extremo superior de la vela de salida si es intravela. Medir equity al cierre cada 15m. Pérdida diaria máxima desde equity de inicio UTC al mínimo del día incluido el inicio. Contar días que alcanzan 1 % de pérdida y días que alcanzan 5 % de drawdown desde máximo histórico, sin interrumpir la cuenta. Límites ilustrativos independientes. Informar riesgo simultáneo inicial máximo por cuenta. Etiqueta de régimen por día de entrada según tendencia de 0.4.1 con 21 cierres previos, solo diagnóstico. Graficar en base la primera ganadora y perdedora sin ambigüedad y la primera ambigua de cada serie si existe.

Resultados exclusivamente exploratorios. Confirmación futura requiere nuevo registro, parámetros congelados, preflight favorable, muestra independiente, potencia, calibración y criterios de aprobación fijados antes de observar retornos. Se conservan los protocolos 0.3.0–0.6.0 y la lista vacía para 2025.
