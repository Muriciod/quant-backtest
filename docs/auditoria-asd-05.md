# ASD-05 · Auditoría de la primaria de 0.31.0

**Resultado desfavorable, sin candidatura.** La política perdió en las tres cuentas de 2022, incluso en los tres controles sin fricciones. Es una descripción de elecciones ya congeladas en una muestra reutilizada. No se abrieron precios, originales ni retornos exteriores de descartes. El análisis de los no elegidos se limita a sus campos de configuración, puntuación de ranking de los elegibles, huellas y contadores interiores.

[Datos agregados y denominadores](../results/discovery-0.32.0/audit.json) · [Lector](../quant_terminal/discovery/diagnosis/audit.py) · [Regresiones](../tests/test_cal_audit.py) · [Protocolo original](protocolo-asd-05.md)

## Identidad y controles

El 21/12/2026 se hallaron ambos archivos en el subdirectorio privado `discovery/multi`. `alpha` pertenece a ASD-04. El lector usa `mode=ro`, transacción explícita, esquema no confiable, consulta exclusiva de lectura, comprobación de integridad SQLite y un cursor secuencial. Verifica secuencias, hash encadenado y contenido comprimido de cada evento con tope de 32 MiB por carga. Contrasta despachos, propuestas, orden, elecciones y cierre. Del ZIP solo acepta los once nombres esperados sin extraer archivos. Contrasta las diez sumas, receta, gramática, margen, huellas del panel, manifiesto, resumen de ensayos, tres listas de cierres e igualdad del informe final. La comprobación detecta inconsistencias, sin autenticar al autor. Pruebas de alteración, esquema, truncamiento y cadena ajena bloquean el dictamen.

| Objeto | SHA-256 |
|---|---|
| Diario físico de 397.938.688 bytes, idéntico antes y después | `cd0d942ffe1cde8f09c3b5d0278a4c4843047bfee8a0fdae4386f9e991d9b228` |
| ZIP compacto de 6.732.488 bytes | `706e336de9a1d15499f954ee468d683a556e5ba39ef7ba560f2b4e04f088d7a0` |
| Huella del resultado, coincidente con evento final e informe | `890f5566428cd2b7491389a4839b30537893ab8157d2e5b4c4a1a66548cc6919` |
| Resumen público de la auditoría | `3fe58aadda73e9f78cffb1c9f442ea081011512fe3499d14af2cf16b29a61cf2` |

Los 214.654 eventos terminan en `completed`. La huella de resultado resume propuestas, elecciones y trabajos finalizados. La cadena de eventos también protege el suplemento. Se congelaron las tres elecciones a las 12:22:56 UTC. El tercer exterior terminó a las 12:22:58, unos 46 minutos después de la creación a las 11:36:37. La última campaña ficticia terminó a las 17:48:36. Cierre a las 17:48:57. **Los 22.345,62 s activos incluyen el suplemento**. No usar 6 h 12 min como costo de buscar 101.100 reglas. La auditoría completa tomó 29,58 s y 109,4 MiB de máximo del proceso en esta PC.

## Selecciones y contabilidad

| Elección | Regla, contexto y salida | Modelo y margen | Interior base | L/S interior | Exterior base | Sin costos | L/S exterior | Máx. nominal/patrimonio |
|---|---|---|---:|---:|---:|---:|---:|---:|
| i0-40369 | Barrido, volátil, tiempo | boost flat2 | +1,2057 % | 52/0 | −2,4696 % | −1,9688 % | 68/0 | 0,238× |
| i1-17133 | Reversión, volátil, tight | boost cross5 | +1,5345 % | 44/0 | −8,1955 % | −7,7956 % | 52/0 | 0,355× |
| i2-11461 | BOS, retesteo, tiempo | rule iso5 | +1,6921 % | 46/41 | −2,5159 % | −1,6343 % | 41/42 | 0,465× |

Los tres son generalistas de 4 h, ambos lados, sin rama extra ni confirmación explícita. El segundo corte tiene 34 stops, 1 objetivo, 14 vencimientos y 3 cierres de riesgo. Hubo una ambigüedad intravela. El tercero registra una liquidación de ETH. La primera cuenta tuvo 68 vencimientos. Exposición sumada por posición en horas, 1.632, 448 y 1.952. Los contratos simultáneos cuentan por separado.

