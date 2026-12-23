# CAL-033 · Prueba de cobertura de pares

23 de diciembre de 2026 UTC. [Registro](protocolo-cal-033.md) en eedd650 y lanzador en 8ec14bf. La ronda única se hizo tras comprobar los 18 casos de desarrollo. [Resultados por caso](../results/discovery-0.33.0/calibration.json) con huella de detalles `12ab60ddd1724ca90c43cf371953c3138e774939c452dd5576cdb971f6932e8e`. 243,00 s activos y 219,44 s CPU. 18 × (60 + 60 + 15) = 2.430 ensayos de búsqueda. Cero consultas al proveedor externo. No se midió el brazo IA por aislamiento y protección de gasto.

Cada celda indica recuperación exacta con candidatura, equivalencia funcional y candidatura económica en ese orden. Uno significa éxito. La comparación congela el precio, la cuenta y la gramática de CAL-032 y sustituye la política de propuestas. Las cinco reglas humanas fijas son una referencia descriptiva con presupuesto menor.

| Escenario | 0.32.0 | Pares 0.33.0 | Humana | Causal viable |
|---|---|---|---|---|
| Long |001|001|001|Sí|
| Short |111|111|111|Sí|
| Ambos |111|111|111|Sí|
| Localizado |000|000|000|Sí|
| Interacción |000|111|111|Sí|
| Oculto |000|000|000|Sin regla|
| Redundante |111|111|111|Sí|
| Cambio de régimen |010|010|010|No|
| Débil |000|000|000|No|
| Ruido, dependencia, colas, volatilidad y fricción, cada uno |000|000|000|Nulas|
| Estrés |111|111|111|Sí|
| Secuencia |001|001|001|Sin regla exacta|
| Interacción desconocida |000|000|000|Sin regla exacta|
| Correlación espuria |000|000|000|Sin regla exacta|

En interacción, el incremento neto interior del flujo con confirmación sobre el mismo flujo solo fue de 25,49, 25,68 y 25,79 puntos porcentuales en los tres cortes de este mercado artificial. Es una situación de señal fuerte plantada. El brazo anterior no la recuperó y la referencia humana ya lo hizo. No se observa mejora en localizado, en Long ni en la interacción desconocida. Pasar de 2 a 3 aciertos sobre cinco ejemplos no demuestra superioridad poblacional. Cero falsos sobre cinco nulas heterogéneas tampoco acredita el 5 % por escenario. Con una sola observación, el límite inferior exacto de un acierto es 0,0625 % y el superior de cero errores es 99,9375 % con el alfa registrado. Sin certificación, sin modificación de CAL-032 y sin trasladar tasas a la cuenta histórica de ASD-06. La opción de la interfaz repite únicamente desarrollo sintético.
