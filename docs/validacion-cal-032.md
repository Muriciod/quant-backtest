# CAL-032 · Comparación estadística y decisión

**Desfavorable para otra exploración.** La variante recuperó más señales en el piloto reducido. Retrocedió en las dos tendencias y falló todas las interacciones. Long e interacción incumplen el umbral registrado incluso al considerar la incertidumbre simultánea. No se acreditó mejora relativa ni aptitud. La noche queda disponible para medir el tamaño de los efectos en otra muestra fija. Ningún resultado de esta versión habilita una campaña histórica, la fase C, el agente o trading.

## Identidad y cierre

- [Protocolo previo](protocolo-cal-032.md) y [receta](../quant_terminal/discovery/diagnosis/recipe.json) publicados en `c39a0b3557bb516ab2f8ade132419c56e21c2179`. [Lanzador](../qa/cal_pilot.py) en `99d3cda2021d381764d95e0cb5e5ac8e9d4ab6d0`. El lanzamiento comprobó la ascendencia y la igualdad del árbol limpio, HEAD y main remoto. La referencia y la variante se congelaron antes de esta apertura.
- Una ejecución del 21 de diciembre de 2026 UTC. 354/354 pares cerrados. Se confirmó por par la igualdad de panel y calendario, seis elecciones selladas antes de los exteriores, propuesta de cada lote, huella de sus filas y resultado. El [publicador](../qa/cal_publication.py) solo lee el registro ya cerrado. La huella científica es `1b0a7b6d194caf0c83f35770b170340a8db8752da5eb48a2d2768c255ba0fb40`. No incluye la telemetría. SHA-256 físico del diario `0b23266fb323c746164560b61569d10a35f1fe254ff152450d513a6653c25ce7`.
- [Decisiones y recibos por par](../results/discovery-0.32.0/pilot.json) y [primer ejemplo por escenario](../results/discovery-0.32.0/examples.json). Cada observación es un par de campañas de tres cortes. 34 por escenario primario, dos por diagnóstico. Las filas de cortes que siguen localizan pérdidas y no aumentan el tamaño muestral. No se mezclan con ASD-05, desarrollo, verificación o los futuros pares nocturnos.
- Cada brazo recibió 60 **ensayos** por campaña, 12 + 8 en cada corte. Igual presupuesto de evaluaciones y límites de propuestas brutas. Las colisiones generan cantidades brutas distintas. Tres ventanas interiores y una exterior por corte, sin resultados exteriores para reordenar o eliminar reglas. Solo la búsqueda autónoma produce aciertos.

## Resultado principal

| Grupo de 170 campañas por versión | 0.31.0 e IC 95 % | 0.32.0 e IC 95 % | Solo 0.32 / solo 0.31 / empate | Diferencia en pp e IC 95 % |
|---|---|---|---|---|
| Recuperación autónoma fuerte | 59/170 · 34,71 % [26,21 a 47,58] | 105/170 · 61,76 % [45,38 a 74,77] | 65 / 19 / 86 | +27,06 [−2,87 a +48,38] |
| Falsa candidatura en nulos | 0/170 · 0 % [0 a 14,43] | 0/170 · 0 % [0 a 14,43] | 0 / 0 / 170 | 0 [−16,16 a +16,16] |

Los agregados pesan igual los cinco escenarios. Los intervalos son los conservadores estratificados de la [decisión registrada](../quant_terminal/discovery/diagnosis/statistics.py), no los de una única binomial de 170 observaciones intercambiables. Para cada estrato, los intervalos descriptivos de tasas son exactos bilaterales al 95 %. Los de diferencias restan intervalos del 97,5 % de ganancias y pérdidas discordantes. Los límites siguientes para decidir son unilaterales con α = 0,05 / 80, compartido entre piloto y noche. La ausencia de diferencia acreditada no demuestra equivalencia.

