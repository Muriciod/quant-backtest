# ASD-04 · especificación operativa del método

Complemento del [protocolo](protocolo-asd-04.md) y del [contrato de máquina](../quant_terminal/discovery/alpha/methods.json). Los detalles de temporalidad, ejecución e interpretación se heredan de [ASD-03](protocolo-asd-03.md) salvo los cambios explícitos aquí. Esta versión investiga un procedimiento exploratorio sobre fechas ya utilizadas. Las cinco familias, los tres cortes, las variantes y las repeticiones dependen entre sí. No hay acceso a C.

## Espacio finito

Cada regla usa los cinco mercados simultáneamente, sin preselección de activos. Para cada familia, frecuencia y modelo hay 2 ventanas de observación, 4 márgenes, 2 políticas de salida, 6 filtros de contexto y 3 restricciones de lado por horizonte. Variar el lado permite detectar asimetrías de continuidad y reversión y la capacidad de abstenerse de pagar el costo de la dirección contraria. No se varía el presupuesto de riesgo para aumentar la grilla. Aun en las reglas deterministas sin uso directo de la ventana en el pronóstico, el ATR sí cambia el tamaño autorizado.

| Frecuencia | Horizontes en horas | Por familia y nivel de modelo | Por familia, 7 niveles | Cinco familias |
|---|---|---:|---:|---:|
| 1 h | 2, 4, 8 | 864 | 6.048 | 30.240 |
| 4 h | 12, 24 | 576 | 4.032 | 20.160 |
| Total por corte | 5 opciones | 1.440 | 10.080 | 50.400 |

El [generador](../quant_terminal/discovery/alpha/search.py) enumera de lento a rápido familia, pareja de frecuencia y horizonte, ventana (12, 24 barras), modelo con su nivel, margen adicional (0, 10, 20, 40 pb), salida temporal o ATR, contexto y lado (ambos, solo largos, solo cortos). Rigen las listas ordenadas de los JSON. El identificador de regla empieza en uno y es estable en los tres cortes. El ordinal indica cuándo se propuso en ese corte. Se verifica la configuración definida para cada identificador, incluso los tipos de sus atributos. El máximo de campaña es 120.000 intentos, 40.000 por corte, menor que el espacio disponible. Los reintentos cuentan.

## Pronóstico, reloj y contexto

Se reutiliza el [panel horario](../quant_terminal/discovery/adaptive/panel.py). Las variables en barras de 4 h se materializan solo al cierre del bloque completo. El campo `context` de la matriz representa el log retorno de las seis últimas barras completas de 4 h de cada activo, en pb. El campo homónimo de una regla indica el filtro solicitado. La señal para la barra i se emite al cierre i+1. Se pretende operar en la apertura i+2. La etiqueta de entrenamiento es el retorno simple firmado en pb de esa apertura a la de i+2+h. Se usa un prefijo expansivo con calentamiento de 96 h, exigiendo i+26 estrictamente anterior al límite. El escenario de demora suma una hora a ambas aperturas y excluye las etiquetas que excederían la ventana. Los índices nunca se empalman entre tramos.

| Familia | Variables autorizadas en modelos ajustados | Regla determinista | Referencia simple de mecanismo |
|---|---|---|---|
| Continuación | log1, log6, trend, slope, position, relative, rms | log6 si coincide en signo con la tendencia y hay actividad al menos media | log6 |
| Reversión | deviation, vwap, abs1, position, rms, context | Desviación VWAP con signo contrario si el contexto lento absoluto no excede tres RMS | Desviación VWAP con signo contrario |
| Expansión | compression, range, position, relative, log1, atr | log1 a favor de ruptura activa con compresión previa | Ruptura activa sin exigir compresión |
| Precio, actividad y marca | log1, log6, abs1, range, rms, relative, basis, flow | log1 menos base cuando flujo comprador neto y log1 coinciden en signo | log1 |
| Especialistas | trend, slope, context, rms, atr, vwap, relative | Tendencia de la ventana | Tendencia de la ventana |

