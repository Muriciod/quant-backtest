# Instrucciones para trabajar en Quant Backtest

## Identidad del proyecto

Quant Backtest desarrolla una plataforma de investigación cuantitativa y trading algorítmico exclusivamente para criptomonedas. Busca ventajas económicas verificables y sostenibles. Los activos prioritarios son BTC, ETH, NEAR, AVAX y LINK.

La línea principal es **Systematic Day Trading**. La línea complementaria es **Quantitative Crypto Trading**, que incluye estrategias no direccionales y otras fuentes de rentabilidad.

## Metodología de desarrollo

- Priorizá la precisión, la reproducibilidad y la simplicidad. Evitá la sobreingeniería, conservá las pruebas existentes y documentá las decisiones técnicas y sus limitaciones.
- Aplicá Ponytail por defecto. Usá las habilidades relevantes de Superpowers cuando el alcance o el riesgo justifiquen planificación, depuración o verificación estructurada.
- Para una auditoría específica, consultá [quant-research-audit](.agents/skills/quant-research-audit/SKILL.md) o [l2-data-integrity](.agents/skills/l2-data-integrity/SKILL.md) según el trabajo.
- Priorizá la precisión contable y temporal. Las estrategias reciben la vela completada al cierre. Las órdenes se intentan primero en una apertura posterior usando únicamente información disponible en ese evento.
- Conservá las fechas en UTC, auditá todas las órdenes y rechazá datos defectuosos explícitamente. Usá `Decimal` para contabilidad y documentá cambios en costos, redondeos o convenciones estadísticas.
- Mantené el motor independiente de estrategias, activos y proveedores. Usá NumPy, Pandas y la biblioteca estándar cuando alcancen.
- Probá cambios sensibles con resultados sintéticos calculados de antemano y corré `python -m pytest` antes de dar la tarea por terminada.
- Prevení el sesgo de anticipación (*look-ahead bias*), la fuga de datos (*data leakage*), el sobreajuste (*overfitting*) y el sesgo de supervivencia (*survivorship bias*).
- Mantené 2025 reservado en simulaciones, indicadores, controles e inferencia hasta recibir autorización explícita. Versioná las hipótesis antes del preflight y usá solo observables causales y disponibilidad del calendario.
- Registrá los resultados tal como se obtuvieron. No fabriques resultados favorables ni modifiques retrospectivamente un protocolo experimental para obtenerlos. Conservá los resultados de las investigaciones archivadas, incluidas las pérdidas y los rechazos. La versión 0.6.0 se limitó a evaluar la viabilidad de la investigación histórica local.
- Las seis estrategias de 0.3.0 y la hipótesis de presión vendedora de 0.5.0 están archivadas. Mantené las pruebas de regresión y evitá optimizar sus parámetros. Registrá los eventos sin control y verificá los recuentos independientemente.
- Mantené las etiquetas de régimen fuera de las señales y usá únicamente cierres anteriores al día clasificado. Conservá la distinción entre tramos ya estudiados y datos nuevos.
- Preservá los registros y protocolos históricos. Usá salidas nuevas para las réplicas. Compartí índices de remuestreo solo entre series alineadas y evitá empalmar ventanas o huecos. No uses los resultados de sensibilidad para recalibrar la decisión.
- OFA-01 quedó archivada como inconclusa y FPR-01 como económicamente desfavorable en 0.16.0. Preservá la distinción entre velas continuas y sesiones de detalle preseleccionadas. No reutilices noviembre de 2023 a enero de 2024 como reserva independiente.
- L2I-01 quedó en piloto técnico en 0.17.0. Mantené su protocolo previo y la separación entre liquidez pendiente y flujo ejecutado. Conservá los prefijos de Tardis y los visores con datos fuera de Git y de OneDrive. No habilites retornos con una muestra sesgada al primero de mes.
- En 0.18.0 preservá el calendario prospectivo de L2I-01, separado de pilotos e históricos. Mantené la captura pública fuera de Git y OneDrive, con cuota y sin borrado automático. Registrá huecos y desfases de reloj. No dejes capturas indefinidas ni instales servicios sin autorización.
- Desde 0.19.0 distinguí FULL de RESEARCH y el muestreo de puntas de la compresión reversible. Conservá todos los lotes L2, los relojes y las interrupciones. Para capturas prolongadas exigí autorización, comprobación horaria y presupuesto con reserva. No uses derivados como sustituto de originales.
- Desde 0.20.0 usá el preflight de Windows y el registro de una captura breve RESEARCH antes de pedir autorización para el piloto de 24 horas. Auditá la ventana completa, incluidos los cortes ausentes, y conservá el inventario de hashes fuera de los originales. La cobertura técnica del piloto no cuenta para el calendario L2I-01.
- Desde 0.21.0 preservá el registro y los resultados de CML-01 (C, económicamente desfavorable). Contá cada evento de BTC una sola vez y conservá los bloques comunes entre destinos. No reutilices 2023–2024 como evidencia independiente ni recalibres esta especificación. L2I-01 sigue pendiente de factibilidad por separado.
- OI-01 se detuvo en el preflight de 0.22.0 por potencia insuficiente (B). Preservá su registro y su muestra sin etiquetas posteriores. Mantené la distinción entre cantidad abierta y valor monetario, sin inferir liquidaciones, rellenar huecos ni anticipar la publicación.
- Conservá cada original de mercado y su procedencia fuera de los resultados procesados. Prohibidos el trading real, las credenciales y las conexiones a cuentas financieras. La optimización automatizada y el aprendizaje automático solo están permitidos en los ámbitos explícitos de 0.26.0 a 0.34.0 que siguen.