| Control | 0.31 aciertos / 34 · IC 95 % | 0.32 aciertos / 34 · IC 95 % | Ganancias / pérdidas | Cambio en pp · IC 95 % | Límites simultáneos 0.32 en % |
|---|---|---|---:|---|---|
| Long | 29 · 68,94 a 95,05 | 17 · 32,43 a 67,57 | 1 / 13 | −35,29 · −58,75 a −2,99 | 23,30 a 76,70 |
| Short | 30 · 72,55 a 96,70 | 27 · 62,10 a 91,30 | 3 / 6 | −8,82 · −35,51 a +20,14 | 51,04 a 95,57 |
| Ambos sentidos | 0 · 0 a 10,28 | 34 · 89,72 a 100 | 34 / 0 | +100 · +75,82 a +100 | 80,49 a 100 |
| Localizada | 0 · 0 a 10,28 | 27 · 62,10 a 91,30 | 27 / 0 | +79,41 · +47,58 a +92,42 | 51,04 a 95,57 |
| Interacción | 0 · 0 a 10,28 | 0 · 0 a 10,28 | 0 / 0 | 0 · −12,09 a +12,09 | 0 a 19,51 |
| Cada nulo por separado, falsos | 0 · 0 a 10,28 | 0 · 0 a 10,28 | 0 / 0 | 0 · −12,09 a +12,09 | 0 a 19,51 |

Los cinco nulos son ruido independiente, dependencia temporal y transversal, colas pesadas, volatilidad cambiante y fricciones. Cada fila individual da 0/34 en ambos brazos y efectivo en 102/102 cortes. El oráculo sin deriva tampoco supera sus controles en ninguno. No hay regla causal ni inserción aplicable. El límite superior por nulo excede el 5 %, aun con cero falsos. También supera el margen de no deterioro de 5 pp. En Long, la pérdida exclusiva observada es 13/34 y su límite superior es 66,70 %. El límite inferior conjunto de mejora pareada fue **−7,76 pp**. La regla causal aislada alcanzó 34/34 en cada positivo, inferior simultáneo 80,49 %. Solo el flujo bidireccional autónomo acredita 80 %. Los superiores de Long e interacción están por debajo del 80 %. Short y localizada no alcanzan precisión para decidir ese umbral.

## Mecanismo y localización de pérdidas

| Positivo | Oráculo / causal | Genéricas 0.31 / 0.32 | Mecanismo 0.31 / 0.32 | Inserción con éxito 0.31 / 0.32 | Efectivo 0.31 / 0.32 en 102 cortes |
|---|---:|---:|---:|---:|---:|
| Long | 34 / 34 | 34 / 34 | 29 / 17 | 29 / 17 | 0 / 0 |
| Short | 34 / 34 | 34 / 34 | 30 / 27 | 30 / 27 | 0 / 0 |
| Ambos sentidos | 34 / 34 | 2 / 34 | 0 / 34 | 34 / 34 | 52 / 0 |
| Localizada | 34 / 34 | 0 / 27 | 0 / 27 | 34 / 34 | 96 / 18 |
| Interacción | 34 / 34 | 0 / 0 | 0 / 0 | 34 / 34 | 96 / 56 |

Salvo efectivo, cada cifra es sobre 34 campañas. Hubo 70 y 129 candidaturas genéricas sobre 170. Coincidir con el mecanismo y pasar los controles económicos coincidieron en los cinco positivos. La definición exige la misma cláusula salvo salida, perfil y complejidad derivada en los tres cortes. Una familia distinta capaz de aprovechar una tendencia queda fuera de esa definición estricta. La regla insertada usa el selector sin etiqueta ni prioridad y nunca suma a la tasa autónoma.

| Escenario | 0.31 propuesta → elegible → elegida → pasa el corte | 0.32 propuesta → elegible → elegida → pasa el corte |
|---|---|---|
| Long | 102 → 102 → 97 → 97 | 102 → 102 → 75 → 75 |
| Short | 102 → 102 → 98 → 98 | 102 → 102 → 93 → 93 |
| Ambos sentidos | 0 → 0 → 0 → 0 | 102 → 102 → 102 → 102 |
| Localizada | 0 → 0 → 0 → 0 | 81 → 81 → 81 → 81 |
| Interacción | 0 → 0 → 0 → 0 | 0 → 0 → 0 → 0 |

Se cuenta una presencia por corte sobre 102. En Long, la variante eligió el mecanismo en 75/102 cortes elegibles. Ante las 27 pérdidas en el ranking ganó Donchian 19 veces, FVG cinco y expansión tres. En Short fueron siete, una y una. El puntaje fue mayor en todos esos casos. No hay pérdida por desempate o veto posterior. Se conserva la regresión y el score. El problema para identificar la EMA exacta también refleja que varias reglas explotan una deriva constante. Esto limita la interpretación económica de un fallo de identificación.