Las fórmulas exactas de las columnas y la regla original se conservan en ASD-03. Los siete niveles de modelo son la regla de la tabla, Ridge con α de 10 o 1.000, boosting clásico de 8 o 12 árboles y por histogramas de 12 o 20 iteraciones. Se reutiliza el [ajuste previo](../quant_terminal/discovery/adaptive/search.py), con semilla del estimador 2903, profundidad 2, hoja mínima 32, aprendizaje 0,1, 63 bins en histogramas y sin parada aleatoria. Escala y entrenamiento solo en el prefijo purgado. El objetivo continuo permite comparar error cuadrático en pb² con pronóstico cero y log1, sin interpretar la magnitud como probabilidad. La precisión de signo excluye pronósticos nulos y se informa el recuento de estos por separado.

[Regímenes](../quant_terminal/discovery/alpha/panel.py) al cierre, sin consultar el retorno que sigue.

- Fuerza firmada = trend / (√w × rms). Tendencia alcista desde +1, bajista hasta −1, lateral entre ambas. El filtro `trend` exige tendencia con signo del pronóstico. `range` exige lateralidad.
- Volatilidad RMS de las w últimas barras. Percentiles 25 y 75 de los cinco activos apilados en el entrenamiento purgado de esa ventana. Baja hasta el primero, alta por encima del segundo y media en el resto. `quiet` admite baja.
- Volumen cotizado de la barra sobre la media de las w anteriores. `active` exige al menos 1,20. El volumen es una aproximación de actividad sin observación de profundidad.
- `market` exige coincidencia estricta de signo con la media transversal del contexto lento ya cerrado. `any` admite cualquier estado válido. Con RMS nulo o contexto desconocido se indica abstención. Una fuente defectuosa bloquea antes el panel.
- Se enmascaran a cero los lados y contextos no permitidos. Guardar el motivo de exclusión por origen. El filtro de costos solo permite actuar si el módulo del pronóstico redondeado a ocho decimales supera 16 pb más el margen. Los 16 pb incluyen 14 pb de ida y vuelta y 2 pb de provisión de financiación. El resultado realizado usa los flujos efectivos del simulador.

La caché de pronósticos crudos se limita a una instancia del panel validado en memoria por trabajador. Cambiar de corte, prefijo o proceso destruye el ámbito. Dentro de ese panel quedan fijados datos, hashes, versión y calendario. La clave agrega SHA del contrato enlazado a la receta anterior, semilla de ajuste, inicio y fin, reloj, horizonte, ventana, familia, modelo y nivel. Solo se comparte la salida anterior a aplicar filtros. Se distinguen solicitudes de predicción o ajuste de faltantes, aciertos y ajustes efectivos por proceso. No se persisten modelos.

## Propuestas, poda y huellas

1. Recorrer la permutación NumPy `default_rng([semilla,corte])` de los índices desde cero, agrupando por primera aparición de cada estrato familia × frecuencia × modelo × nivel. Tomar dentro de cada estrato en orden inverso de aparición, descartando los identificadores ya propuestos. Sin repetición dentro de un corte.
2. En el lote inicial, tomar iterativamente el estrato con menos propuestas acumuladas y desempatar por orden de aparición. Hay 70 estratos. Un diagnóstico pequeño puede cubrir solo un subconjunto.
3. Tras cada lote íntegro, ordenar los resultados completos priorizando elegibles, mayor puntuación, menor complejidad y menor ordinal. Tomar hasta diez guías de firmas exactas y gruesas distintas, incluso si faltan elegibles. Los podados nunca guían. Recorrer el ciclo del JSON en cada nuevo lote. Cinco de diez toman por turno estratos de las guías, tres cubren los menos visitados, dos recorren consecutivamente los estratos desde el índice ⌊propuestas previas / 5⌋ módulo 70. Ante un estrato agotado o una guía ausente usar cobertura mínima. Las tandas breves usan el prefijo del ciclo.
4. Podar después del primer interior si en base o adverso falla la actividad mínima o el riesgo, condiciones necesarias. Se guardan los motivos y una ventana en vez de tres, sin puntuación. El resto recorre ambas cuentas en cada ventana. Ningún control ni resultado de exterior interviene en este procedimiento.
5. La firma exacta de actividad resume por ventana los fills base ordenados con activo, señal, entrada, cantidad firmada, precios efectivos y motivo y momento de salida. La gruesa resume conjuntos de activo, día de entrada UTC y lado. La huella del pronóstico conserva el vector completo por ventana. Las tres se comparan dentro del mismo corte y soporte. Un historial vacío también se registra. La firma gruesa solo diversifica guías. No acredita correlación, identidad fuera de esa muestra ni número de pruebas independientes.

