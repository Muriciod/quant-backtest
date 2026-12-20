# Validación de Alpha Discovery V2 · 0.30.0

**20 de diciembre de 2026 UTC, Windows x64.** Alcance aprobado para preparación local y exploración A/B por clic del titular. La [primaria ASD-04](protocolo-asd-04.md) y la réplica siguen pendientes. El [manifiesto](../results/discovery-0.30.0/eligibility.json) verifica 360 entradas mensuales autorizadas en 6,078 s, sin descargas, etiquetas, retornos nuevos ni ajustes. Las comprobaciones de ejecución y rendimiento usaron datos ficticios o contadores simulados.

## Base de comparación

Se partió de `dddeec6b376872c78ec7c0133d9d06352a4e4003` en main sincronizada y sin cambios previos. Python 3.11.8 del entorno del proyecto y entorno separado de escritorio, ambos con `pip check` aprobado. En el entorno restringido la suite inicial tuvo 1.261 aprobaciones y 16 fallos, entre ellos denegaciones del sistema de archivos. La repetición completa en Windows sin esa restricción pasó las **1.277 pruebas en 191,24 s**. Se usó `.venv\Scripts\python.exe -m pytest -q --tb=short`.

## Ciclo 1 · Causalidad, contabilidad y selección

- [Auditoría anterior](auditoria-asd-03.md) en lectura inmutable. Se controlaron 3.424 eventos, 753 huellas, 1.464 archivos del ZIP anterior y 214.042 cierres. Se conservaron diarios, pérdidas y decisiones. Sin nueva evaluación de descartes.
- [Pruebas de búsqueda](../tests/test_alpha_search.py) con medias, dispersión, caída y concentración calculadas por separado. −10 pb frente a −2.000 da −13 pb y rechazo. +100 pb da +97 pb con ambas referencias. Menor media adversa negativa, denominador vacío, falta de actividad, ventanas incompletas y freno por caída impiden elegir. Se contrastaron los desempates, la abstención y el veto a una candidatura parcial.
- Mutaciones futuras, prefijos, régimen desconocido, umbrales aprendidos solo en entrenamiento, alcance de caché, referencias sin filtro y remuestreo temporal pareado. Las [pruebas de contrato](../tests/test_alpha_runtime.py) rechazan cambios de universo, ruta, fechas, frecuencia y semilla con objetos de prueba. Se exige la aplicación empaquetada para el inicio histórico.
- La cuenta conserva el [verificador independiente](../quant_terminal/discovery/adaptive/audit.py) y las regresiones anteriores de largos, cortos, cantidades, precios, aperturas con salto, pagos, stops, salidas, riesgo conjunto y patrimonio. En ASD-04 se reconstruyen por corte la elección interior y el primer descarte si existen. Se confrontan ventanas completas y huella compacta. El [cotejo de archivos](../qa/audit_alpha.py) verifica además cantidades, netos, escenarios de estrés, resúmenes, SHA-256 y eventos exportados.

Las marcas de financiación son aproximadas. De 2.190 pagos por contrato, 1.456 tienen desfase admitido dentro del minuto. Los datos horarios no observan profundidad ni orden intrabar. Los saltos pueden exceder el riesgo presupuestado.

## Ciclo 2 · Calibración, escala y recuperación

**Calibración reducida.** El [registro](alpha-calibration.md) y el [resultado](../results/discovery-0.30.0/calibration.md) distinguen 18 trayectorias de cinco activos y 63 días, con dos repeticiones por escenario. Cada una comparte los primeros 12 ensayos de cada corte entre los brazos fijos V1 y V2. V2 adaptativo suma ocho por corte. Total de 648 comunes y 432 adicionales, 620 podas necesarias, 460 completos, 1.566 ajustes, 1.052.255 predicciones y 5.374 simulaciones incluidos controles y oráculo. Se midieron 85,641 s de pared y 85,313 s CPU, dentro del presupuesto de 1.800 y 3.600 s.

Cero candidaturas en diez nulas de ruido, factor común, colas, dependencia y deriva inferior a costos. Las señales de ±40 pb/h generalizadas produjeron 2/2 aciertos largos y 2/2 cortos. La localizada dio 0/2 pese al oráculo positivo y la degradación dio 0/2. No se perdió una elegible por poda lógica. El cambio de criterio modificó 11 de 54 elecciones con propuestas comunes y la adaptación otras 8 respecto de V2 fijo. Las tres variantes recuperaron 4 de 6 alternativas sin degradación. No hay superioridad establecida. Con 0/2 el intervalo exacto bilateral marginal del 95 % alcanza 84,19 % y el unilateral 77,64 %. Quedan sin resolver 5 % de error y 80 % de potencia a escala profunda. Las 399 réplicas temporales condicionales de cada exterior tampoco calibran la búsqueda.

