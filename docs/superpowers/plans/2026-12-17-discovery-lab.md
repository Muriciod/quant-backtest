# Quant Terminal 0.27.0 · Plan de implementación de Discovery Lab

> Ejecución autónoma con Superpowers executing-plans, pruebas previas al código y revisión independiente final. Las casillas indican las comprobaciones de cada hito.

**Objetivo.** Poder configurar, ejecutar, pausar, reanudar, explicar, exportar y reproducir investigaciones permitidas dentro de la aplicación local.

**Arquitectura.** Python conserva el calendario, los límites y SQLite. Trabajadores independientes calculan modelos y llaman al motor spot. La ventana obtiene instantáneas del único coordinador. Ninguna conexión con la cartera del agente.

**Tecnologías.** Python 3.11 x64, NumPy, pandas, scikit-learn, psutil, SQLite, WebView2 y PyInstaller. [Diseño](../specs/2026-12-17-discovery-lab-design.md) y [protocolo](../../protocolo-asd-01.md).

**Restricciones globales.** No leer precios antes de verificar en Git el registro y aprobar controles sintéticos. No abrir reservas ni eventos de OI-01, no operar, no descargar mercado, no publicar datos personales ni binarios. En cada tarea escribir y ejecutar primero las pruebas nuevas para observar el fallo pertinente. Verificar con `.venv/Scripts/python.exe -m pytest -q` (sin fallos), revisar el diff, hacer commit por rutas, push ordinario y verificar SHA remoto. Los informes y el diario de ejecución documentan las comprobaciones.

## Review Focus

Rutas redirigidas y calendarios no autorizados, etiquetas que tocan un corte, cambios en el futuro y selección exterior, consumo en pausa o tras terminación forzosa, duplicados o corrupción de SQLite, portabilidad del arranque multiproceso con rutas largas y sin Python.

### Task 1: Datos, aprendizaje y evaluación anidada

- [x] Crear `tests/test_discovery.py` para cortes comunes, seis orígenes purgados, igualdad de prefijos al cambiar el futuro, contaminación deliberada, control de escala, modelos reproducibles y costos calculados manualmente. Probar 16 variantes únicas y tres elecciones independientes de sus exteriores.
- [x] Implementar en `quant_terminal/discovery` la configuración validada, `data.py` para paneles y etiquetas, `models.py` para grilla y ajuste y `evaluation.py` para evaluar y seleccionar. `grid(config)` devuelve reglas ordenadas. `prepare(config, project)` devuelve un panel verificado. `internal(panel, fold, rule)` entrega un registro por ensayo. `select(rows)` solo considera interiores y `external(panel, fold, rule)` evalúa una regla o efectivo.
- [x] Reutilizar `load_market`, `run_backtest`, `ExecutionCosts`, `calculate_metrics` y bootstrap, preservando los contratos del motor y agente. Agregar al entorno de pruebas y compilación únicamente el conjunto de modelos seleccionado y sus dependencias. Verificar cálculos conocidos y publicar con el módulo aún aislado de la ventana.

### Task 2: Experimentos locales y control de recursos

- [x] Crear `tests/test_discovery_runtime.py` con almacenamiento temporal, cancelación, recuperación, reanudación sin duplicación, bloqueo de configuración/perfil inválidos, cambios de huella, errores, presupuesto y exportación.
- [x] Implementar `journal.py` y `runtime.py` en el módulo. `DiscoveryRuntime.request(action, payload, project)` devuelve datos JSON para configurar, iniciar, consultar, controlar y reproducir una campaña. Un escritor, checkpoints transaccionales, límites acumulados y salidas locales verificadas. Separar control de la ventana y procesos de cálculo.
- [x] Integrar `service.py`, `desktop.py` y `__main__.py`. Verificar autonomía, cierre y rechazo de acciones fuera de catálogo. Publicar el hito tras la batería completa.

### Task 3: Ciclo 1 de QA y piloto

- [x] Probar con sintéticos el controlador y la calibración en `tests/test_discovery_validation.py`. Incorporar `research/discovery_0270.py` para calibración y auditoría. Ejecutar la simulación registrada y comprobar señales, nulas, incertidumbre y consumo. Publicar el dictamen técnico en `docs/discovery-lab-validation.md` antes de abrir precios.
- [x] Auditar cobertura local en `research/coverage_0270.py` y documentar la matriz sin históricos. Validar los dos SHA y el calendario. Ejecutar ASD-01 mediante el mismo coordinador solo con autorización efectiva del protocolo. Conciliar independientemente, conservar intentos y publicar agregados aun ante cero candidatos.

### Task 4: Interfaz y ciclo 2 de QA

- [x] Crear `qa/discovery.py` con navegación real, accesibilidad, ajuste de ventana, progreso, pausa, filtros, selección, explicaciones, historial y exportaciones. Verificar que el recorrido encuentra la sección y los estados reales.
- [x] Extender el shell y paneles `quant_terminal/ui/60-*.js` y CSS. Mantener modos, temas, glosario, accesibilidad, gráficos de capital y riesgos, foco y movimiento reducido. Identificar origen y fase en cada vista.
- [x] Actualizar la versión, `quant_terminal/build.py`, `QuantTerminal.spec` y QA de compatibilidad. Compilar en una carpeta nueva, verificar tres resoluciones, oscuro y claro, Simple y Avanzado. Revisar capturas reales y corregir hallazgos.

### Task 5: Distribución, ciclo 3 y entrega

- [x] Implementar comprobaciones de ejecución offline, memoria, persistencia, cierre forzado, hijos, recuperación, integridad y repetición desde el ZIP en `qa/discovery_window.py`. Conservar la entrega 0.26.0 intacta y ubicar la nueva carpeta y ZIP en `dist`.
- [x] Completar `docs/discovery-lab-user-guide.md`, `docs/discovery-lab-architecture.md`, `docs/discovery-lab-validation.md` e `informe-0.27.0.md` con decisiones, fuentes, pruebas, límites, tamaños y capturas. Actualizar instrucciones de compilación, README, CHANGELOG y ROADMAP.
- [x] Verificación completa, auditoría de rama, correcciones probadas, control de archivos públicos y publicación. Después de verificar la publicación registrar el hash de implementación, volver a publicar y confirmar sincronización.
