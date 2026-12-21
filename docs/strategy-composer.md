# ASD-05 · Composición de estrategias

Contrato R1 del [protocolo](protocolo-asd-05.md) y [dominios cerrados](../quant_terminal/discovery/multi/grammar.json). Una regla es un objeto de datos. El programa rechaza claves, parámetros y combinaciones ajenos al catálogo. La firma SHA-256 se calcula sobre JSON canónico con las confirmaciones AND ordenadas y únicas. El ordinal pertenece al diario. Las referencias a ICT describen formas del precio de negociación. No identifican órdenes, liquidaciones, participantes ni intenciones.

## Reloj y unidades

Cada columna corresponde a uno de los cinco contratos en orden BTC, ETH, NEAR, AVAX, LINK. Todos los índices son de apertura UTC. La barra i de duración d se conoce al cerrar, en (i+1)d. La última barra de contexto admisible es `floor((i+1)d/D)-1` para D minutos. Se exige el cierre completo. Se decide en 5/15/60/240 minutos con contexto 15/60/240/240 respectivamente. Entrada a partir de i+2 o i+3 con demora. Duraciones máximas en barras 6/12, 4/12, 2/4/8 y 3/6 respectivamente. Calentamiento común de siete días y purga de 36 horas en ambos extremos de generación de etiquetas, entrenamiento y evaluación, según la frontera derecha de cada partición. Ningún dato futuro se usa para completar el presente.

Las medias móviles terminan en la barra actual salvo indicación contraria. Sin ventana completa el indicador queda indefinido. La falta de observaciones en una división deja la condición inactiva. Precios no positivos, valores de entrada no finitos, huecos y desalineación invalidan el panel en la validación de datos. En las columnas predictoras una razón sin volumen aporta cero como valor neutro para actividad, flujo y desviación VWAP. Todas las etiquetas de régimen de estudios previos quedan fuera.

| Variable | Cálculo al cierre |
|---|---|
| EMA8 y EMA21 | Inicio en primer cierre, actualización con peso 2/(n+1) para el cierre y complemento para el estado anterior. Publicar a partir de n cierres. Cruce con igualdad anterior admitida. |
| SMA20, slope, ROC | Media simple de veinte cierres, cambio relativo de esa media en una barra y retorno simple de seis barras. |
| RSI14 | 100 × suma de cambios positivos / suma de cambios absolutos en 14 diferencias. Sin variación vale 50. |
| MACD | EMA12 menos EMA26. Histograma igual a MACD menos EMA9 del MACD disponible. |
| VWAP | Suma de volumen cotizado / suma de volumen base de negociación. Ventanas independientes de 20 barras y desde 00 UTC inclusive. Desviación relativa al VWAP móvil. Sin imputación de precio típico. |
| ATR14 | Media simple de 14 rangos verdaderos en unidades de precio. TR es máximo de alto menos bajo y distancias de ambos al cierre anterior. Primer TR igual al rango. |
| Bollinger | SMA20 ± 2 desviaciones poblacionales de 20 cierres. Ancho relativo a SMA20. Compresión si el ancho anterior es inferior a su media de veinte observaciones terminada en esa barra. |
| Donchian | Máximo y mínimo de las veinte barras anteriores. Ruptura por cierre estricto fuera del canal. |
| Volatilidad, actividad | Desviación poblacional de veinte retornos simples de una barra. Actividad relativa igual a volumen cotizado dividido por su media de veinte barras previas. |
| Flow y basis | 2 × volumen base comprador agresivo / volumen base − 1 y cierre negociado / cierre de marca − 1. Sólo agregados de velas, sin reconstruir un libro ni CVD. Funding reservado a contabilidad. |

## Estructura sin retroactividad

Se exige simetría de dirección. En los ejemplos alcistas se invierten signos y extremos para el caso bajista. Un conflicto simultáneo entre sentidos da cero.

