# ASD-05 · Calibración registrada

Calendario demo de ASD-04, 63 días ficticios desde enero de 2000. Tres ventanas interiores de ocho días antes de cada exterior de ocho días. Solo 1 h y 4 h, dos lotes de 12 y 8 por corte, 60 ensayos por procedimiento. Cinco contratos en orden fijo. Los nueve primeros escenarios de la receta reproducen el generador sintético de ASD-04, desplazando cíclicamente la columna con señal parcial a semilla módulo cinco. Deriva pulsada de 40 pb/h durante 12 h cada 48 desde la hora 18. Ruido de 35 pb, componente común de varianza 0,6 salvo iid. Cinco nulas de innovación sin deriva o inferior a costos (iid, factor común, colas, heterocedasticidad dependiente y 0,25 pb/h en pulso). No inferir nulidad económica de la dependencia. Pago sintético alterno de un pb y marca separada. Positiva, negativa, localizada y cese tras el primer exterior. El oráculo usa solo la deriva conocida por construcción y horizonte cuatro horas.

Casos adicionales sobre el mismo ruido común. Pulsos alternos de ambos signos, pulso escaso cada cuatro ciclos, interacción entre dos estados binarios del reloj ficticio con dirección producto, duplicado de la señal positiva con confirmación redundante, amplitud que decae linealmente hasta cero, deriva pequeña de dos pb/h, financiación de estrés de 20 pb con menor volumen y discontinuidad adversa de marca y negociación para riesgo. Conservar aun si el oráculo falla. No son nuevos mercados reales.

Comparar en semillas emparejadas con la búsqueda adaptativa ASD-04 sin alterar sus restricciones, usando el mismo panel horario y presupuesto en los nueve casos comunes. La estimación incluye el cambio de ejecución. Diagnosticar en ASD-05 presencia entre propuestas, disponibilidad, filtros, poda, score, selección, efectivo, estabilidad, liquidación y fallo exterior. Contrastar sin especialista, sin composición, perfil simple y sin penalizaciones de score en los mismos interiores o en el laboratorio ficticio. La poda por riesgo no puede descartar un elegible. Comparar oráculo base y adverso sin incluirlo en selección.

Semilla de desarrollo 3050100. QA de evaluación congelada 3050200–3050201 por escenario, sin escoger resultados. Perfil específico voluntario de calibración larga de hasta 200 rondas desde 3051000, sin reutilizar para diseñar reglas. Cola sintética posterior independiente desde 3055000 hasta 200 rondas, solo casos completos y sin cambiar la elección. En cada ronda seguir el orden de receta. Una observación es una campaña de tres cortes. Informar k/n e intervalo exacto Clopper–Pearson bilateral 95 % por escenario y límite superior unilateral 95 % en nulas. Sin declaración conjunta. Metas orientativas de 80 % de sensibilidad y límite superior de 5 % por nula. Dos semillas, subconjuntos, calendarios reducidos y 60 ensayos no acreditan esos objetivos para la primaria. La calibración queda reducida e inconclusa incluso si se cumple la meta puntual.

## Lectura del diagnóstico técnico

En cada escenario se conserva la misma realización de precios para los 60 ensayos de cada procedimiento, incluidas las diferencias de purga y riesgo entre versiones. En los nueve comunes se usa la decisión adaptativa final de ASD-04 con su propio motor. El oráculo de ASD-05 multiplica los cuatro factores programados desde i+2, exige más de 15 pb brutos en valor absoluto y usa la cuenta de control de 1 h, perfil flat1 y vencimiento a cuatro barras. Se cuenta como favorable solo si los seis netos de sus tres cortes en base y adverso son estrictamente positivos. No se le aplica la selección de candidatos.

Las ablaciones de selección comparten las propuestas interiores, sin reasignar el presupuesto a variantes que quedaron fuera. El brazo generalista restringe a los cinco activos, el simple a EMA, RSI, VWAP o Donchian sin combinación, contexto, disparador extra ni ajuste, y el de margen al perfil flat1. El brazo sin penalizaciones ordena por el mínimo de medias con los demás filtros. Cada brazo elige o permanece en efectivo antes de cualquier resultado exterior. Las diferencias incluyen el cambio en la cantidad de opciones elegibles. No aíslan causalmente un indicador.