### Alcance específico de Quant Terminal 0.26.0

- En el agente, la única excepción para aprendizaje automático es la regresión logística local de la demostración. Ajuste, calibración y evaluación usan exclusivamente muestras sintéticas separadas. Conservá los pesos fijos durante cada sesión. Continúan prohibidos en el agente el entrenamiento con mercados reales, el aprendizaje en línea y la búsqueda automática de rentabilidad.
- Mantené el agente en `quant_terminal/agent` separado de la investigación. Usá capital ficticio, un reloj sintético y controles obligatorios e independientes del modelo. Observador solo describe el monitor público voluntario de BTC y ETH. No habilites Paper Trading real sin hipótesis elegible, protocolo prospectivo aprobado y autorización específica. Conservá la pausa científica y todas las reservas.
- Protegé las sesiones locales en SQLite. No publiques diarios, exportaciones, preferencias, binarios ni capturas con rutas personales. Probá el cierre, la interrupción y la reapertura sin reanudar posiciones. Usá perfiles de QA aislados. Conservá las compilaciones anteriores.

### Excepción prospectiva de Discovery Lab desde 0.27.0

- Solo en Discovery Lab se autorizan A (exploración y optimización offline) y B (validación interna cronológica anidada) con datos sintéticos o de desarrollo expresamente habilitados. Aplicá la [separación de fases](docs/research-policy.md) y el [registro de ASD-01](docs/protocolo-asd-01.md). Publicá y verificá el protocolo y presupuesto antes del cálculo económico. Verificá el circuito sintético antes del histórico. Conservá todos los intentos, incluso errores, abandonos, descartes y campañas sin candidatos.
- Solo datos históricos de desarrollo previos a 2025, por lista cerrada, sin OI-01, sus emparejamientos ni pilotos L2. Todo 2025 queda fuera incluso de selección, normalización, visualización y cobertura. Mantené los cortes UTC comunes, la purga y todo ajuste aprendido dentro del entrenamiento. La selección usa exclusivamente ventanas interiores. Cada exterior recibe la regla ya elegida. No vuelvas a seleccionar por el resultado exterior.
- Sin calibración suficiente de la decisión completa, etiquetá todo como exploratorio y bloqueá promoción científica. C sigue cerrada y requiere candidato y código congelados, protocolo registrado, muestra genuinamente independiente, calibración y permiso explícito. No conectes modelos al agente, al observador ni a cuentas. No inicies capturas ni servicios. Mantené experimentos y exportaciones fuera de los originales, Git y OneDrive.
- Conservá [ASD-01](docs/discovery-lab-validation.md) y sus descartes. En 0.27.0 no produjo candidatos. Las réplicas se limitan a los dos CSV verificados de BTCUSDT y ETHUSDT de contado de 2022, con protocolo fijo y diario nuevo. Las variantes de interfaz son ejercicios sintéticos. Para QA de escritorio usá perfiles separados, verificá el ZIP y probá el cierre de los procesos, la reanudación sin duplicados y las huellas de cada ensayo.

### Excepción específica de Discovery Lab en 0.28.0

