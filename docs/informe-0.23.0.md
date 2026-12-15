# Quant Backtest 0.23.0 · Auditoría del programa y calibración estadística

## Resumen ejecutivo

**Corresponde pausar la búsqueda de nuevas ventajas sobre las muestras ya examinadas.** No hay una candidata confirmatoria ni una propuesta con mecanismo independiente, economía plausible, potencia calibrada y reserva disponible que justifique hoy otro backtest. La decisión se refiere al programa actual. No determina la rentabilidad de una modalidad completa.

1. **El problema no se explica solo por comisiones.** En cinco de seis cuentas base A/B/C el resultado bruto fue negativo. CML-01 perdió 2,28 pb antes de costos y 14,32 netos. FPR-01 sí dio +0,67 brutos, insuficientes incluso para la comisión. Un neto positivo tampoco basta. CSM-01 dependió de 2020 y CAR-01 no superó la referencia anual ni el estrés.
2. **Una parada sin etiquetas deja la pregunta abierta.** OI-01 conserva B. Sus 330 pares equivalen a 233 grupos y el mínimo detectable previsto de 68,42 pb supera ampliamente el objetivo de 20. No se consultaron retornos posteriores. L2I-01 continúa independiente y pendiente de factibilidad por tiempo, cobertura y capacidad. No hubo nuevas capturas.
3. **La potencia declarada depende de la memoria del proceso.** En 16.000 paneles sintéticos el plan normal mostró un error unilateral del exceso de 5,25 % en el escenario con agrupación prevista y 20,80 % al solapar ocho innovaciones. Con deriva persistente, el remuestreo semanal aún dio 23,85 %. Exigir simultáneamente neto y exceso ayuda, pero no sustituye calibrar la dependencia. Nada de esto mide la probabilidad de que una estrategia real gane.
4. **Los años y las ideas se reutilizaron.** La evaluación cronológica, los diagnósticos de robustez y las réplicas informáticas aportan información distinta. Ninguna constituye confirmación independiente en períodos ya usados. Todo 2025 sigue reservado.

## Evidencia y entregables

- [Auditoría histórica, económica y de recursos](research-audit.md) con [34 entradas de catálogo](../results/research-audit-0.23.0/hypotheses.csv), [3.720 registros vinculados](../results/research-audit-0.23.0/archive/experiments.csv) y [29 fuentes](../results/research-audit-0.23.0/archive/sources.csv). Las entradas incluyen pilotos y controles. No son 34 apuestas independientes.
- [Matriz de reutilización](../results/research-audit-0.23.0/reuse.csv), [mapa por versión](reutilizacion-0.23.0.svg) y [factibilidad por modalidad](../results/research-audit-0.23.0/feasibility.csv).
- [Protocolo previo](protocolo-0.23.0.md), [calibración reproducible](statistical-calibration.md), [gráfico](calibracion-0.23.0.svg) y [resultados](../results/research-audit-0.23.0/calibration/). Reutiliza los planificadores de CML y OI, el motor de 0.6.0 y los bloques del proyecto. Context7 se usó para contrastar la separación de secuencias aleatorias de NumPy. Sin nuevas dependencias.
- [Política para futuros protocolos](research-policy.md), con presupuesto máximo propuesto, pausa y condiciones de reapertura. Se proponen cambios a AGENTS.md y a los dos skills locales para revisión, sin activarlos retroactivamente.

## Prioridades de las próximas versiones

| Orden | Trabajo que justificaría una versión | Condición de parada |
|---|---|---|
| 1 · 0.24.0 propuesta | Aplicar la ficha de política a una revisión documental de novedad, fuentes y reserva futura. Preservar Systematic Day Trading como línea principal del proyecto | Si no hay caso independiente, cerrar la revisión y mantener la pausa |
| 2 · Solo si hay propuesta nueva | Comparar primero sobre papel swing cuantitativo de baja rotación y preguntas no direccionales con datos de ambas patas. El primero puede requerir menos infraestructura. El segundo requiere garantía, pagos y ejecución sincronizada | Sin suficientes ciclos independientes o sin remuneración plausible tras fricciones, no etiquetar. No invertir CSM ni extender CAR |
| 3 · Intradiario y ejecución | Admitir un nuevo mecanismo de varias horas si ofrece comparación incremental, margen bruto y muestra distinta. Modelar latencia, parciales, colas y gaps solo donde puedan cambiar la conclusión | Sin evidencia previa, evitar construir la estrategia o perfeccionar fills para compensar pérdidas brutas |
| 4 · Microestructura y scalping | Conservar L2I-01, el lector y el recopilador sin campaña. Verificar primero que el calendario original, el reloj, el almacenamiento y el presupuesto permitan el estudio | Ningún piloto cuenta como día de investigación. Sin condiciones y autorización, mantener pendiente |
| 5 · Cuentas de fondeo | Solo después de evidencia independiente y ejecución realista, simular reglas fechadas de valoración, límites diarios y totales y costos de incumplimiento | Sin una ventaja confirmada, aplazar. Ninguna cuenta real |

La prioridad ordena gasto de investigación y dependencias técnicas. No predice rendimientos. Reducir rotación no crea una prima y prolongar la tenencia reduce el número de observaciones independientes.

## Verificación y límites

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/ba7585b05a5e945feda76d7f64fae350f9b97ba0) · `ba7585b05a5e945feda76d7f64fae350f9b97ba0` · 528 pruebas aprobadas.

Se ejecutaron las 522 pruebas iniciales sobre la base sincronizada 8ef190a. Pasaron las 528 pruebas finales, incluidas seis nuevas comprobaciones de calibración y registro. Dos corridas produjeron siete archivos idénticos byte por byte entre simulación, proyección histórica y gráficos. La auditoría depende de los resúmenes preservados y del entorno documentado. Para extraer de nuevo las tablas antiguas hacen falta algunos agregados locales excluidos de Git. La calibración y sus pruebas funcionan sin ellos.

No se efectuaron backtests nuevos, consultas de etiquetas de OI-01, descargas de históricos, modificaciones del reloj o los protocolos anteriores, ni inferencia conjunta retrospectiva entre estudios. No se utilizaron credenciales financieras, operaciones reales ni aprendizaje automático.