* Swing alto estricto entre dos máximos anteriores y dos posteriores. Con máximos 4, 6, 9, 8, 7 el nivel 9 surge al cierre de la quinta barra. El swing bajo es simétrico. Los quiebres y barridos de la barra usan niveles disponibles al cierre previo. Barrido alcista si el mínimo perfora el swing bajo y el cierre vuelve por encima. Si el cierre queda por debajo hay continuación bajista, sin recuperación.
* BOS alcista con cierre anterior ≤ swing alto y cierre actual > swing alto, tolerancia cero. CHoCH requiere además BOS anterior de signo opuesto. El estado inicia neutro en el comienzo del panel y sólo cambia con otro BOS. Dos pivotes consecutivos del mismo tipo a distancia relativa ≤ 5 pb sobre el primero indican igualdad desde la última confirmación. Los mínimos iguales favorecen hipótesis alcista y los máximos, bajista. Descuento al cerrar por debajo del centro del último rango de swings confirmado y ordenado. Prima por encima.
* La zona de ruptura es el propio nivel BOS. Un FVG alcista exige mínima de la tercera barra al menos 5 pb sobre máxima de la primera y cuerpo positivo en la segunda. El hueco [100, 101] entre extremos 100 y 101 se registra sólo al cierre de la tercera. El order block mecánico registra el rango completo de la vela bajista inmediatamente anterior a un BOS alcista con cuerpo positivo ≥ ATR14. El cierre de desplazamiento da la disponibilidad.
* Por tipo prevalece la zona más nueva. Es válida para las seis barras siguientes. El primer mínimo ≤ techo consume una zona alcista. Sólo hay retest si el mínimo no atraviesa el piso y la vela cierra por encima del techo. Para el nivel BOS de ancho cero se admite perforarlo y se requiere recuperar el nivel al cierre. Un salto a través de la zona o una visita de orden dudoso no habilita entrada en una zona de ancho positivo. El nuevo patrón prevalece sobre una visita simultánea al anterior. Ejemplo con hueco [100, 101], mínima 100,5 y cierre 102 en la barra siguiente. La señal nace con ese cierre y aún falta la demora de entrada.

## Cláusulas

| Familia | Setup Long, Short simétrico |
|---|---|
| ema | EMA8 > EMA21 |
| rsi | RSI14 < 30, Short > 70 |
| vwap | Cierre inferior al VWAP móvil |
| donchian | Ruptura superior Donchian |
| pullback | EMA8 > EMA21 y cierre debajo de EMA8 |
| sweep | Barrido alcista |
| breakout, fvg, block | BOS, nuevo FVG o nuevo order block, respectivamente |
| reversion | Cierre debajo de la banda inferior |
| expansion | Compresión previa y ruptura superior Donchian |
| flow | Flujo > 0,10 y basis negativo, Short con flujo < −0,10 y basis positivo |

Los triggers permitidos por familia constan en la gramática. `now` usa el cierre del setup. `retest` exige la visita válida definida arriba. Los demás usan el último setup no nulo entre la barra actual y las dos previas y exigen signo coincidente al cierre actual. `cross` es cruce EMA8/EMA21, `roc` signo del retorno de seis barras, `reclaim` cruce del cierre sobre VWAP diario UTC dentro del mismo día, `bos` y `choch` los eventos definidos arriba. Cero significa abstención.

En contexto superior, tendencia exige diferencia EMA8−EMA21 del signo de la señal con magnitud ≥ 0,5 ATR y estrictamente positiva en magnitud. Lateral exige magnitud < 0,5 ATR. Mercado requiere ROC de BTC del mismo signo. Actividad exige ratio ≥ 1,2 y volatilidad exige volatilidad realizada mayor que su media móvil de veinte barras. `any` omite el filtro. Confirmaciones concurrentes opcionales, hasta tres, sobre el reloj de decisión. Descuento/prima, igualdad, signo del histograma MACD, RSI por encima/debajo de 50, signo de pendiente SMA o actividad ≥ 1,2. Se excluyen RSI como confirmación de RSI, actividad repetida, las parejas de confirmaciones MACD y pendiente, y repetir pendiente o MACD sobre EMA o pullback. Se mide su aporte por ablaciones interiores.

## Regla, estimadores y selector

