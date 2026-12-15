# Quant Backtest 0.25.0 · Quant Terminal

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/4461eec5e0a277759ed0ab273df69d82f5989121) · `4461eec5e0a277759ed0ab273df69d82f5989121` · 660 pruebas aprobadas.

15 de diciembre de 2026 · Windows x64 · Base [0.24.0](https://github.com/Muriciod/quant-backtest/commit/c63e3a41927ba02cdae012f0ef52c536cafcfdc1).

**Para empezar**, abrí `dist\QuantTerminal\QuantTerminal.exe` con doble clic. La bienvenida permite elegir el nivel de detalle, marcar favoritas, localizar el proyecto y probar una simulación sin conexión. [Guía de uso](quant-terminal-user-guide.md) · [Requisitos, licencias, compilación y reproducción de las pruebas](quant-terminal-build.md).

**Decisión científica**. Se mantiene la [pausa de 0.24.0](informe-0.24.0.md). No hay estrategia con ventaja económica confirmada. No se abrió la reserva de 2025, no se calcularon retornos posteriores de OI-01 y L2I-01 sigue pendiente de factibilidad. Se preservaron AGENTS.md, los protocolos, los resultados y las clasificaciones originales. No se hicieron evaluaciones económicas nuevas con históricos, optimizaciones, capturas reales ni cambios de reloj o energía.

![Pantalla de inicio con precios identificados como históricos, accesos y servicios](quant-terminal/inicio.png)

## Qué se integró

La auditoría partió de las 528 pruebas existentes, AGENTS.md, README, ROADMAP, la [auditoría de herramientas](tooling-audit.md), los informes, la [auditoría científica](research-audit.md) y la [matriz de decisión](../results/feasibility-0.24.0/decision_matrix.csv). Se revisaron los módulos de lectura y validación, estrategias, órdenes, ejecución, cartera, contabilidad y métricas, las herramientas de simulación y los estudios de costos, riesgo, remuestreo, potencia, flujo y profundidad. Los análisis archivados se exponen en modo de lectura.

| Área | Qué se puede hacer | Límite |
|---|---|---|
| Inicio | Consultar 48 cierres horarios, favoritas, fuentes locales, monitor, últimos estudios y tres demostraciones recientes | Se indica la fecha del histórico. El inicio no conecta a Binance. |
| Mercado | Seleccionar moneda, intervalo, fecha y hora UTC, acercar, desplazar, inspeccionar con la mira y cambiar capas | Ventanas de hasta 400 velas en la interfaz. Los indicadores son descriptivos. |
| Replay | Reproducir, pausar, volver al inicio, avanzar una vela o cambiar de velocidad | Python entrega solo velas cerradas hasta el corte elegido. Se oculta el interés abierto. |
| Order Flow | Ver huella por precio, POC, delta, CVD, interés abierto disponible, profundidad, mapa, spread, OBI y estado del libro | Dos pilotos distintos. Las órdenes visibles pueden desaparecer. No se identifican liquidaciones ni cancelaciones. |
| Backtesting | Aplicar siete reglas disponibles a los dos ejemplos, configurar capital virtual, importe, parámetros, comisiones y deslizamiento | Se reutilizan `run_backtest` y `calculate_metrics`. La interfaz solo admite ejemplos con huellas conocidas. |
| Investigaciones | Filtrar 37 fichas por activo, versión, familia, tipo, horizonte y estado. Consultar las decisiones y sus fuentes | Las 34 entradas de la auditoría incluyen pruebas técnicas. Las otras tres corresponden a revisiones documentales NO-GO. |
| Datos | Localizar carpetas, ver períodos, fuentes, faltantes y tamaños y comprobar huellas | Catálogo de solo lectura. No se incorporan archivos libres ni se sobrescriben originales. |
| Monitor en vivo | Revisar una demo, confirmar, ver mensajes y calidad, detener y cerrar archivos | BTC y ETH, perfil RESEARCH, 30 o 60 segundos, cuota de 64 MiB por sesión y reserva mínima de 4 GiB. |
| Configuración | Tema, detalle, letras, contraste, movimiento, favoritas, capas, unidades y carpetas | Preferencias en `%LOCALAPPDATA%\QuantTerminal\preferences.json`. Restaurar no borra datasets ni archivos de captura. |

El monitor tiene acceso separado en la barra lateral para distinguir una conexión pública voluntaria de los gráficos históricos. El replay comparte los controles de Mercado. El laboratorio permite cambiar moneda e intervalo mediante dos parejas válidas. No permite inventar otra frecuencia para un archivo ni enviar una ruta al motor.

### Diseño y funcionamiento

- La marca combina una Q abierta con tres barras. [El SVG](../quant_terminal/ui/mark.svg) y [el icono de Windows](../quant_terminal/icon.ico) comparten la misma geometría. [El sistema de estilos](../quant_terminal/ui/00-system.css) usa la tipografía de Windows, cifras tabulares, superficies oscuras neutras, turquesa para acciones y tonos diferenciados para resultados y advertencias.
- El modo simple muestra explicaciones y controles esenciales. El avanzado añade parámetros, tiempos de recepción, calidad y métricas. Los términos subrayados abren ayudas. Hay foco visible, atajos, tema claro, contraste reforzado, tamaño de lectura ampliado y movimiento reducido. Los estados tienen texto además de color.
- La ventana usa pywebview y WebView2. Los scripts, estilos, gráficos y documentos se sirven desde recursos locales en memoria. No se lanza un servidor. La [capa de integración](../quant_terminal/service.py) limita las consultas simultáneas pesadas a dos, valida argumentos en Python y guarda preferencias mediante sustitución atómica. Las vistas descartan respuestas atrasadas.
- Inicio recorre el panel horario comprimido conservando los últimos 48 registros por moneda. Los ZIP de minutos se comprueban al consultar o verificar. Las cachés en memoria tienen tamaño acotado y el visor de flujo descomprime una sesión por vez. La interfaz no genera copias persistentes de las series.
- El recopilador existente recibe una señal de parada y publica el estado a la ventana. Se mantiene en el mismo proceso, con cierre coordinado. Cada demo exige una vista previa antes de iniciar y crea su propia carpeta externa. Se conservan los límites de calidad y el perfil de investigación. El estado desactualizado se señala y se ocultan las puntas sin sincronía.

## Datos y límites de interpretación

Se localizaron y se verificaron por huella **15 conjuntos** en el equipo de trabajo. La identidad de un archivo no significa que tenga cobertura completa ni acredita disponibilidad causal. Los archivos originales siguen donde estaban.

| Fuente | Cobertura y criterio de lectura |
|---|---|
| Perpetuos USDⓈ-M de 0.13.0 | BTC, ETH, NEAR, AVAX y LINK. 17.544 horas por activo en 2023–2024, agregables a 4 h o 1 día. Se leen los campos del perpetuo. El panel horario no separa el volumen agresor. |
| Velas de 0.15.0 | 1, 5 y 15 minutos de noviembre de 2023 a enero de 2024. 23 archivos, 459 sesiones. Se respeta el hueco de BTC del 10 de noviembre y la reparación registrada del 14 para los otros cuatro activos. |
| Interés abierto de 0.22.0 | 3.654 ZIP, 1.051.120 observaciones válidas según inventario. Cantidad abierta con demora supuesta de 30 minutos en inspección. Sin interpolación, sin valor nominal como sustituto y sin etiquetas posteriores. |
| Huella de 0.14.0 | Sesiones aisladas del 3 y 6 de febrero de 2024, cinco activos, 1/5/15 minutos. Se concilian volumen y POC por vela. La demora de OI de 5 minutos es un supuesto del piloto y el spread posterior se identifica como tal. |
| Libro L2 de 0.17.0 | Piloto externo de Tardis. Primeros diez minutos del 1 de junio de 2024 en BTC y ETH. 599 de 600 cortes por activo con puntas. Las zonas sin mapa o sin profundidad bilateral se dejan vacías. |
| Contado de BTC y ETH | Ocho grupos, 206 CSV admisibles distribuidos en 15 min, 1 h, 4 h y 1 día. Se descartan antes de leer los tramos que abarcan 2025. Los días solapados se cuentan una sola vez por grupo. Solo inventario y verificación. |
| Ejemplos | ETH horario de 105 velas y BTC diario de 8 velas. Precios ficticios incluidos en la distribución. |

La EMA 20 usa el primer cierre como semilla y se muestra después de 20 velas consecutivas. El VWAP divide volumen cotizado por volumen base acumulados desde medianoche UTC. Delta y CVD requieren volumen por lado agresor. La capa de financiación muestra la última tasa pagada dentro de cada vela cuando se dispone de ella. Los huecos no se rellenan. La fecha mostrada identifica la apertura de una vela ya cerrada.

La biblioteca contiene 24 informes, 20 protocolos, 23 guías y anexos, siete gráficos SVG y cuatro referencias a paneles HTML. Dos paneles están incluidos. Los de cobertura y financiación y de absorción del flujo se abren únicamente si los archivos locales coinciden con el material autorizado. La guía y las fichas funcionan sin históricos.

## Verificación

Equipo de prueba con Windows 11 Pro x64, compilación 26300, WebView2 158.0.4370.61 y CPython 3.11.8 para el empaquetado. La verificación del EXE se hizo desde una carpeta distinta, sin el entorno virtual ni Python en PATH.

| Comprobación | Resultado |
|---|---|
| Regresión y pruebas nuevas | 528 originales aprobadas antes de desarrollar y repetidas por separado. 132 nuevas. **660 aprobadas** en conjunto. Validación de sintaxis de JavaScript y comprobación de dependencias aprobadas. |
| Inicio nativo | Ventana maximizada, versión 0.25.0 y ejecutable gráfico PE x64. En una apertura, 1,20 s hasta detectar la ventana y 126,7 MiB de memoria residente del proceso principal a los cuatro segundos. Excluye procesos de WebView2. No es un benchmark ni tiempo hasta completar todas las lecturas. |
| ZIP extraído | Huella, integridad, carpeta temporal con espacios, bienvenida, demostración y biblioteca sin proyecto. Selector de carpetas, cancelación, restauración de tamaño, redimensionamiento y maximización reales. Persistencia tras reiniciar y restauración de preferencias. |
| Contenido | 840 archivos idénticos entre carpeta y ZIP. 27 recursos de interfaz e icono coincidentes con sus fuentes. El icono de 32 × 32 extraído por Windows coincidió píxel por píxel. Sin rutas literales del equipo de desarrollo en la comprobación de archivos. |
| Mercado y datos | 15 verificaciones locales y 60 consultas descriptivas sobre cinco activos, seis intervalos y dos modos. Se comprobaron la coincidencia del cierre en el corte, la ocultación de OI, el hueco de BTC y el rechazo de 2025. También se probaron fuentes ausentes, huellas alteradas y rutas no autorizadas. |
| Simulaciones | ETH de demostración, una operación cerrada y −362,45 USDT ficticios netos. BTC de demostración, +276,31 USDT ficticios y una posición abierta. Las estadísticas que requieren cierres no muestran ceros artificiales. Se comprobó el rechazo de una posición sin margen para la comisión. |
| Interacción | F1, Ctrl+K, Esc, glosario, cambio de activo, zoom, desplazamiento, mira, capas, pantalla ampliada, paso, reinicio, velocidad, pausa, cambio de sesión, POC, segundo sin libro, búsqueda, filtros, siete SVG y cuatro paneles HTML. |
| Monitor | Se abrió y canceló la vista previa en el EXE. Desde las fuentes se recorrieron dos sesiones con transporte sintético y red bloqueada, pérdida de sincronía, parada manual y cierre con el monitor activo. Cada sesión dejó dos registros de fin, sin archivos parciales ni errores de secuencia. |
| Cierre normal | Sin puertos TCP en escucha en la comprobación de arranque sin depuración. El proceso y sus hijos terminaron al cerrar la ventana. |
| Recompilación independiente | Se exportaron con `git archive` las fuentes y referencias necesarias del commit publicado a una carpeta temporal sin históricos. Se repitieron el arranque nativo, la extracción del ZIP, la demostración sin proyecto, la selección de datos, el cierre y la reapertura. Los nombres de los 840 archivos coincidieron. El EXE y `base_library.zip` difirieron en bytes, por lo que las huellas de abajo identifican únicamente la distribución entregada. |

### Revisión visual

Se capturaron **270 vistas del ejecutable**. Se combinaron 1366 × 768, 1920 × 1080 y 2560 × 1440 con 100 %, 125 % y 150 %. En cada combinación se registraron 17 vistas del recorrido general y 13 del recorrido con texto ampliado y contraste alto. Se revisaron visualmente las pantallas principales y se midieron todos los casos. Los controles automatizados no encontraron desbordes en los contenedores revisados, controles fuera del ancho, etiquetas ausentes ni desajustes de lienzo superiores a la tolerancia. Se corrigieron la posición de los controles de replay, el ancho de la barra lateral, la hora del libro y las colisiones de etiquetas en los ejes.

Los PNG corresponden al contenido de WebView2 en la ventana de escritorio. Las densidades se emularon sin cambiar el escalado de Windows. El recorrido anterior se puede repetir con las [instrucciones de QA](quant-terminal-build.md). La evidencia completa queda fuera de Git y de OneDrive bajo `%USERPROFILE%\QuantBacktest\QuantTerminal-QA\0.25.0\revision` y `accesibilidad`. Las imágenes con rutas personales o con el mapa del piloto externo se mantienen allí.

| Bienvenida | Mercado |
|---|---|
| [![Bienvenida con nivel y favoritas](quant-terminal/bienvenida.png)](quant-terminal/bienvenida.png) | [![Mercado con EMA y VWAP](quant-terminal/mercado.png)](quant-terminal/mercado.png) |
| **Operaciones ejecutadas** | **Laboratorio con precios sintéticos** |
| [![Huella por precio y CVD](quant-terminal/flujo.png)](quant-terminal/flujo.png) | [![Resultado de una simulación](quant-terminal/simulacion.png)](quant-terminal/simulacion.png) |

[Consulta de las investigaciones en la aplicación](quant-terminal/investigaciones.png)

## Archivos entregados

| Ruta local relativa | Tamaño | SHA-256 |
|---|---:|---|
| `dist\QuantTerminal\` | 79.205.523 bytes · 75,54 MiB | 840 archivos |
| `dist\QuantTerminal\QuantTerminal.exe` | 12.001.276 bytes | `bfab54ce2f1c2f2cc8de920c66cc1905859ca6fd81bb2bf01376ecff9cae04b1` |
| `dist\QuantTerminal-0.25.0-windows-x64.zip` | 36.200.626 bytes · 34,52 MiB | `3e85e84d7a5115614e57602aa879907d7255379a3ac58cb40d6a498615c9fe69` |

El ZIP tiene un archivo `.sha256` adjunto. El EXE requiere la carpeta `_internal` de la misma compilación. Git contiene las fuentes y la selección de imágenes. Los binarios y las series de mercado quedan fuera del repositorio.

## Limitaciones y próximos pasos

- Se verificó el producto en un equipo Windows 11 x64. Faltan una segunda instalación física, cambios de monitor con distintas escalas nativas y una revisión con lector de pantalla. La aplicación está sin firmar y requiere WebView2 Runtime y .NET Framework 4.6.2 o posterior.
- PyInstaller informó dos importaciones opcionales ausentes, `pycparser.lextab` y `pycparser.yacctab`. La versión fijada de pycparser no distribuye esas tablas. La comprobación de dependencias y los recorridos del ejecutable pasaron.
- El monitor no se probó contra Binance en vivo. Su disponibilidad externa y la calidad temporal de una captura real siguen sin verificarse. No se autorizó una prueba de mercado ni una campaña prospectiva.
- Persisten los huecos y los límites de las fuentes. Los históricos se localizan por sus estructuras y huellas conocidas. La verificación de los pilotos comprueba sus visores derivados, sin volver a auditar los originales.
- El próximo paso de producto es comprobar la misma distribución en otro equipo y recoger observaciones de uso con el modo simple. La reapertura de investigación sigue sujeta a la [política vigente](research-policy.md).