## Contabilidad y decisión

La [cuenta](../quant_terminal/discovery/alpha/economy.py) usa el mismo libro y [verificador independiente](../quant_terminal/discovery/adaptive/audit.py) que ASD-03. Se distinguen la caída porcentual desde máximo, usada por el freno, y la máxima distancia monetaria pico–valle respecto del capital inicial, usada en el puntaje. Se observan apertura, pagos, salidas, lote de entradas y cierre. El tamaño presupuestado al entrar usa 10 pb de equity con distancia igual al mayor entre 100 pb y 1,5 ATR más 30 pb de fricción sobre el riesgo. En salida ATR, objetivo a dos distancias y prioridad a la pérdida ante doble toque, con precio conservador de la apertura posterior. Un salto puede exceder el riesgo presupuestado.

Se exigen los mínimos por ventana y agrupados del protocolo en ambos escenarios. Contar días UTC distintos por cierre, sumados solo en ventanas disjuntas. En base, dividir las tres mejores operaciones y el mejor día de cierre por la suma de importes netos individuales estrictamente positivos. Para el día también se suman solo esas ganancias. Aplicar el límite del 60 % a cada fracción en el conjunto de tres interiores y en cada exterior por separado. Denominador nulo implica indeterminación e impide elegir.

En pb sobre 10.000 USDT iniciales, B y A son las medias base y adversa, D la peor caída monetaria normalizada entre ambas y V la desviación poblacional de los tres retornos base. Puntuación = mínimo(B, A) − 0,25 D − 0,50 V − 0,10 K. K suma el número de variables de la familia, uno por Ridge o tres por árbol, uno por filtro de contexto, uno por lado restringido y uno por salida ATR cuando corresponda. Ejemplo de prueba con B=A=−10, referencia −2.000, D=10, V=0 y K=5. El resultado es −13 pb y gana efectivo. El mismo cálculo con B=A=100 da 97 pb, incluso si la referencia cambia de signo.

El [criterio final](protocolo-asd-04.md) se aplica al procedimiento conjunto. Efectivo no constituye candidatura. Se calculan controles exteriores prefijados de la señal elegida sin filtro de contexto y de la referencia de mecanismo de la tabla. Ambos conservan el lado, el umbral, los límites y la ejecución. Si el vector de pronósticos es idéntico al de otra de estas cuentas o la elegida se registra la referencia compartida. Para comparar con ASD-03 se añaden efectivo, log1 y pasiva con las convenciones anteriores. Los controles no entran en el puntaje.

Por exterior, remuestrear bloques móviles de días UTC continuos, inicios uniformes sin circularidad, última extracción truncada, semilla 300400 más corte desde cero. Usar los mismos índices para la cuenta conjunta de cinco activos y los controles. En cada una de las 399 réplicas tomar la media de cambios diarios de patrimonio divididos por el capital inicial, además de sus diferencias con cada control. Informar cuantiles 5 y 95. Longitud principal de cinco días, sensibilidad de dos, diez y veinte si son menores que el período. Estos intervalos descriptivos condicionales no estiman la tasa de error tras búsqueda. Véase la [calibración reducida](alpha-calibration.md).

El diagnóstico ilustrativo de fondeo distingue los márgenes al terminar el perfil de los mínimos hasta esa decisión, tanto demostrables como posibles. Una secuencia irresoluble queda indeterminada. Ni el fondeo ni los escenarios de demora, sin fricción o incertidumbre de marca de pago permiten reelegir.