- El encargo del titular del 17 de diciembre de 2026 autoriza exclusivamente A y B de [ASD-02](docs/protocolo-asd-02.md), una campaña exploratoria de perpetuos y su réplica fiel. Exigí registro y presupuesto verificados en Git antes de simular, dictamen sintético publicado antes de adquirir o analizar originales y preflight con manifiesto congelado publicado antes de calcular etiquetas y resultados históricos.
- Respetá la [receta cerrada](quant_terminal/discovery/futures/recipe.json), los presupuestos conjuntos incluidos fallos y reanudaciones, y el intervalo UTC desde 2021 hasta fin de 2022. Excluí cualquier otra fecha real incluso por fuentes mixtas, gráficos y transformaciones. Usá solo fuentes públicas oficiales sin autenticación y conservá originales, diarios y exportaciones fuera de Git y OneDrive. Mantené aislados OI, L2, ASD-01, el agente y el observador.
- Tras el piloto solo se permiten reproducciones exactas con ID nuevo y ejercicios ficticios. El diagnóstico hipotético de fondeo es posterior y ajeno a la selección. C y el acceso financiero permanecen cerrados. Toda modificación de la búsqueda histórica requiere otro registro y autorización.
- [ASD-02 quedó cerrada](results/discovery-0.28.0/README.md) sin candidatos, con tres elecciones de efectivo y 51 huellas coincidentes en la réplica. Conservá los dos diarios y todos los descartes. Para QA usá perfiles temporales y solo iniciá ejercicios ficticios. Comprobá la integridad del informe publicado, la receta y el ZIP sin repetir la campaña histórica.

### Excepción específica de Discovery Lab en 0.29.0

- El encargo del 20 de diciembre de 2026 autoriza exclusivamente A/B de [ASD-03](docs/protocolo-asd-03.md). Preservá íntegros ASD-01 y ASD-02. El diagnóstico de ASD-02 se limita a agregados y filas interiores ya registradas. Prohibido volver a evaluar descartes en exteriores.
- Publicá y verificá en Git [receta](quant_terminal/discovery/adaptive/recipe.json), protocolo y presupuesto antes de simular, dictamen técnico sintético antes de adquirir o analizar originales y manifiesto y cobertura antes del primer ajuste histórico. En desarrollo usá sintéticos. En históricos solo admití la comprobación técnica de entradas, cobertura y variables causales sin generar retornos ni etiquetas. Solo los cinco contratos de 2021–2022 y fuentes públicas enumeradas. Excluí archivos mixtos, todo otro año real, OI, L2 y sus derivados.
- La primaria histórica queda pendiente de inicio explícito por el titular desde el EXE. Una réplica fiel y reproducciones expresas usan otros diarios y la misma receta, sin sumar evidencia. Sin aumentos de presupuesto, mejoras por métricas exteriores, reapertura de la reserva, servicios, operaciones ni conexiones financieras. C sigue cerrada. Un cambio histórico requiere nuevo registro y permiso del titular.
- Mantené los originales y las verificaciones privadas fuera de Git y OneDrive. Conservá todos los intentos y cargos acumulados, incluso interrumpidos. QA de escritorio solo con perfiles aislados y campañas ficticias. No publiques bases, preferencias, capturas privadas, binarios ni rutas personales.
- Preservá el [dictamen sintético](docs/validacion-asd-03.md) y la [habilitación sin etiquetas](docs/preflight-asd-03.md) publicados. Solo 1 h y 4 h. Los diagnósticos y el benchmark son ficticios. No deduzcas un resultado histórico de ellos ni repitas la calibración formal en QA. Antes de tocar una distribución, verificá los ZIP y conservá las versiones anteriores.

### Excepción específica de Discovery Lab en 0.30.0

- El titular autoriza exclusivamente A/B de [ASD-04](docs/protocolo-asd-04.md). Conservá la [receta](quant_terminal/discovery/alpha/recipe.json) y la [evidencia publicada](results/discovery-0.30.0/README.md). Durante desarrollo se permiten sintéticos y comprobación de lectura y cobertura de los originales mensuales de ASD-02, sin etiquetas ni retornos históricos nuevos. Preservá íntegros ASD-01 a ASD-03. La auditoría de ASD-03 solo usa artefactos ya guardados. Nunca reevalúes descartes en exteriores.
- Registrá el diagnóstico antes de obtener resultados. Publicá y verificá el protocolo, la receta dimensionada, la integridad sintética y el manifiesto antes de habilitar el inicio histórico. Solo los cinco perpetuos de 2021–2022, 1 h y 4 h. Mantené cerrados otros años, fuentes mixtas, OI, L2, confirmación, cuentas y operaciones.
- La primaria de ocho horas y la única réplica opcional requieren clics independientes del titular en el EXE. Intensivo exige receta y confirmación separadas. Nunca los inicies en QA. Máximo global de 120.000 intentos y 240.000 propuestas, contando interrupciones. Conservá cada cargo y cada resultado. Las tres elecciones preceden a la evaluación exterior. No reabras la búsqueda tras ella.
- Respetá diarios privados, exportaciones y cachés fuera de Git y OneDrive. Antes de reemplazar una distribución comprobá los ZIP y preservá las versiones anteriores. Perfiles de QA aislados y ficticios, sin servicios ni cambios del sistema.