En la señal parcial, los contadores de propuestas, filtros y rechazos describen exclusivamente reglas dirigidas al activo con deriva. Una regla puede fallar por varios motivos. La política completa incluye también generalistas. Los filtros cuentan instantes por activo y las pérdidas por poda se comprueban completando en ficticio los interiores podados del activo objetivo. La columna de liquidaciones exteriores suma posiciones en base y adverso, que pueden corresponder a la misma señal. Las interiores quedan separadas. Los porcentajes de efectivo tienen denominador de tres decisiones por campaña.

## Evaluación reducida del 21 de diciembre de 2026

[Registro de las 34 campañas](../results/discovery-0.31.0/calibration.json), SHA-256 `90019b95d4d1271539edff1b70f41ae707178c6fa94ae5e7048948a2567b2bda`. Un trabajador de un hilo, 181,843 s de pared y 178,531 s de CPU. La reproducción técnica usa `python -m qa.multi_calibration ARCHIVO_NUEVO`. El archivo registra versiones, semillas, firmas, opciones elegidas, agregados y casos adversos. Para verificar los recuentos sin repetir el experimento, ejecutar `python -m pytest tests/test_multi_calibration.py`.

| Escenario | ASD-05 | ASD-04 | Oráculo favorable | Cortes ASD-05 en efectivo |
|---|---:|---:|---:|---:|
| IID | 0/2 | 0/2 | 0/2 | 6/6 |
| Factor común | 0/2 | 0/2 | 0/2 | 6/6 |
| Colas pesadas | 0/2 | 0/2 | 0/2 | 6/6 |
| Dependencia | 0/2 | 0/2 | 0/2 | 6/6 |
| Deriva inferior a costos | 0/2 | 0/2 | 0/2 | 6/6 |
| Long fuerte | 0/2 | 2/2 | 2/2 | 1/6 |
| Short fuerte | 0/2 | 2/2 | 2/2 | 1/6 |
| Localizada | 0/2 | 0/2 | 2/2 | 6/6 |
| Cese de señal | 0/2 | 0/2 | 0/2 | 1/6 |
| Ambos sentidos | 0/2 | — | 2/2 | 6/6 |
| Régimen escaso | 0/2 | — | 2/2 | 6/6 |
| Interacción | 0/2 | — | 2/2 | 3/6 |
| Redundancia | 0/2 | — | 2/2 | 1/6 |
| Degradación | 0/2 | — | 0/2 | 5/6 |
| Magnitud pequeña | 0/2 | — | 0/2 | 6/6 |
| Estrés de financiación y volumen | 1/2 | — | 2/2 | 1/6 |
| Salto | 0/2 | — | 0/2 | 4/6 |

No se observó mejora localizada. Los dos oráculos pasaron los seis controles económicos cada uno. De 24 propuestas dirigidas al activo con señal, ninguna se podó y ninguna fue elegible. Fallaron 23 por score, 15 por estrés y 12 por actividad, entre otros motivos superpuestos. La política quedó en efectivo en 6/6 cortes frente a 3/6 del comparador. También se perdieron detecciones Long y Short fuertes. No corresponde relajar retrospectivamente los filtros.

Los brazos generalista, simple y flat1 no produjeron candidaturas. El brazo sin penalizaciones produjo una de dos en ambos sentidos, interacción y estrés, por separado. No interviene en la selección primaria. Ninguna elección exterior registró liquidaciones. Los casos de liquidación forzada se comprueban por separado con precios ficticios en `tests/test_multi_margin.py`.

El intervalo bilateral exacto del 95 % por escenario es 0–84,19 % para 0/2, 1,26–98,74 % para 1/2 y 15,81–100 % para 2/2. Cada nula arrojó 0/2 con cota superior unilateral de 77,64 %. No se acreditan ni la potencia del 80 % ni el límite del 5 %. Solo se rotaron dos de los cinco activos objetivo en esta evaluación. Sigue pendiente la calibración voluntaria más larga y sigue sin calibrarse la búsqueda histórica completa.