Sin ajuste, el recorrido bruto supuesto en pb es 10.000 × ATR14 / cierre × raíz del horizonte. Es una escala de movimiento, sin calibración probabilística ni garantía de beneficio. Las alternativas ajustadas predicen el retorno simple en pb entre las aperturas i+2 e i+2+h y deben coincidir en signo. Cada prefijo entrena en conjunto los cinco activos con columnas de la gramática. Submuestreo expansivo desde el primer origen apto con paso techo(n/2048), hasta 2.048 barras por activo. Se reutilizan escalado y estimadores de ASD-04 con semilla 2903, Ridge 10, histogramas 12 iteraciones o boosting 8 etapas, profundidad 2, hoja mínima 32, tasa 0,1 y 63 bins para histogramas. Sólo ajustar al prefijo purgado. Caché local por panel, ventana, frecuencia, horizonte y estimador. Las demás condiciones se aplican después de recuperar el pronóstico bruto.

Se descuentan del recorrido estimado 15 pb en 1H/4H o 21 pb en subhora como filtro previo de fricción base y provisión de funding. El residual debe superar 0 o 10 pb según regla. La cuenta aplica sus costos reales simulados una sola vez. Cada política investiga un activo o los cinco, ambos sentidos o uno. La variante conjunta agrega otro especialista de cruce EMA8/21 para todos los activos con tendencia superior alineada, misma dirección autorizada, estimación determinista y mismo umbral. Señales opuestas en un instrumento se anulan. A igual signo prevalece el mayor residual. Una sola orden por activo y barra. Prioridad por magnitud descendente y luego índice de activo. Las posiciones abiertas conservan su salida. El [simulador](futures-margin-engine.md) aplica después el presupuesto, perfil de margen y salida.

Ejemplo de composición posible, sin resultado económico asociado. Sobre 15 minutos, tendencia horaria y barrido de un mínimo, recuperación del VWAP diario con RSI > 50 y volumen relativo ≥ 1,2. Se puede exigir además que Ridge supere el umbral. Con horizonte cuatro, salida ATR y perfil aislado 3×, el riesgo puede impedir la orden aunque haya señal.

## Propuestas y controles

Ordinal desde cero por corte. 0–5 fijan EMA8 frente a EMA21, ambos sentidos, 60 minutos, cuatro barras, salida temporal, flat1, regla directa sin filtros ni umbral extra, generalista y luego un especialista por activo. 28–37 repiten únicamente el generalista sobre los otros diez perfiles. En exploración nueva desde 6 se recorren cíclicamente las doce familias, relojes elegibles, lados, activos y perfiles, desplazando las asignaciones al completar vueltas. Los demás campos se muestrean con semilla compuesta de semilla de campaña, corte y ordinal. Cuando el coordinador entrega un progenitor interior se altera un bloque válido de la regla mediante la misma fuente. Las colisiones canónicas se cuentan y no habilitan evaluar dos veces una combinación.

Complejidad igual a una unidad de setup más una por trigger adicional, confirmación, contexto, activo especializado, restricción de lado y salida distinta de temporal. Dos más por selector conjunto. Los ajustes agregan 1 por Ridge o 3 por nivel en árboles. Controles interiores de una política fijada, omitiendo duplicados, por cambio único a generalista, ambos lados, sin contexto, sin trigger adicional, sin cada confirmación, sin modelo aprendido, sin selector conjunto, margen flat1 y referencia EMA simple al mismo reloj, horizonte, perfil y salida. Ningún control elige de nuevo al ganador.

### Verificación de la rotación antes de la primaria

La prueba de cobertura combinada detectó que usar el mismo índice modular para el activo y la frecuencia dejaba estratos sin recorrer al reservar los ordinales impares a la adaptación. La implementación ahora desplaza la frecuencia una posición adicional tras cada 36 vueltas de doce familias. El cambio empieza en la propuesta de ordinal 448. Se comprobó que las primeras 400 propuestas coinciden por SHA-256 antes y después en los tres diseños de frecuencias, para cada corte, con exploración o progenitor EMA fijo. La calibración de 20 ensayos por corte y el benchmark de 60 no alcanzan ese ordinal.

En la prueba de agenda desde 38 hasta 1998, solo ordinales pares y sin precios, se visitan los 864, 648 o 432 estratos de familia × activo × dirección × frecuencia en diseños de cuatro, tres o dos relojes respectivamente. La cobertura de propuestas no garantiza señales, ejecuciones ni evidencia estadística por estrato.