En *both*, 0.31 tuvo cero propuestas equivalentes y dos candidaturas genéricas, mientras que 0.32 propuso y eligió la regla en 102/102 cortes. En localizada, los 21 fallos de cobertura correspondieron a padres de expansión (15) y reversión (6). En interacción, los 102 mejores padres activos del primer lote fueron FVG (36), Donchian (29), expansión (29) y reversión (8). La especialización del mejor padre nunca exploró el filtro de volumen del flujo. La parte ordinaria tampoco generó la combinación objetivo. Al insertarla pasó en 34/34. Un problema de cobertura persiste aunque la gramática pueda expresarla. No se cambió el generador tras ver los resultados.

Para reproducir estos recuentos desde el ZIP completo, agrupar `controles.jsonl` por el escenario de `pares.csv`. En cada motor y corte, contar `loss` y la familia de `choice.rule` en pérdidas de ranking. Comparar el score ganador con el mayor score elegible de la cláusula buscada. Para cobertura, aplicar [parents](../quant_terminal/discovery/diagnosis/engine.py) a las primeras doce filas de `trials` y contar la familia del primer padre. Ningún paso vuelve a valorar un mercado.

## Diagnósticos sin requisito de potencia

Dos campañas por fila. El guion indica prueba no aplicable. No se extraen conclusiones inferenciales de dos observaciones.

| Caso | Oráculo | Causal viable | Inyección 0.31 / 0.32 | Genéricas 0.31 / 0.32 | Recuperación 0.31 / 0.32 | Hallazgo en 0.32 |
|---|---:|---:|---:|---:|---:|---|
| Escasa | 2 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | Seis cortes con descarte por actividad |
| Débil | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | Seis descartes por neto |
| Caduca | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | Dos elecciones completas de mecanismo, cuatro de seis exteriores fallaron por neto |
| Hueco | 1 | 2 | 2 / 1 | 0 / 2 | 0 / 1 | Una pérdida en ranking |
| Estrés | 2 | 2 | 2 / 2 | 0 / 2 | 0 / 2 | Seis cortes superados |
| Oculta | 2 | — | — | 0 / 0 | — | El oráculo dispone del signo oculto |
| Redundante | 2 | 2 | 2 / 2 | 0 / 2 | 0 / 2 | Seis cortes superados sin necesitar el filtro adicional |

El oráculo exige seis netos de ventana positivos, incluida cada ventana adversa. La candidatura usa la media adversa y otras condiciones. Por eso un hueco puede afectar de manera distinta a ambos controles. El oráculo no es un límite superior matemático de toda estrategia.

## Coste y fidelidad

| Medida | 0.31 | 0.32 |
|---|---:|---:|
| Propuestas brutas, incluidas colisiones | 21.645 | 21.271 |
| Ensayos registrados | 21.240 | 21.240 |
| Podados / sin cierres / elegibles | 611 / 8.461 / 1.521 | 2.197 / 4.708 / 3.224 |
| Simulaciones interiores base y adversa | 125.400 | 119.794 |
| Suma de firmas activas distintas por corte | 12.274 | 15.940 |
| CPU de búsqueda en segundos | 733,94 | 936,30 |
| Ensayos por segundo de CPU de búsqueda | 28,94 | 22,69 |

El conjunto consumió 1.328,01 s activos, 1.999,36 s de CPU y un máximo de 616,95 MiB. Se registraron 42.480 despachos sin reintentos en 12.296 eventos y 30.846.976 bytes de diario. La variante usó 27,57 % más CPU de búsqueda. Igual presupuesto de ensayos no garantiza igual tiempo. La [medición de desarrollo a tiempo igual y con traza desactivada](diagnostico-cal-032.md) aisló ambos efectos. El piloto no se repite con otro tope.

El piloto reducido se limita a 63 días de 1 h y 4 h. El ensayo de desarrollo de 730 días llegó a 1.500 ensayos por motor con 15 min, 1 h y 4 h en un panel. La reserva nocturna aún intacta contiene 2.014 pares reducidos y tres tamaños en un mismo panel de 730 días. Puede mejorar la precisión o revelar otras regresiones. No modifica el piloto. Quedan 2.000 pares de referencia a escala completa y la noche incluye como máximo uno. Al costo previo de 6.684 s CPU por par serían unas 3.713 horas de CPU, unos 77 días ideales con dos trabajadores sin interrupciones, sin contar gastos adicionales. No hay autorización ni automatización para ese programa.