De los 203 cierres base, 161 fueron Long y 42 Short. Hubo 79 positivos y 124 negativos. Para cada cantidad firmada q y precios de referencia A, B se calculó el bruto q(B−A). Se reprodujeron los fills con un pb de medio spread y otro de deslizamiento por lado. Neto = q(salida ejecutada − entrada ejecutada) + suma de −q × marca × tasa − comisiones sobre ambos nominales ejecutados − penalidad sobre salida liquidada. Cada uno de los 499 pagos debe caer en (entrada, salida]. Los costos implícitos en los fills se muestran una vez. La marca de financiación puede ser aproximada según el contrato de datos.

| Suma en USDT | Bruto | Comisiones | Spread | Deslizamiento | Funding | Liquidación | Neto |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tres cuentas | −1.137,972146 | 126,601350 | 25,320247 | 25,320247 | −0,462438 | 2,419978 | −1.318,096407 |

`Decimal` con 48 cifras frente a las 34 del motor. Error máximo absoluto 1,245 × 10⁻³⁰ USDT al verificar movimientos y cuentas, tolerancia 10⁻¹⁶ USDT del contrato. Deja holgura para la acumulación de redondeos en miles de productos y sumas y queda muy por debajo de un centavo. La media de los tres netos divididos cada uno por 10.000 es **−4,39365 %**. Media adversa −4,69504 %. No se reinvierte ni se suman tasas. No hay evidencia de doble costo ni de que los costos por sí solos expliquen las pérdidas.

## Reconstrucción de puntuación

Un pb equivale a 1 USDT sobre el capital inicial. Se recalculó cada término desde las tres ventanas interiores. Piso = menor de las medias base y adversa. Descuento de 0,25 por pb de peor caída absoluta sobre capital inicial en ambos escenarios, 0,50 por pb de desviación poblacional de los tres retornos base y 0,10 pb por unidad de complejidad. Suma en pb, descendente, luego complejidad y ordinal ascendentes. Solo compiten elegibles, en su ausencia queda efectivo.

| Corte | Piso | Caída | Dispersión | Complejidad | Total | Días con cierre |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 108,1689 | −28,2477 | −10,3256 | −2,6 | 66,9955 | 30 |
| 2 | 131,1479 | −43,8122 | −9,5171 | −2,7 | 75,1186 | 17 |
| 3 | 148,2746 | −30,2905 | −18,7124 | −0,2 | 99,0717 | 46 |

Los máximos reconstruidos coinciden. Las cuentas sin cierres tienen neto cero, contribuyen a media y dispersión y no suman días. Una ventana sin ganancias tiene concentración indefinida y se omite al promediar ese término. Si todas son indefinidas se rechaza. El límite de caída usa el pico, la penalidad usa capital inicial. Son unidades distintas por diseño.

## Qué favoreció el embudo

190.495 propuestas brutas, 89.395 colisiones, 101.100 ensayos por par configuración y corte, 101.037 configuraciones distintas entre cortes, 6.965 podas y 775 elegibles. Las 31.581 firmas incluyen una única firma de 42.714 ensayos sin cierres en ningún escenario. Los 58.386 ensayos activos produjeron 31.580 firmas. Entre los elegibles quedaron solo 128, con hasta 79 representantes de una trayectoria. En [margin.Book.close](../quant_terminal/discovery/multi/margin.py) la firma resume activo, horas de entrada y salida, cantidad, fills, neto y motivo en orden de cierre. [search.internal](../quant_terminal/discovery/multi/search.py) agrega las firmas de las ventanas y escenarios. Una coincidencia no demuestra igualdad de señales, órdenes vetadas, garantías o trayectoria intravela. En la calibración antigua la firma se forma a partir de métricas. El ranking no deduplica comportamientos y los diez padres pueden repetirse. Se preserva esa referencia.

