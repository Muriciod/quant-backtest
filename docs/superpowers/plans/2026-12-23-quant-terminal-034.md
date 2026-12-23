# Quant Terminal 0.34.0 · Plan de implementación

El encargo del 23 de diciembre de 2026 pide un investigador adaptativo que preserve el historial y deje la noche preparada para su inicio personal. La especificación económica se registra en ASD-07 y CAL-034. Se reutilizan Research Lab, los paneles verificados, la gramática declarativa, la cuenta Decimal, el diario, el proceso aislado y la interfaz local de Windows.

## Alcance y orden

Base ef7631c. En cada bloque, agregar una prueba que reproduzca la deficiencia, verificar el fallo, implementar el cambio, pasar el módulo afectado y revisar su diferencia antes de publicar en main. Las pruebas consumen sintéticos, salvo los controles técnicos registrados de desarrollo. Sin iniciar la noche, volver a abrir CAL-032/033, usar 2025–26, conectar cuentas ni gastar créditos.

1. **Registro.** Reconstruir la agenda, selección y entrenamiento en los artefactos guardados de ASD-06. Publicar el preflight documental y los protocolos antes de contar eventos nuevos. Publicar cobertura y comprobación sintética antes del QA económico.
2. **Elegibilidad.** En `quant_terminal/discovery/lab/training.py` y `tests/test_lab_training.py` comprobar número de ejemplos y tramos antes de cada corte con máscaras de tiempo. Filtrar features y etiquetas en cada segmento, compartir solo ejemplos ya purgados. Comprobar que alterar el futuro conserva decisiones y que un fallo nunca aprueba una regla.
3. **Codex CLI.** Revisar aislamiento y costo por separado en `lab/codex.py`, probar rechazo con solo una garantía y transporte simulado en `tests/test_lab_codex.py`. Conservar manual y local. Documentar las capacidades oficiales en `docs/codex-cli-034.md`.
4. **Calibración.** Registrar `docs/protocolo-cal-034.md` e implementar `lab/calibration34.py` y `tests/test_lab_calibration34.py` sin modificar comparadores. Separar verdad, semilla, presupuesto y decisión. Solo desarrollo y verificación hasta la publicación del lanzador y el registro. Preservar separada la reserva de escala.
5. **Mecanismos.** En `lab/mechanisms.py`, `engine.py`, `account.py` y `analytics.py` contrastar persistencia, reversión residual y secuencias de shock. Usar precios y marcas continuos, controles por componente y un único capital con límites conjuntos. Verificar con ejemplos conocidos y `tests/test_lab_mechanisms.py`.
6. **Memoria y cierre.** En `lab/plan.py`, `lab/research.py`, `lab/study.py` y `lab/runtime.py` generar lotes en barreras reproducibles, evaluar competidores, registrar alternativas y congelar antes de cualquier exterior. Probar duplicados, reanudación, pausas, falta de capacidad y último cargo en `tests/test_lab_research.py`.
7. **Producto.** En `lab/report.py`, `quant_terminal/ui/83-*` a `86-*`, versión y empaquetador, mostrar causa de descarte, actividad, controles, operaciones y ZIP autónomo. Probar historial anterior, datos faltantes y privacidad. Los diarios antiguos quedan legibles y sus reglas originales mantienen la identidad.
8. **Evidencia.** Medir de uno a cuatro trabajadores con el mismo conjunto, verificar huellas y contabilizar operaciones sintéticas independientemente. Reconciliar QA real en `qa/`, documentar con resultados agregados y verificar `python -m pytest`. Probar en Windows la carpeta y la extracción sin Python, perfiles ficticios, temas, escalas, interrupción, ZIP y capturas. Verificar versiones anteriores antes del reemplazo. Actualizar guía, acta, registro y referencias con el commit publicado.

## Revisión de integración

- [ ] Un corte de calendario puede ocurrir justo antes del exterior. La falta de días no habilita bajar mínimos.
- [ ] Un cargo pendiente después de un corte brusco nunca reinicia consumos ni autoriza repetir un exterior.
- [ ] Una respuesta de proveedor de aspecto válido sin garantías verificables no habilita consumo.
- [ ] Dos estrategias de distinto nombre pueden tener la misma ejecución. El orden de llegada de trabajadores no altera la elección.
- [ ] Las exportaciones compactas deben explicar pérdidas sin revelar ruta, texto privado, respuesta del modelo ni fuente completa.