Una prueba separada del diagnóstico local rápido completó nueve campañas ficticias, 540 ensayos y 54 lotes, en 85,042 s activos y 127,5 s CPU, con pico de 1.132,37 MiB y ambos formatos de exportación. No se incorpora a los denominadores del diagnóstico publicado.

**Medición del rendimiento.** Cuatro procesos de cálculo con un hilo numérico cada uno, equipo de ocho núcleos físicos, 16 lógicos y 32.690 MiB de RAM. La cuota de memoria se adapta a la disponible, con máximo del 50 % de la física, 70 % de la disponible inicial y 1 GiB libre protegido. El supervisor controla también CPU acumulada, reloj monotónico, espacio y falta de respuesta. El muestreo no garantiza registrar picos entre observaciones.

| Medición sintética de 720 ensayos | Segundos activos | Segundos CPU | Pico MiB | Diario en bytes |
|---|---:|---:|---:|---:|
| [ASD-03 EXE previo](informe-0.29.0.md) | 371,750 | 1.092,609 | 2.800,3 | 681.484.288 |
| [ASD-04 motor](../results/discovery-0.30.0/benchmark.json) | 165,672 | 446,984 | 2.886,23 | 55.226.368 |

Se equipararon número de ensayos, activos y calendario ficticio de 730 días. Cambiaron generador, reglas, podas, actividad, representación y ruta de ejecución. Hubo carga concurrente breve durante las mediciones. No se puede atribuir la diferencia a una optimización aislada. V2 consumió en promedio el equivalente a 2,70 núcleos. Hubo 232 podas, 488 completos, 1.696 ventanas y 3.392 simulaciones interiores base/adverso. Se distinguieron 1.440 solicitudes interiores de ajuste de los 1.314 ajustes físicos del recorrido con caché, 180 aciertos de matriz y 3.220.745 predicciones calculadas incluyendo auditoría. Las 419 elegibles pertenecen a un escenario diseñado con señal artificial.

| Despachos de V2 | n | Mediana de pared, s | Percentil 90, s | Media CPU, s |
|---|---:|---:|---:|---:|
| Primeros lotes de 80 | 240 | 0,422 | 1,703 | 0,536 |
| Lotes de 40 | 480 | 0,328 | 0,953 | 0,462 |
| Con poda | 232 | 0,062 | 0,610 | 0,163 |
| Completos | 488 | 0,454 | 1,640 | 0,640 |
| Frecuencia 1 h | 327 | 0,500 | 2,087 | 0,713 |
| Frecuencia 4 h | 393 | 0,235 | 0,718 | 0,298 |

El JSON desglosa también familias y modelos. Los tiempos de un despacho incluyen comunicaciones y pueden solaparse. La lectura de resúmenes del benchmark llevó 0,109 s. Las cargas comprimidas de 80, 240, 480 y 720 ensayos sumaron respectivamente 247.711, 795.306, 1.593.840 y 2.378.438 bytes. Proyectar el último promedio a 120.000 da 378 MiB solo de cargas interiores. Faltan índices, eventos, controles y detalle. En N8 el diario admite 1.638 MiB de los 4 GiB conjuntos con ZIP y temporales, más 8 GiB libres. SQLite usa diario de retroceso. La exportación escribe por flujo, verifica presupuesto y reutiliza el archivo existente íntegro. La [prueba de archivo](../tests/test_alpha_export.py) cubre corrupción, presión de cuota, duplicación e interrupción.

En una campaña aparte de 60 ensayos con semilla 3048830 se midieron 13,622 s activos, 25,906 s CPU, pico de 1.106,05 MiB y diario de 7.516.160 bytes. El ZIP de informe sumó 23 entradas, 1.339.813 bytes y 0,578 s de generación. El completo sumó 45 entradas, 2.742.164 bytes y 1,047 s. Ambos índices cubrieron exactamente las entradas excepto el propio índice. El completo requiere la receta, el código y las fuentes para reconstruir las decisiones voluminosas de descartes.