### Extensión específica a ASD-05 · 0.31.0

El titular autoriza el 21 de diciembre de 2026 exclusivamente A/B de [ASD-05](docs/protocolo-asd-05.md) en Discovery Lab. La dispensa de pausa, novedad, potencia y reserva independiente solo permite exploración dependiente. Se exige registro previo publicado de métodos, datos y límites, seguido de integridad sintética y dimensionamiento publicados antes de la primaria. Solo cinco perpetuos USDⓈ-M de 2021–2022. En desarrollo únicamente sintéticos y verificación técnica sin nuevas evaluaciones económicas históricas. Se admiten hasta 4 GiB de descargas públicas de velas y marcas registradas y 8 GiB adicionales de datos y cachés. Sin gastos. Preservar todas las investigaciones anteriores. La primaria y una reproducción exacta requieren inicios expresos separados del titular en el EXE. Máximo 120.000 despachos y 240.000 propuestas por campaña sin reiniciar consumos tras interrupciones. C, otros años incluida la reserva de 2025, OI, L2, cuentas, servicios y operaciones permanecen cerrados.

Preservá FE07A4AB y sus pérdidas. No reevalúes descartes. Congelá las tres políticas antes de los exteriores. Respetá las cuotas de sesión, los perfiles de QA aislados, los originales y diarios privados fuera de Git y OneDrive. No cambies energía ni servicios. Verificá los ZIP antes de reemplazar una distribución y preservá versiones anteriores.

Conservá el [dictamen reducido y el plan](results/discovery-0.31.0/README.md) publicados y la [auditoría de ASD-04](docs/auditoria-asd-04.md). Solo 15 min, 1 h y 4 h en históricos. Los 5 min siguen excluidos por marca faltante. Verificá los 600 registros sin calcular etiquetas en QA. Usá perfiles aislados, campañas ficticias y comprobación de ZIP antes de reemplazar una distribución. La calibración adicional tiene su propio avance y no modifica elecciones congeladas.

### CAL-032 · 0.32.0

El encargo del 21 de diciembre de 2026 autoriza [CAL-032](docs/protocolo-cal-032.md) exclusivamente en Discovery Lab. Se permite leer los registros de ASD-05 para reconciliar la primaria finalizada. Sin precios históricos, consultas de retornos de descartes, réplicas, mercados nuevos ni descargas. Conservá los archivos y protocolos de ASD-05, el comparador y sus [huellas](quant_terminal/discovery/diagnosis/reference.json). Fase C, 2025, OI, L2 y toda conexión financiera continúan cerrados.

Publicá y verificá la [receta](quant_terminal/discovery/diagnosis/recipe.json), protocolo, comparación y lanzador antes de abrir una sola vez el piloto ficticio de 354 pares. La comprobación breve es de verificación y puede repetirse. El plan nocturno reservado de 2.017 pares requiere acción independiente del titular en el EXE. No iniciarlo en QA. Toda reanudación conserva diario, paneles, orden y gastos. Preservá resultados adversos, incompletos e inválidos. Sin promociones automáticas. QA con perfiles aislados y campañas breves ficticias fuera de Git y OneDrive. Verificá los ZIP antes de sustituir una distribución.

La [primaria ASD-05](docs/auditoria-asd-05.md) está cerrada sin candidatos, con pérdidas en los tres cortes. El [piloto CAL-032](docs/validacion-cal-032.md) consumió los 354 pares registrados y fue desfavorable. No volver a abrirlo ni recalibrar por sus resultados. Verificar los recibos y ejemplos de [la publicación](results/discovery-0.32.0/README.md) sin regenerar paneles reservados. La interfaz de Historial verifica resultados guardados sin tocar originales.