| Cohorte | Ensayos | Elegibles | Por 100 ensayos | Por 10.000 oportunidades | Por 1.000 días |
|---|---:|---:|---:|---:|---:|
| 15 min | 32.869 | 65 | 0,198 | 0,095 | 0,086 |
| 1 h | 32.004 | 10 | 0,031 | 0,047 | 0,020 |
| 4 h | 36.227 | 700 | 1,932 | 17,025 | 4,722 |
| General | 18.621 | 666 | 3,577 | 1,749 | 2,259 |
| Especialista según rama principal | 82.479 | 109 | 0,132 | 0,197 | 0,098 |
| Solo especialista | 42.297 | 81 | 0,192 | 0,475 | 0,443 |
| Especialista con segunda rama general | 40.182 | 28 | 0,070 | 0,073 | 0,030 |
| Cero confirmaciones | 25.730 | 461 | 1,792 | 1,015 | 1,032 |
| Una | 25.556 | 173 | 0,677 | 0,736 | 0,474 |
| Dos | 24.980 | 100 | 0,400 | 0,680 | 0,317 |
| Tres | 24.834 | 41 | 0,165 | 0,422 | 0,147 |
| pair | 48.427 | 155 | 0,320 | 0,281 | 0,137 |
| single | 52.673 | 620 | 1,177 | 1,623 | 2,259 |

Oportunidades = instantes por activo admitidos tras lado, contexto, confirmaciones y modelo, antes del umbral en pb y con unión de ramas. Días = suma de días UTC con cierre por ensayo y ventana base, incluyendo repeticiones entre estrategias. Los denominadores son exposiciones al filtro, sin independencia entre observaciones. Se incluyen ventanas calculadas hasta la poda. No se guardó tiempo en posición de todos los ensayos. Falta esa normalización histórica y no se reconstruye retrospectivamente. Las cohortes se superponen. Hubo 75.370 ensayos con confirmación. VWAP con confirmación RSI obtuvo 1/2.226. El contexto, trigger, modelo y rama adicional no son confirmaciones.

Las tasas por ensayo descartan que la sola cantidad propuesta explique las diferencias. La cuenta conjunta permite llegar a 15 cierres y seis días combinando símbolos. El 1 % se calcula sobre oportunidades, con mínimo 15 y redondeo superior. Una señal filtrada puede no alcanzar ese mínimo. La subhora exige 21 pb estimados frente a 15 y tiene fricciones mayores. El costo explícito de una confirmación es solo 0,1 pb. Los horarios cambian también horizonte, calendario efectivo, purga en barras, liquidez y frecuencia de rotación. El solapamiento de observaciones, la adaptación y las firmas repetidas impiden asignar un efecto causal por esta tabla.

| Motivo | Primero en el orden del protocolo | Incluido en algún lugar |
|---|---:|---:|
| Riesgo | 8.806 | 8.806 |
| Actividad | 59.822 | 59.950 |
| Días | 4 | 54.556 |
| Concentración | 9.282 | 69.321 |
| Neto | 18.656 | 80.056 |
| Estrés | 1.665 | 83.242 |
| Consistencia | 54 | 83.649 |
| Score | 2.036 | 90.961 |

## Los primeros 120 Long

En i0 las 556 activaciones exteriores pasaron a 241 por contexto y a 107 por modelo. Superaron el umbral 107. Se vetaron 37 posiciones ocupadas y 2 por riesgo conjunto. En i1 hubo 484, 228, 105 y 72 respectivamente, con 18 ocupadas y 2 por riesgo. Los 68 y 52 cierres resultantes son Long, igual que los 52 y 44 interiores. Ninguno de los 203 cierres contradice el signo del residual guardado. Se desconoce la dirección de las señales vetadas.

En 9.174 ensayos interiores boost con ambos lados hubo 2.904 con algún Short. Al excluir la segunda rama, 191 de 5.091 tuvieron algún Short y hubo 23.750 Long frente a 600 Short. Al emparejar además corte, frecuencia y horizonte con la primera elección, las 682 variantes produjeron 9.477 cierres Long y cero Short. Para la segunda hubo 771 variantes, 6.270 Long y un Short. El sesgo descriptivo precede a la selección exterior y se concentra en pronósticos compartidos. No demuestra una inversión de signo ni permite distinguir por completo previsión, setup y veto.

La [regresión](../quant_terminal/discovery/adaptive/search.py) usa retorno simple firmado de aperturas i+2 a i+2+h en pb. No hay clases ni probabilidades. [El compositor](../quant_terminal/discovery/multi/composer.py) multiplica por el lado para medir alineación, exige magnitud neta suficiente y devuelve el residual con el signo original. Las claves de caché incluyen reloj, horizonte, estimador y extremos de ventana dentro de cada panel. El ajuste es común a cinco símbolos, antes de aplicar filtros. No se introducen cuotas ni se favorece a un lado.