**Pruebas de límites.** Con clasificaciones de prueba y sin evaluar precios se generaron 40.000 propuestas distintas por corte. Se midieron 9,873, 10,248 y 11,299 s y un pico de 158.425.088 bytes. En contadores simulados se rechazaron el intento 120.001, la propuesta 240.001 y los excesos por corte. Se ejercitaron el límite horario, la reserva de finalización, la presión de RAM y disco, el timeout, el cambio de escala, el bloqueo de segunda primaria y la confirmación independiente de I24. La [prueba de recuperación](../tests/test_alpha_recovery.py) interrumpió el coordinador de una campaña ficticia real, verificó el cierre de hijos, contabilizó trabajo perdido y reanudó tras pausa. El resultado coincidió con una réplica en un trabajador. Cancelar fue irreversible. Un diario incompleto no entrega el informe final.

Con cuatro trabajadores se proyectan prudentemente 99.561 de los 108.000 ensayos N8. La proyección y el [plan de lotes](protocolo-asd-04.md) se fijaron antes de leer las entradas históricas de ASD-04. Solo se agregan diagnósticos ficticios al sobrar tiempo tras las evaluaciones obligatorias. Se desconoce el costo a escala de la campaña completa, la tasa histórica de poda y el tamaño final de los ZIP. No se ejecutaron 8 o 24 horas de producción ni 120.000 simulaciones económicas.

## Ciclo 3 · Windows y entrega

Se construyó con PyInstaller en una ruta nueva. Antes del reemplazo se verificaron los SHA de los cinco ZIP previos y la coincidencia byte a byte de los 1.035 archivos de 0.29.0 con su ZIP. La carpeta anterior se conservó con su número de versión. Los 1.045 archivos de 0.30.0 coincidieron con la nueva portable, sin entradas extra ni repetidas. Windows identifica el producto 0.30.0 sin firma Authenticode. Se necesita .NET Framework 4.6.2 o posterior y WebView2 Runtime.

El [recorrido de Windows](../qa/alpha_window.py) usa perfiles separados, entorno sin Python en PATH para el producto, ventana WebView2 local y documento en modo sin conexión. Se probó la ventana nativa de 2.560 × 1.369 píxeles útiles. Las resoluciones 1.366 × 768 y 1.920 × 1.080 al 100, 125 y 150 % se **emularon** en el control. Se comprobaron modos Simple y Avanzado, temas oscuro y claro, textos en español, ayuda, apertura, historial anterior, contraste, controles y gráficos. Las capturas de verificación permanecen privadas. No se alteró el escalado ni la suspensión de Windows.

En las compilaciones de verificación se minimizó, se cerró solo la ventana con avance posterior de 40 a 60, se reabrió, se pausó a los 20 ensayos y se reanudó hasta 60. Otra prueba se canceló definitivamente. Se probaron la ausencia de originales en un perfil artificial y la vista de límite, fallo e interrupción con contadores simulados de ocho horas. Se corrigió el redondeo que podía mostrar 100 % antes del cierre. Con 119.999 de 120.000 indica 99,9 %. Los estados simulados no modifican los diarios.

En la entrega final, `--alpha` verificó el inventario real y habilitó el botón de inicio en el perfil nocturno, sin crear una campaña. El modo de demostración de la carpeta de distribución completó 60/60 en 12,322 s activos y 21,141 s CPU. La portable extraída en otra ruta con espacios completó 60/60 con cambio de régimen en 14,608 s. En este ejercicio hubo un corte positivo, uno negativo y uno en efectivo, sin candidatura. Cada recorrido de informe superó 48 comprobaciones, generó ambos ZIP y comprobó el cierre de los cinco procesos de cálculo y coordinación. El perfil sin manifiesto bloqueó el inicio.

## Regresión y restricciones

Una corrida intermedia dio 1.334 aprobaciones y un fallo en una preparación de paquete que solo incluía la interfaz anterior. Se amplió para exigir los archivos de V2 y se conservaron los accesos y las pruebas de ASD-03. La suite completa posterior aprobó 1.338 pruebas en 244,82 s. Tras corregir el redondeo del avance y proteger la medición ya publicada se repitió la suite sobre la entrega definitiva. **1.338 aprobadas en 244,45 s**, 61 más que la base, sin fallos. No se instalaron servicios ni se modificó el equipo para hacer pasar las pruebas. Estas comprobaciones técnicas no habilitan C, conexión financiera, operaciones reales ni una conclusión sobre beneficios. Ver [informe de entrega](informe-0.30.0.md).