### Excepción específica ASD-06 y CAL-033 · 0.33.0

El 23 de diciembre de 2026 el titular autorizó únicamente A/B de [ASD-06](docs/protocolo-asd-06.md) en Discovery Lab, con reglas humanas y automáticas y ML local en los cinco perpetuos de 2021–2024. Rigen la [política](docs/research-policy.md), los límites y la separación temporal registrados. QA histórico acotado solo hasta 2023. En 2024 comprobar cobertura sin etiquetas y permitir resultados solo al titular desde el EXE tras congelar la selección. Preservar CAL-032 desfavorable y [CAL-033](docs/protocolo-cal-033.md) separado. Sin OI, L2, 2025, 2026, conexión financiera ni fase C. No enviar datos privados o exteriores a Codex. Protección estricta local salvo consentimiento específico y aislamiento verificable.

Conservá la [auditoría nocturna](docs/auditoria-cal-032.md), los [18 paneles evaluados](docs/validacion-cal-033.md), la [cobertura](docs/preflight-asd-06.md) y los [33 cargos de integración](docs/qa-asd-06.md). En QA de ventana usá perfiles aislados y solo ejercicios ficticios de desarrollo. No repitas la ronda formal ni ejecutes la noche histórica. No vuelvas a evaluar exteriores interrumpidos. Toda reproducción de fila se limita al interior y coteja la huella. No divulgues fichas privadas, diarios, respuestas del modelo, imágenes con datos personales ni binarios. Verificá los ZIP anteriores y la carpeta portable antes de sustituir la distribución.

La [primaria ASD-06 auditada](docs/auditoria-asd-06.md) concluyó con 10.660 cargos, tres evaluaciones exteriores y cero candidatas. Preservá ese cierre, las pérdidas, la abstención de Ridge y las huellas de los dos archivos privados. No reemplaces las finalistas ni recalibres por los resultados de 2024. Otra búsqueda histórica requiere registro prospectivo y autorización específica. La auditoría posterior se limita a los resultados ya guardados.

### Excepción específica ASD-07 y CAL-034 · 0.34.0

El titular autorizó el 23 de diciembre de 2026 [ASD-07](docs/protocolo-asd-07.md) solo en A/B de Discovery Lab. Respetá la [factibilidad](docs/factibilidad-asd-07.md), la [auditoría](docs/diagnostico-asd-06.md), los cinco perpetuos, 2021–23 para desarrollo y QA técnico acotado, y 2024 ya consumido solo para las políticas congeladas del titular. Publicá y verificá registro y dictamen técnico antes del QA económico. No inicies la campaña histórica del titular ni la reserva de [CAL-034](docs/protocolo-cal-034.md) en QA. Preservá los cargos y cierres previos, incluso fallos. Pruebas de rendimiento y de ventana solo ficticias, sin OI, L2, capturas, cuentas, operaciones ni reservas 2025–26. Bloqueá inferencias remotas sin garantía verificable de aislamiento y de cero gasto adicional. Usá perfiles privados fuera de Git y OneDrive y verificá las distribuciones anteriores antes de reemplazar la activa.

Los diarios y ZIP de ASD-07 pueden estar en una [unidad privada distinta](docs/quant-terminal-build.md). Conservá la configuración del perfil, la marca del destino y la separación de CAL-034. No publiques esos archivos. Para QA con otro disco usá un perfil de prueba independiente.

El [control histórico de ASD-07](docs/qa-asd-07.md) cerró con 36 cargos de 2023 y 135 ajustes comprobados. Conservá el [recibo](results/discovery-0.34.0/history-qa.json) y el diario privado. No vuelvas a iniciarlo ni uses sus resultados para recalibrar. El [piloto de verificación de CAL-034](docs/validacion-cal-034.md) consumió sus 18 paneles. Solo el desarrollo ficticio es repetible. El exterior exploratorio de ASD-07 requiere políticas congeladas y la evaluación final de CAL-034, una confirmación independiente. 2025 y 2026 siguen cerrados.

## Política científica desde 0.24.0

Aplicá en orden la [política de investigación](docs/research-policy.md) a preguntas nuevas. La excepción A/B anterior solo alcanza al laboratorio. Las restricciones anteriores y cualquier condición más estricta siguen vigentes para la confirmación y para todo otro estudio. No reabras protocolos, reservas ni decisiones históricas.

