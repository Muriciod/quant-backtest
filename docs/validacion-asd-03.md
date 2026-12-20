# Dictamen sintético de ASD-03

**20 de diciembre de 2026 UTC. Integridad técnica apta para inventariar las entradas sin etiquetas. Calibración inferencial inconclusa.** Las 18 trayectorias formales terminaron según el [registro previo](https://github.com/Muriciod/quant-backtest/commit/904f348797bddf26bc9f17c79f080faabae65c44). No hubo errores, sustituciones de semillas, compras ni originales de mercado en esta prueba. Sigue cerrada la confirmación. Este hito por sí solo no habilita el cálculo histórico.

## Qué se midió

Se ejecutaron el [diagnóstico](../results/discovery-0.29.0/diagnostic.json) de 63 días y la [calibración](../results/discovery-0.29.0/calibration.json) de 730 días ficticios con el [mismo planificador](../quant_terminal/discovery/adaptive/campaign.py), cinco instrumentos y tres cortes. Cada campaña formal generó 17.520 horas por activo, 240 propuestas por corte, sus controles, las podas, elecciones y evaluaciones posteriores. Hubo 622–682 identidades distintas por trayectoria. Una misma identidad puede reaparecer en otro corte. Cada corte tiene una cuenta nueva. Las conclusiones conciernen al procedimiento entero.

| Generador | Campañas candidatas / 2 | Con algún corte favorable / 2 | Cortes favorables / 6 | Efectivo / 6 | Frenos exteriores / 6 |
|---|---:|---:|---:|---:|---:|
| Ruido independiente | 0 | 0 | 0 | 1 | 0 |
| Factor común | 0 | 1 | 1 | 0 | 0 |
| Colas pesadas | 0 | 1 | 1 | 1 | 2 |
| Cambio de volatilidad | 0 | 2 | 2 | 0 | 1 |
| Escala dependiente | 0 | 2 | 3 | 1 | 0 |
| Onda positiva | 2 | 2 | 6 | 0 | 0 |
| Onda negativa | 2 | 2 | 6 | 0 | 0 |
| Onda solo en el primer instrumento | 2 | 2 | 6 | 0 | 0 |
| Onda débil frente a costos | 0 | 2 | 4 | 0 | 0 |

En las cinco nulas, **6 de 10** recorridos habrían parecido favorables si se hubiera escogido al menos un corte positivo a posteriori. Solo 7 de 30 cortes pasaron las reglas individuales y 0 de 10 campañas pasaron la decisión conjunta. En una campaña con escala dependiente el saldo medio positivo fue insuficiente. Las dos ondas débiles acabaron con pérdida pese a cuatro cortes favorables. El caso débil no garantiza una nula. Las señales intensas alternan subidas y bajas por construcción. En las dos parciales la suma de aportes netos del único instrumento con deriva fue positiva, por lo que se registraron cero candidaturas sin ese aporte. No permite asignar causalidad a los otros instrumentos.

Con dos repeticiones por escenario, Wilson con ajuste simultáneo Bonferroni del 95 % sobre nueve escenarios da **0 a 79,36 %** para 0/2 y **20,64 a 100 %** para 2/2. Error estándar Monte Carlo estabilizado de 26,35 puntos porcentuales en ambos extremos. No se agrupan las nulas como repeticiones intercambiables. Harían falta al menos 147 por escenario incluso si se observan cero errores para bajar el extremo superior al 5 %. No se acredita ese control, potencia del 80 %, cobertura del 90 % ni un efecto mínimo detectable. Las bandas de remuestreo por corte son descriptivas y no corrigen la selección. No se ajustó el protocolo a estos resultados.

## Medición de recursos y contabilidad

| Magnitud | Diagnóstico | Calibración formal |
|---|---:|---:|
| Trabajadores, un hilo numérico por proceso | 1 | 4 |
| Configuraciones por corte sumadas | 120 | 12.960 |
| Podadas | 9 | 5.175 |
| Ajustes | 325 | 24.232 |
| Predicciones | 204.475 | 55.032.445 |
| Simulaciones de cuenta | 744 | 58.140 |
| Cierres de validación interior base | 44.452 | 5.342.926 |
| CPU agregada en segundos | 23,594 | 7.960,016 |
| Duración monotónica en segundos | 27,140 | 2.233,016 |
| Pico residente observado en bytes | 364.199.936 | 1.824.403.456 |
| Archivos locales al cierre en bytes | 662.585 | 67.242.144 |

Entre las 08:46:56 y las 09:24:08 UTC, cada trabajador llevó una trayectoria a la vez. Por recorrido completo se midieron 217–1.006 s de pared, 199–973 s de CPU, 47–466 podas y 895–1.907 ajustes. Las fases de controles, interiores y exteriores consumieron en total 123,30, 7.645,16 y 62,06 s de CPU. El resto corresponde a la generación, arranque, coordinación y verificación. Muestreo de CPU y RAM por proceso, aproximadamente cada 250 ms. Los picos entre lecturas y el último intervalo de cierre pueden no quedar registrados. Los acumulados de ambas pruebas están dentro de los topes de 43.200 s CPU, 14.400 s de reloj y 2 GiB.

Las 12.960 evaluaciones interiores registraron motivos superpuestos. En 5.359 hubo cierres insuficientes, en 4.454 faltaron días, en 1.566 hubo concentración y en 673 hubo veto de riesgo. Se cuentan configuraciones por corte al menos una vez por motivo, sin sumar motivos para inferir descartes. Las podas solo aportan lo observado. Se conservaron gastos, financiación, dirección, concentración, caída y referencia por corte en el agregado. Los frenos se aplican antes de volver a entrar. Las señales de alta amplitud son pruebas artificiales de recuperación de señal, sin interpretación de rentabilidad de mercado.

El [ejecutor](../research/calibrate_0290.py) conservó diarios compactos con huellas y métricas. Una campaña nocturna también guarda operaciones y trayectorias para el informe y el replay, con otra carga de disco y comunicación. Esta medición permite dimensionar la prueba del ejecutable. No proyecta por sí sola la duración ni el espacio de la sesión del titular.

## Comprobación y alcance de la decisión

- El [verificador](../research/check_0290.py) examinó las semillas, receta y versiones, la cadena y cargas SQLite, orden de despachos, propuestas reconstruidas y huellas. Recontó por separado la regla de candidatura a partir de neto, referencia, riesgo, actividad, concentración y estrés. Releer los diarios no ajusta ni simula otra vez. Cada simulación se concilió con el [segundo cálculo contable](../quant_terminal/discovery/adaptive/audit.py).
- En otra prueba con ruido ficticio y semilla 12877 se interrumpió el coordinador con trabajo pendiente. Tras reconocer el tiempo, CPU e intentos perdidos, se reanudó, pausó, cerró y volvió a abrir el diario. Las 120 evaluaciones y sus controles coincidieron por clave con la repetición de un solo trabajador. Se eligieron efectivo, regla 5249 y efectivo, con pérdida media y sin candidatura. Se comprobó el cierre de procesos y la exportación. Esta prueba técnica no se sumó a la calibración.
- Se corrigió una carrera de lectura en Windows. SQLite puede retirar un archivo auxiliar durante la resolución de su ruta. La base y su carpeta se siguen validando y cada vecino se inspecciona sin seguir enlaces con una única consulta. Los enlaces duros y puntos de redirección siguen rechazados.
- La siguiente puerta exige comprobar la [receta](protocolo-asd-03.md), el manifiesto completo y las agregaciones técnicas sin etiquetas. La primaria y la réplica históricas requieren iniciación expresa por separado. Ninguna se ejecutó para este dictamen.