## Qué midieron las 3.400 campañas anexas

Cada fila tiene 200 campañas, 600 cortes y 12.000 ensayos. El denominador de candidaturas y oráculo es 200. Efectivo cuenta cortes. Las mutaciones cuentan intentos, incluidas las colisiones. Se deducen de los ordinales impares del segundo lote y de la existencia necesaria de al menos un padre con score. El único duplicado posible en el primero es EMA en ordinal 6, por lo que el primer impar mutante es siempre 13. Ningún corte superó 23 propuestas. La actividad adaptativa está demostrada, pero nunca se alcanzan las variantes fijas de margen 28–37, el giro de reloj desde 448 ni la escala de 33.700 ensayos por corte.

| Caso | Brutas | Mutaciones | Tres ventanas | Elegibles | Efectivo | Candidaturas | Oráculo |
|---|---:|---:|---:|---:|---:|---:|---:|
| iid | 12.260 | 2.435 | 11.522 | 0 | 600 | 0 | 0 |
| common | 12.261 | 2.435 | 11.497 | 1 | 599 | 0 | 0 |
| tails | 12.258 | 2.433 | 11.530 | 1 | 599 | 0 | 0 |
| dependence | 12.261 | 2.435 | 11.489 | 0 | 600 | 0 | 0 |
| friction | 12.262 | 2.436 | 11.468 | 0 | 600 | 0 | 0 |
| positive | 12.231 | 2.427 | 11.800 | 1.614 | 36 | 7 | 200 |
| negative | 12.228 | 2.430 | 11.807 | 1.678 | 29 | 7 | 200 |
| partial | 12.252 | 2.433 | 2.012* | 143* | 444 | 1 | 200 |
| break | 12.239 | 2.434 | 11.809 | 1.215 | 122 | 0 | 0 |
| both | 12.245 | 2.431 | 11.813 | 270 | 385 | 3 | 200 |
| rare | 12.262 | 2.436 | 11.653 | 24 | 578 | 0 | 199 |
| interaction | 12.239 | 2.431 | 11.830 | 449 | 309 | 10 | 200 |
| redundant | 12.235 | 2.428 | 11.799 | 1.614 | 34 | 5 | 200 |
| decay | 12.258 | 2.436 | 11.633 | 182 | 468 | 0 | 22 |
| small | 12.262 | 2.436 | 11.479 | 1 | 599 | 0 | 0 |
| stress | 12.247 | 2.431 | 12.000 | 904 | 127 | 1 | 200 |
| gap | 12.124 | 2.412 | 9.536 | 140 | 504 | 0 | 0 |

\* En partial el diario solo cuenta podas y elegibilidad de propuestas dirigidas al activo objetivo. Fueron 2.012 de 12.000 y ninguna se podó. Los demás ensayos completos no se pueden identificar a partir del agregado. En total hay **204.000 ensayos, 208.124 propuestas y 41.339 intentos adaptativos**, con cinco anclas especialistas por corte. El selector no tuvo 60 oportunidades por corte, tuvo 20 (12 iniciales y 8 posteriores).

[El oráculo](../quant_terminal/discovery/multi/calibration.py) conoce el programa futuro de deriva en cuatro horas desde i+2, descuenta 15 pb y usa el margen flat1, purga, cuenta y fricciones de la ejecución. Seis netos positivos bastan. No se le piden ranking, actividad, concentración ni las demás puertas completas de la candidatura. El factor de reloj de los pulsos, paridad de ciclos e identidad del activo afectado no se suministran como tales a la gramática. La base de marca senoidal ofrece un correlato de fase y los movimientos pueden revelar persistencia. La equivalencia exacta de esos pulsos no está demostrada. Rare tiene escaso soporte. Break y decay pierden vigencia. Small y friction están bajo presión de costos. Gap introduce saltos adversos. Los cinco controles sin deriva aprovechable por el oráculo no prueban nulidad económica universal. No usar ninguna fila como potencia certificada. CAL-032 separa esos obstáculos.