1. Antes de estudiar eventos, registrá ID, familia, responsable, fecha UTC, mecanismo, contraparte, predicción, rival y refutación. Contrastá literatura original y contraria, [antecedentes](results/research-audit-0.23.0/hypotheses.csv), [reutilización](results/research-audit-0.23.0/reuse.csv) y [decisiones posteriores](results/feasibility-0.24.0/decision_matrix.csv). Conservá cada intento, variante dependiente y parada, aun sin etiquetas. Una nueva frecuencia, salida, dirección, moneda o parámetro por sí solos no acreditan novedad.
2. Documentá cobertura contemporánea, alta y baja, reloj de publicación y recepción, ejecución, costos completos base y adversos, efecto mínimo neto y diferencial y reserva confirmatoria independiente viable. Una muestra vista sigue consumida. Mantené todo 2025 fuera incluso de selección y factibilidad.
3. Para revisión documental y preflight local por idea en conjunto, límite inicial de 8 horas humanas, 2 horas de CPU, 1 GiB adicional, cero adquisiciones y cero descargas de mercado. Registrá límites de tiempo, red, disco, copia y dinero antes de empezar. Pausá al agotarlos. Un cambio de presupuesto requiere registro previo y las autorizaciones correspondientes.
4. En revisión documental, GO solo justifica preparar un protocolo y preflight posteriores. INDETERMINADA exige identificar una comprobación limitada. NO-GO detiene el gasto actual. No promedies requisitos obligatorios. Sin propuesta apta, pausá la búsqueda hasta que cambie un impedimento verificable.
5. Antes de contar eventos publicá y verificá en Git el protocolo con particiones, purga, comparadores, familia, escenarios, incertidumbre de simulación y paradas. Sin etiquetas, comprobá balance, dependencia, nulas completas y parciales y potencia de la decisión conjunta según la política. Publicá el veredicto del preflight antes de evaluar. Un requisito irresuelto obliga a parar. Preservá también resultados adversos y controles ausentes.
6. Separá evaluación exploratoria de confirmación. Antes de la única apertura autorizada de una reserva, congelá código, supuestos y decisión. Registrá cada acceso y el consumo de la muestra aun si falla. No rescates una especificación con sensibilidades posteriores.

## Gestión automática de Git y GitHub

Antes de comenzar cada tarea:

1. Revisá el estado del repositorio.
2. Verificá la rama activa y su estado respecto del remoto.
3. Identificá los cambios preexistentes ajenos a la tarea y preservalos.

Al completar un avance significativo:

1. Ejecutá las pruebas correspondientes.
2. Revisá el diff y los archivos modificados.
3. Actualizá la documentación cuando corresponda.
4. Creá un commit descriptivo con los cambios de la tarea.
5. Hacé el push al remoto automáticamente.
6. Verificá que la rama remota apunta al commit que publicaste.

- Agrupá los cambios en avances lógicos y verificables. Los commits y pushes ordinarios del trabajo autorizado no requieren autorización adicional.
- `main` es la única rama permanente del proyecto y la rama predeterminada en GitHub. Usá ramas temporales cuando sean necesarias.
- Si hay errores conocidos o pruebas fallidas, corregilos antes de publicar o pedí autorización explícita para publicar en ese estado.
- Al completar una implementación, integrá los cambios verificados en `main`, publicala y comprobá su sincronización con GitHub. Respetá las políticas de protección de ramas y usá el flujo de integración permitido.
- Eliminá las ramas temporales locales y remotas después de verificar que todo su trabajo está integrado en `main`. Si existe un impedimento para integrarlas con seguridad, conservalas e informalo.
- Preservá el historial y el trabajo ajeno. No uses `force push`, no reescribas el historial publicado y no elimines trabajo sin verificar su integración. No resuelvas de forma destructiva un conflicto remoto.
- Excluí credenciales, datos sensibles y datasets masivos de toda publicación.

## Versionado

- Mantené actualizados `README.md`, `CHANGELOG.md`, `ROADMAP.md` y `AGENTS.md`.
- Al completar una versión, registrá la versión, las funcionalidades incorporadas, los resultados, las pruebas ejecutadas, las limitaciones, la decisión científica y los próximos pasos. Una vez verificada la publicación, incluí el hash del commit publicado en el registro de la versión.

## Entrega

Confirmá explícitamente en cada informe final:

- Si las pruebas fueron aprobadas.
- Si se realizó el commit.
- Si se realizó el push.
- La rama publicada.
- El hash del último commit.
- Si el repositorio está sincronizado.
