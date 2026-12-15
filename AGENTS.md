# Instrucciones para trabajar en Quant Backtest

- Aplicá Ponytail por defecto. Usá las habilidades relevantes de Superpowers cuando el alcance o el riesgo justifiquen planificación, depuración o verificación estructurada.
- Priorizá la precisión contable y temporal. Las estrategias reciben la vela completada al cierre. Las órdenes se intentan primero en una apertura posterior usando únicamente información disponible en ese evento.
- Conservá las fechas en UTC, auditá todas las órdenes y rechazá datos defectuosos explícitamente. Usá `Decimal` para contabilidad y documentá cambios en costos, redondeos o convenciones estadísticas.
- Mantené el motor independiente de estrategias, activos y proveedores. Usá NumPy, Pandas y la biblioteca estándar cuando alcancen.
- Probá cambios sensibles con resultados sintéticos calculados de antemano y corré `python -m pytest` antes de dar la tarea por terminada.
- El alcance 0.6.0 es viabilidad de investigación histórica local. Mantené 2025 reservado en simulaciones, indicadores, controles e inferencia. Versioná las hipótesis antes del preflight y usá solo observables causales y disponibilidad del calendario. Conservá las pérdidas y los rechazos de estudios anteriores.
- Las seis estrategias de 0.3.0 y la hipótesis de presión vendedora de 0.5.0 están archivadas. Mantené las pruebas de regresión y evitá optimizar sus parámetros. Registrá los eventos sin control y verificá los recuentos independientemente.
- Mantené las etiquetas de régimen fuera de las señales y usá únicamente cierres anteriores al día clasificado. Conservá la distinción entre tramos ya estudiados y datos nuevos.
- Preservá los registros y protocolos históricos. Usá salidas nuevas para las réplicas. Compartí índices de remuestreo solo entre series alineadas y evitá empalmar ventanas o huecos. No uses los resultados de sensibilidad para recalibrar la decisión.
- Conservá cada original de mercado y su procedencia fuera de los resultados procesados. Mantené fuera el trading real, las credenciales, la optimización automatizada y el aprendizaje automático.
