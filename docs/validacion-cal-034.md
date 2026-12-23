# CAL-034 · Piloto único del investigador

**Dictamen técnico completo. Evidencia científica inconclusa.** Se aplicó el [registro previo](protocolo-cal-034.md) de `9d1a0c0` al [código y lanzador](../qa/lab_calibration34.py) publicados en `788d36a`. El desarrollo repetible recorrió 18 paneles en 331,1 s. Después se abrió una sola vez la etapa de verificación con otros 18 paneles. Se conservaron aparte los [recibos y comparaciones](../results/discovery-0.34.0/calibration.json).

## Comparación de verificación

Los cinco escenarios fuertes tienen regla causal viable. Se muestra el recuento bruto entre esos cinco sorteos de distinta naturaleza. Las falsas detecciones se cuentan en las cinco nulas primarias. Cada celda por escenario tiene una observación. En ese caso los intervalos marginales exactos del 95 % son [0,025, 1] para un acierto y [0, 0,975] para un fallo. Los intervalos por escenario y los contrastes pareados están en el JSON. No se combinan estratos ni etapas para inferencia.

| Agenda por corte | Exactas | Equivalentes | Candidaturas | Falsas en nulas | Simulaciones interiores totales | Tiempo de búsqueda |
|---|---:|---:|---:|---:|---:|---:|
| 12 comunes, prefijo | 1/5 | 1/5 | 4/5 | 0/5 | 3.442 por brazo | incluido |
| 20 · 0.32.0 | 2/5 | 2/5 | 4/5 | 0/5 | 6.028 | 99,3 s |
| 20 · 0.33.0 | 2/5 | 2/5 | 5/5 | 0/5 | 6.018 | 96,0 s |
| 20 · 0.34.0 | 3/5 | 3/5 | 5/5 | 0/5 | 6.022 | 104,1 s |

Con doce propuestas solo se recuperó la señal bidireccional. Las ocho adicionales aportaron localización en 0.32, interacción en 0.33 y ambas en 0.34. La interacción conocida recibe cobertura deliberada. El resultado no demuestra generalización a mecanismos desconocidos. En Long y Short la agenda nueva eligió otra regla por ranking en dos de los tres cortes. En ambos casos hubo candidatura sin identidad ni equivalencia.

En los diagnósticos de 0.34 se recuperaron las señales redundante y bajo estrés. En decaimiento hubo equivalencia, con pérdida económica exterior en dos cortes. La señal débil perdió por neto en los tres. Hubo candidatura secuencial sin equivalencia. Oculta, polaridad cambiante y espuria quedaron sin candidatura. Estos cuatro últimos escenarios carecen de regla exacta en la gramática de corrección. Los registros privados conservan generación, poda, rango, activaciones, contrastes y resultados por corte.

## Integridad y límites

- Un proceso, un hilo numérico, 341,344 s de pared y 286,594 s de CPU. 3.240 cargos, sin faltantes, repeticiones ni consultas externas. Se verificaron los 56 eventos, las 18 huellas previas a la corrección, los detalles, sus recibos y el agregado, sin volver a simular el piloto.
- Huella conjunta de resultados `d9851851fff390a4a6eb2ce810c2fe23544ac738a8cb333dda2a65ffd2a30d15`. SHA-256 del JSON publicado `7d6827ec8ed04fcac391b406cada369fb2def24277ecad63c9f4f59c966ea128`. La prueba de regresión verifica los recibos sin consumir semillas.
- Sigue cerrada la evaluación reservada de 2.008 paneles artificiales. La proyección lineal del piloto es 10,6 horas, sujeta a carga y densidad de operaciones. Su inicio exige una decisión separada en el EXE. No se cambia el diseño por esta observación. Se comparan agendas en un motor común reducido. Permanecen pendientes la calibración de la decisión histórica completa y una validación económica independiente.
