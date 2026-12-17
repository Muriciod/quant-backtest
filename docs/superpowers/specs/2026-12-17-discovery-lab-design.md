# Quant Terminal 0.27.0 · Diseño de Discovery Lab

Software de escritorio Windows x64 para investigación cuantitativa local. Base verificada `b3302ea` del 17 de diciembre de 2026 UTC. El usuario autorizó el diseño e implementación autónomos de la exploración offline y de la validación interna. Las elecciones técnicas de este documento son de implementación. La decisión científica de confirmación permanece bloqueada.

## Experiencia

La persona abre la aplicación, entra a **Discovery Lab** y elige entre un ejercicio sintético configurable y la réplica de ASD-01 con sus archivos locales verificados. Ve el universo, los períodos, el objetivo, las reglas y los límites de costo y riesgo antes de pulsar Iniciar. La aplicación trabaja en segundo plano mientras está abierta. No depende de Codex, Python instalado, red, servicios ni cuentas. Al salir detiene sus trabajadores y deja una investigación inconclusa recuperable sin reanudarla automáticamente.

- Configuración con los perfiles Ahorro, Equilibrado, Intensivo y Personalizado. Estimación prudente según CPU, memoria disponible, disco y pruebas previstas.
- Investigación con estado, avance, actividad real, tiempo, recursos, pausa, reanudación y detención. La tabla separa ensayos internos, pruebas exteriores y motivos. Ninguna acción de presentación interviene en la selección.
- Detalle con objetivo, observables, reglas, importancia, ajuste, comparadores, curvas de capital y caídas, distribución, operaciones, costos y limitaciones por ventana. Explicaciones basadas en los valores obtenidos. Estadísticas del procedimiento completo.
- Historial permanente de campañas locales con errores, exclusiones y casos sin candidatos. Repetir crea una campaña vinculada con parámetros y huellas comprobados. La exportación es local.
- Mismos temas, modos, navegación, glosario y foco de teclado que 0.26.0. En Simple se prioriza explicar qué se midió y por qué se descartó. La pantalla muestra cifras reales y conserva la identificación de datos sintéticos. Ningún incentivo visual a insistir.

## Decisiones de arquitectura

1. Reutilizar el puente WebView2, los controles y gráficos de Quant Terminal, el lector de velas, el motor spot, sus costos, sus controles de saldo, las métricas y los bloques de remuestreo. El agente y su diario están ligados al reloj sintético y a decisiones de cartera de 0.26.0. Mantenerlos aislados. Una aplicación web con servidor o un proceso permanente añadiría superficie de acceso sin resolver una necesidad.
2. Un módulo local propio coordina trabajadores `spawn` acotados, uno por evaluación concurrente, con SQLite y un solo escritor. Un hilo de coordinación deja libre la ventana. Cada ensayo usa una gramática cerrada y un panel alineado. El controlador conserva los identificadores, versiones, semillas, presupuesto, huellas y estados íntegros. Prohibido cargar código de configuraciones o modelos serializados por terceros.
3. scikit-learn para modelos compatibles y una grilla finita determinista. Optuna ofrece búsqueda adaptativa y almacenamiento, pero el primer espacio cabe en una grilla y requiere reproducir el orden bajo interrupciones y paralelismo. Se evita instalar un segundo motor de boosting. Histórico limitado a la especificación registrada en [ASD-01](../../protocolo-asd-01.md). En sintéticos se pueden comparar otras configuraciones permitidas.
4. Primero controles sintéticos de causalidad, costos, selección anidada, fallos y recuperación. Luego inventario, sin cruces de OI-01. Solo si se verifican los datos y los controles técnicos, ejecutar el piloto exploratorio. La escasez de réplicas de calibración mantiene bloqueada toda promoción. No cambiar el espacio si no hay candidatos.
5. Compilar y probar la aplicación real en perfiles aislados. Conservar distribuciones anteriores, excluir historiales, cachés y binarios del control de versiones. Publicar protocolo, pruebas e informe con cifras agregadas y una selección de capturas sin rutas personales.

## Aceptación

Obtener un resultado reproducible, aunque sea vacío. Comparar predicciones previas al alterar el futuro, verificar la purga de etiquetas y el aislamiento de ventanas, conciliar costos, comprobar que un ensayo completado no se repite al reanudar y que el ejecutable recupera el último corte íntegro. Revisar tres resoluciones, ambos temas y ambos niveles de experiencia. Excluir 2025, eventos y controles de OI-01, pilotos L2, capturas nuevas y cualquier vía de negociación. No publicar archivos con series ni usar datos sin autorización.
