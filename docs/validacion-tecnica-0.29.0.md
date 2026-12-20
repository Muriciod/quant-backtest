# Quant Terminal 0.29.0 · Validación técnica en Windows

20 de diciembre de 2026 UTC. La [receta de ASD-03](../quant_terminal/discovery/adaptive/recipe.json) y las tres puertas publicadas fijaron el alcance antes del trabajo correspondiente. Esta página trata del producto y de sus pruebas. La primaria y la réplica históricas siguen sin iniciarse.

## Base y entorno

Se partió de `main`, [8acc7bb](https://github.com/Muriciod/quant-backtest/commit/8acc7bb3dab73eddc40f1dd0d65a66b353891cb6), sin cambios ajenos. Windows x64, versión de sistema 10.0.26300, CPython 3.11.8, 8 núcleos físicos, 16 lógicos y 31,92 GiB de RAM. Se usaron los entornos locales de pruebas y de [compilación](quant-terminal-build.md) con versiones fijadas.

La primera ejecución en el entorno restringido dio 70 fallos. En Windows hubo 64. Las pruebas de enlaces duros necesitan una carpeta que permita crearlos. Además, un repositorio Git vacío en la raíz del perfil incluía las ubicaciones privadas y activaba correctamente el bloqueo. Con autorización específica se conservó ese repositorio como respaldo fuera del árbol de trabajo. Coincidieron los 18 archivos y no había objetos, referencias, remotos ni archivos indexados. Sin modificar el Git del proyecto ni rebajar el bloqueo, las 1.103 pruebas de la base pasaron en 101,10 s. También pasaron con una carpeta temporal aislada en 110,05 s.

## Ciclo 1 · Datos, causalidad y contabilidad

- [Motor](../tests/test_adaptive_engine.py), [fuentes](../tests/test_adaptive_inputs.py) y [adquisición opcional](../tests/test_adaptive_optional.py). Alterar el futuro conserva el pasado. Se probaron cuatro horas completas en UTC, alineación de contexto, VWAP, purga de 26 horas, huecos, marcas, meses mezclados, firmas, límites y entradas inválidas. Los controles de fechas excluidas usan datos inventados.
- El [verificador independiente](../quant_terminal/discovery/adaptive/audit.py) reconstruye posiciones, caja, marca, riesgo disponible, barreras y pagos sin llamar al predictor ni al simulador. Usa 48 cifras y tolerancia de 10⁻¹⁶ USDT. Se contrastaron ambos sentidos, igualdad de umbrales, volatilidad nula, orden inverso, saltos, exposición bruta y frenos con casos calculados de antemano.
- Los [originales habilitados](preflight-asd-03.md) solo se comprobaron sin etiquetas. El programa vuelve a contrastar sus bytes al iniciar o reanudar. No se intentó abrir archivos protegidos para probar las exclusiones.

## Ciclo 2 · Búsqueda y recuperación

Las pruebas de [búsqueda](../tests/test_adaptive_search.py), [ejecución](../tests/test_adaptive_runtime.py), [calibración](../tests/test_adaptive_calibration.py) e [informe](../tests/test_adaptive_report.py) incluyen gramática, lotes incompletos, orden de llegada, selección sin exterior, actividad insuficiente, efectivo, señales débiles y fuertes, límites de CPU, pared, RAM, disco, intentos y tiempo máximo por tarea. La [validación sintética formal](validacion-asd-03.md) es anterior al inventario de mercado. La prueba del EXE y la de los estimadores no aumentan su muestra.

Se corrigió la lectura de vecinos efímeros de SQLite, preservando el rechazo de enlaces. Al verificar durante la ejecución, se leen las cargas por clave para evitar retener un bloqueo de lectura durante toda la descompresión. Un corte anterior a reservar la primaria permite retomar el mismo diario solo si conserva exclusivamente el registro inicial. Se vuelve a asegurar la tabla de órdenes de control y la reserva se escribe con sincronización y renombrado. Un diario que ya despachó trabajo sin reserva válida queda bloqueado. Se verificó con entradas simuladas y lanzamiento sustituido. Un segundo perfil detecta una reserva existente ya en la preparación.

## Comparación técnica de árboles

La selección quedó congelada en el [registro](protocolo-asd-03.md). Para comprobar por separado la compatibilidad se compiló una [prueba aislada](../qa/estimator_probe.py) sin leer datos de mercado. Se hicieron tres repeticiones por método, una matriz normal inventada de 73.000 × 10, objetivo independiente, predicción de 10.800 filas, semilla de datos 28.999, semilla de ajuste 2.903, CPU, un hilo, 20 iteraciones, profundidad dos y 63 intervalos. Cada tiempo abarca ajuste y predicción. Los algoritmos no son idénticos. Esto mide costo técnico en este equipo y no capacidad de predicción.

| Método | Mediana Python | Mediana en EXE de prueba | SHA-256 de las predicciones crudas en ambos |
|---|---:|---:|---|
| Histogramas de scikit-learn 1.8.0 | 63,33 ms | 62,80 ms | `c1b4e2a995aaa886ed878d866dd485a72286bd758992b0e58fa3adf4a66d681c` |
| LightGBM 4.7.0 | 104,50 ms | 101,66 ms | `1779162812c451efc7ab6e22cff339558a9457fb47f15b74a141d2c1f1a599f2` |
| XGBoost 3.2.0 | 118,03 ms | 121,67 ms | `9a767fa91d5915421cd6811b8e45b92e3ef5bcb9ca39c50deef806d190ef0dd8` |

Para Python 3.11 se ensayó la rueda compatible de [XGBoost 3.2.0](https://pypi.org/project/xgboost/3.2.0/) (Apache-2.0). La versión 3.4.1 considerada en el registro requiere Python posterior. [LightGBM 4.7.0](https://pypi.org/project/lightgbm/4.7.0/) (MIT) precisó [Narwhals](https://pypi.org/project/narwhals/2.31.0/) y su `VERSION.txt` para identificar la versión en el EXE. Se comprobaron los SHA de PyPI con `pip --require-hashes`, destino aislado y sin caché. PyInstaller 6.22.3 agrupó binarios, datos y metadatos de ambos modelos. Las DLL de LightGBM y XGBoost ocupan 3.888.128 y 143.588.352 bytes. La comparación completa ocupó 788.093.479 bytes fuera del proyecto. El paquete distribuido conserva los estimadores de scikit-learn. No requiere los tres paquetes adicionales ni CUDA.

El mismo candidato de histogramas se verificó también en el flujo real del programa con el escenario ficticio. Estas coincidencias bit a bit se refieren a las versiones y máquina indicadas. Ante diferencias de datos, versiones o huellas en otra máquina, se debe conservar la primera discrepancia.

## Ciclo 3 · Aplicación distribuida

Se construyó dos veces en carpetas sin salidas previas. Se verificó cada recurso de la segunda carpeta contra el ZIP y su archivo SHA-256, 1.035 archivos y 168.867.140 bytes extraídos. El ZIP de 72.786.072 bytes tiene huella `62e4f5bd022db73c153beacc406c3bd12bdb44eb38570e8144b4f920370ae507` y el EXE `0f0ad80ef008d0ffd4b29249fa3a811699680c3b98e81a3619f2d0843e6aa168`. La versión PE y el pie de la ventana indican 0.29.0. El ZIP de 0.28.0 y sus 1.028 archivos coincidieron entre sí antes de reservar la carpeta anterior. Los binarios locales no se suben. Las fechas de la compilación pueden variar. La reproducción comprobada es funcional, sin exigir que el ZIP de dos compilaciones diferentes sea idéntico.

| Prueba | Observación |
|---|---|
| [Arranque nativo](../qa/native.py) | Desde `dist` en 1,51 s con 169,4 MiB de proceso principal y, [tras extraer el ZIP](../qa/portable.py) fuera de OneDrive, en 3,36 s con 169,2 MiB. Sin Python en PATH, sin depuración ni puertos TCP en escucha. Se cerraron los hijos en ambos casos. |
| Dos ventanas | El EXE de `dist` y el del ZIP leyeron simultáneamente 242 ensayos del mismo ejercicio. Se verificó un único coordinador con cuatro trabajadores, 240 confirmaciones antes de abrir y 258 después del cierre. No hubo otro escritor. |
| Cierre de ventana | En la segunda compilación se eligió seguir con 7 de 720 ensayos y se reabrió en 148. La verificación de detalles funcionó con el proceso activo. El avance continuó minimizado y con la ventana cerrada otra vez a los 180 ensayos. Al terminar, los trabajadores ya habían salido. |
| Pausa, cancelación y recuperación | Desde el ZIP se pausó con 7 de 120, se reabrió y terminó el mismo ejercicio. Se detuvo otro a los 3 ensayos con estado definitivo. En la primera compilación se interrumpió el coordinador con dos trabajadores activos. Ambos salieron. La recuperación cargó 30 s de reloj y 90 s CPU adicionales. Hubo 137 despachos frente a 135 en la réplica limpia, con 147 huellas coincidentes. |
| Fuentes y ejercicios | El EXE verificó los 360 registros y habilitó el botón. Se cambió de duración durante la comprobación. Las verificaciones en vuelo se serializan. Ningún recorrido de QA acepta iniciar la primaria ni la réplica histórica. Se probaron los modos ficticios de 15 min y 8 h. |
| Compatibilidad | 43 comprobaciones sobre el informe local ya publicado de ASD-02 con texto grande, contraste reforzado, tema claro, modo avanzado y seis combinaciones de vista. Se cerró el diálogo de reproducción sin iniciarla. |

La [prueba de Windows](../qa/night.py) usa perfiles separados. Se observó la ventana real maximizada con área de documento de 2.560 × 1.369 y escala nativa del 100 %. Se emularon vistas de 1.366 × 768 y 1.920 × 1.080 en WebView2 al 100, 125 y 150 %. Se revisaron tema oscuro y claro, Simple y Avanzado, guía offline, progreso, informe, filtros, descartes, ejemplos, revelación, fondeo, cambios de objetivo, historial y exportación. Se comprobaron nombres de controles, activación por teclado, alineación de Canvas, desbordamientos, estados en texto y colores calculados para texto activo. Se conservaron capturas representativas en privado. La emulación de escala no sustituye probar pantallas físicas con otros DPI, ni se certificó un lector de pantalla.

Para cada recorrido del informe se registraron 47 comprobaciones. La lectura de colores de texto activo sobre fondos calculados a 1.366 × 768 al 100 % dio mínimos de 5,19 a 1 en claro y 6,47 a 1 en oscuro, redondeados hacia abajo. Este control excluye elementos deshabilitados y gráficos de Canvas y SVG. Se inspeccionaron aparte la representación de los gráficos, sus rótulos y los valores numéricos. La ventana no registró errores de consola o JavaScript en los recorridos finales.

El motor de la ventana se puso sin red durante el recorrido con WebView2 y se observaron periódicamente las conexiones del grupo de cálculo. No se observaron conexiones de esos procesos. La instrumentación de interfaz usa un puerto de depuración local transitorio. La apertura nativa se probó aparte, sin ese puerto. No se desconectó la red física del equipo, no se apagó Windows y no se cambió la suspensión. El corte abrupto fue del proceso de QA. Los topes se ejercitaron en pruebas controladas, sin forzar ocho horas de trabajo ni agotar el disco real.

## Recuento independiente

Una vez cerrado el diario, [qa.audit_night](../qa/audit_night.py) procesa los ZIP exclusivamente ficticios de la carpeta local de QA. Comprueba las huellas del diario frente a las cargas exportadas y la elección anterior a cada exterior. Reconstruye los importes desde cantidad, precio de referencia, lado, ejecución adversa, comisión y pagos. Verifica las cadenas decimales del CSV frente a JSON, las cuentas base y adversas, los controles, la posición temporal de cada pago y la conservación de capital. No invoca el simulador.

En la primera prueba completa se conciliaron 2.018 ventanas interiores base, 1.008.147 cierres interiores y 5.342 exteriores base, 1.006.849 cierres adversos y 33.864 de controles entre ambos costos. En el ZIP extraído se conciliaron 338 ventanas interiores, 38.924 cierres interiores y 320 exteriores base, 39.192 adversos y 4.666 de controles. Los tres ejercicios cortos con semilla 2903, tras interrupción, réplica limpia y pausa en el ZIP, dieron la huella `f4b119d51d9109e56bce56a5a4cb008f84f7208f2a42eda42e4fde35e45a5564`.

El [benchmark](../results/discovery-0.29.0/benchmark.json) de ambas compilaciones separa preparación, controles e interiores por corte, elección y exterior, y auditoría final. La segunda completó 735 trabajos en 375,047 s, con 1.096,438 s de CPU acumulada y un pico observado de 2.770,2 MiB. El monitor mide aproximadamente cada 200 ms y puede omitir picos breves. Los 720 ensayos incluyen 71 podas. Coincidieron las 753 huellas conjuntas de propuestas, decisiones y evaluaciones. La conciliación independiente de los 738.803.725 bytes exportados desde `dist` reprodujo los recuentos de la primera prueba completa y la huella `a2d550660f5f0eb3841c70811993e81040685698ec7b942f8cab02759d38d6a6`. Las horas nominales de cómputo restantes no dan derecho a añadir ensayos.

## Regresión y cierre

Se ejecutó `.venv\Scripts\python.exe -m pytest -q --tb=short` en Windows. Los hitos de registro, motor, calibración e inventario aprobaron 1.105, 1.161, 1.249 y 1.263 pruebas. Al comprobar la distribución, 1.263 casos pasaron y uno falló porque el paquete de prueba aún no incluía el módulo nativo de histogramas. Se agregó el recurso al ejemplo mínimo y se exigió también que el empaquetado rechazara la ausencia de la interfaz nocturna. Se acortó la carpeta temporal para respetar los límites de rutas de Windows. El contrato de futuros archivado mantiene su versión 0.28.0 y la aplicación ahora verifica 0.29.0. La biblioteca pasa de 78 a 79 documentos con la guía nocturna.

Después de las correcciones pasaron **1.267 pruebas en 217,85 s**. El conjunto preserva los 1.103 casos de base y suma 164. La prueba de cambio de exterior repitió las 40 propuestas del corte de demostración, huellas de ventanas, controles, puntuaciones y selección con las entradas futuras alteradas. Quedaron pendientes la campaña histórica, su reproducción, la confirmación independiente y la validación en otros equipos.
