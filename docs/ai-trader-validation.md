# Validación técnica del Agente IA · 0.26.0

[Informe y capturas](informe-0.26.0.md) · [Guía](ai-trader-user-guide.md) · [Cálculos y límites](ai-trader-architecture.md) · [Reproducir las pruebas](quant-terminal-build.md)

**Alcance.** Se comprobó si la aplicación puede simular, explicar y conservar decisiones sin intervención continua, respetando la disponibilidad de la información y los límites de la cuenta. No se midió una ventaja predictiva o económica en mercados reales. No se buscó una combinación favorable de estrategia, semilla o parámetros.

## Base y pruebas automáticas

Antes de modificar la versión 0.25.0 se ejecutó `.\.venv\Scripts\python.exe -m pytest -q` sobre `53c2fb05f86f0cd00be47d2b9d736c566f62bd1a`. Pasaron las 660 pruebas originales. Se conservaron sus archivos sin cambios. La batería de 0.26.0 alcanzó **838 aprobadas**, 178 adicionales, sin exigir conexión a Binance.

| Pruebas nuevas | Casos | Qué se contrastó |
|---|---:|---|
| [Mercado y políticas](../tests/test_agent_market.py) | 48 | Prefijos idénticos con futuros distintos, disponibilidad, indicadores, temporalidades pendientes, semilla, calidad por activo, datos ausentes, relojes, origen sintético y probabilidades |
| [Economía y riesgo](../tests/test_agent_execution.py) | 60 | Ambos sentidos, PnL y costos calculados independientemente, financiación, barreras, saltos, doble toque, cantidad, exposición, pérdida, límites y parámetros inválidos |
| [Sesión y diario](../tests/test_agent_session.py) | 37 | Orden de aperturas y cierres, esperas, rechazos, duplicados, latencia, fallos, corrupción de índices y contenido, exportación causal, continuidad e indicadores de resultados |
| [Control desde la ventana](../tests/test_agent_runtime.py) | 24 | Doble inicio simultáneo, reloj, pausa y parada, configuración y selección de fuente, errores de almacenamiento y motor, archivo y recuperación |
| [Distribución](../tests/test_agent_distribution.py) | 9 | Identidad de versión, archivos prohibidos y lista cerrada de importaciones directas del agente |

Se modificaron precios futuros en pruebas para comprobar que una apertura no depende del máximo o mínimo que todavía no existe. Los ensayos de ejecución comprueban retrocesos con pérdida, posiciones cortas, salida pendiente sin capacidad y liquidación tras un salto. La interfaz distingue la señal inicial de la ejecución y, en el histórico, del resultado posterior.

## Demostración del modelo estadístico

El ajuste, la recalibración y la evaluación usan **tres corrientes sintéticas distintas** de 2.400 observaciones cada una. La demostración usa otras semillas. La versión 1.0 estima el evento binario de que el próximo cierre de un minuto sea mayor que el actual. El intercepto y los coeficientes finales para las entradas escaladas de uno y tres minutos fueron aproximadamente `0,01614250`, `0,19179910` y `0,01030681`.

En `test-26` el error cuadrático medio de las probabilidades, o Brier, fue **0,243019**. Se muestran todos los intervalos. El límite inferior está incluido y el superior excluido.

| Probabilidad estimada | Casos | Media pronosticada | Proporción de subidas |
|---|---:|---:|---:|
| 0–20 % | 1 | 17,478 % | 0,000 % |
| 20–40 % | 112 | 35,354 % | 40,179 % |
| 40–60 % | 2.148 | 50,255 % | 49,721 % |
| 60–80 % | 139 | 64,835 % | 64,029 % |
| 80–100 % | 0 | — | — |

La dependencia temporal dentro de cada trayectoria, la concentración alrededor de 0,5 y la ausencia de ejemplos en el extremo superior limitan lo que se puede concluir. Las cuatro familias de trayectorias comparten el mismo generador en las tres particiones. No se puede extrapolar a otros procesos, atribuir una tasa de aciertos de operaciones a esos porcentajes ni interpretar el Brier como una evaluación del resultado neto.

## Ensayo acelerado y reproducibilidad

[El ensayo](../qa/agent_stress.py) fija cinco casos antes de ejecutarlos. Se hicieron cuatro pasadas, cada una de **12.962 minutos y 64.810 velas** después de preparar 72 minutos por activo y caso. Se invocó el mismo `Session.step` que usa el EXE, de forma consecutiva sin la espera de reproducción. El capital fue de 10.000 USDT virtuales, la semilla 26 y el resto de parámetros tomó los valores iniciales salvo lo indicado.

| Caso | Minutos | Cierres | Con pérdida | Rechazos | PnL neto virtual |
|---|---:|---:|---:|---:|---:|
| Reglas, mixto, tamaño 0,5 % | 10.080 | 1.924 | 668 | 3.495 | +261,924972 |
| Logística, volátil, tamaño 1 %, latencia adicional de 2 min | 1.440 | 337 | 219 | 254 | −48,978459 |
| Reglas, sin movimiento | 720 | 0 | 0 | 0 | 0 |
| Reglas, mixto, comisión 100 pb por lado | 720 | 0 | 0 | 860 | 0 |
| Reglas, mixto, parada al segundo minuto | 2 | 1 | 1 | 1 | −1,224709 |

Son controles de software con distinta exposición, duración y entorno. **No permiten comparar económicamente los motores.** La prueba sin movimiento registró 3.600 esperas de mercado. En el último caso el rechazo corresponde a la cancelación de una entrada pendiente al detener. Las dos sesiones extensas incluyen financiación firmada, aproximadamente +0,109491 y +0,019831 USDT ficticios.

Se conciliaron cada corte y cada cierre con tolerancia absoluta inferior a `10⁻²²` para importes y razones. Se comprobaron los identificadores únicos, el avance exacto de 60.000 ms, el saldo inicial más PnL realizado y abierto, la caída desde máximos, el desglose de costos, el recuento de rechazos y el tamaño de la distribución. Al volver a leer se validaron las secuencias y la cadena, se comparó el último registro con el estado en memoria y se contrastó la curva con la cuenta final.

Para reproducir la comparación se usa SHA-256 de los eventos y de la cuenta de todos los cortes, incluido el de parada, con claves ordenadas. No se incluye el ID aleatorio ni la hora del sistema. La huella criptográfica del diario individual sí depende de su identidad. Las cuatro pasadas coincidieron en cada una de estas huellas de comparación.

| Caso | Huella de decisiones y cuenta |
|---|---|
| Semana | `9893d689db213c684900ceb49f6745889992419173d36579f516149cf40ba976` |
| Estadístico | `21edf7608aea643807200a7d2811a867ff989d2ecd5d15709caef2d956a865a0` |
| Sin entradas | `e486c5f72f58242040da5fe43c06c55946b6917407f7f5af6fed09b4e2cbff85` |
| Rechazos | `7c97535f2b11169137ce965464e8bf24b51e8882842a64a5906a2d27d02e5249` |
| Parada con pérdida | `51f605a53754cb2cebde369604db80c99de024b568ab8ebdd7d6338cb56dbd9e` |

En la **última pasada de siete días simulados**, la ejecución del motor y la conciliación demoraron 68,169 s de reloj y 16,844 s de CPU. La lectura y verificación adicional demoró 3,287 s. El proceso de pruebas muestreó entre 34,82 y 43,86 MiB de memoria residente. El archivo cerrado ocupó 49.106.944 bytes para 10.082 cortes, con 45.404.371 bytes de carga comprimida. Se muestreó al comienzo, cada 360 minutos y al final. No son máximos continuos ni incluyen la ventana y sus procesos auxiliares.

## Tres ciclos de revisión de la aplicación

### 1. Integración, contabilidad y fallos

Se abrió la ventana Windows en perfiles nuevos. [El recorrido de integración](../qa/agent.py) comprobó la guía, la cancelación de la captura pública, el bloqueo del modo prospectivo en pantalla y en el puente, el inicio doble, la navegación por cinco activos, los intervalos pendientes, el zoom, el desplazamiento y el teclado. Se comparó el identificador y el número de corte al pausar y reanudar. Se detuvo la simulación desde otra sección. Se verificó la cadena en el diálogo contra SQLite y el número de eventos de JSON contra CSV, además de los cierres y la suma del neto.

En el [recorrido del diario largo](../qa/agent.py) se abrió en el EXE una [sesión estadística con pérdida](quant-terminal/agente/sesion-con-perdida.png) preparada por el motor en un perfil aislado. Se cotejaron 1.442 cortes y las 7.983 filas de CSV con sus eventos JSON en orden. Se paginaron los rechazos y el historial y se abrió el gráfico y la explicación de una pérdida. La huella se conservó tras crear otra sesión.

Esta comprobación cubre una corrección del exportador. En una versión preliminar se repetía el resultado en dos entradas que compartían vela con su salida. El CSV corregido incluye exactamente 337 identificadores únicos con neto, únicamente en la fila de salida. Su suma coincide con el realizado a la precisión de la cuenta. El diario original ya tenía un resultado por cierre. Si se usó esa versión preliminar, se puede generar otro CSV desde **Sesiones**.

También se reprodujo un caso límite en que un segundo corto virtual habría dejado −3,4955015996 USDT disponibles por el costo de abrir. El control corregido rechaza ese intento y acepta el que deja saldo suficiente. Con la ventana se comprobó el [límite por activo](quant-terminal/agente/limite-con-costos.png) al solicitar un 10 % del capital con un tope del 10 % y comisión positiva. La propuesta se rechazó con cero posiciones y sin modificar el saldo.

Para comprobar un fallo reproducible se instaló un disparador **solo en la base temporal de prueba** que rechazaba la escritura desde el corte 2. La interfaz mostró el error y conservó la cuenta y el gráfico del corte 1. Se comprobó que no podía reanudar ese motor y que era posible abrir una nueva sesión independiente. Se probó la lectura del historial sin exponer velas posteriores a la señal.

[El ensayo de Observador](../qa/agent_observer.py) se ejecutó desde fuentes con [transporte controlado](../qa/fake_live.py). Se comprobó la huella de operaciones, el precio, la tasa indicativa, el interés abierto, [el rechazo de un libro recibido recientemente pero con ocho segundos de retraso en origen](quant-terminal/agente/libro-atrasado.png), la pérdida de sincronía solo en BTC mientras ETH continuaba, el estado sin cobertura y el fin de los datos al detener. Las pruebas de reloj cubren el instante de vencimiento y el microsegundo siguiente, además de un retroceso del reloj tras la publicación. El mismo identificador de captura sobrevivió a los cambios entre las dos vistas. No se creó un diario económico. También se ejecutó [el recorrido previo del monitor](../qa/test_live_window.py). **No se probó el servicio externo en vivo.** Se evitó usar una conexión, un libro o una transacción reales para evaluar el agente.

### 2. Uso, presentación y accesibilidad

Se inició la aplicación compilada, con su propio control WebView2. Playwright se conectó temporalmente al proceso de QA por bucle local. Se emularon las dimensiones del contenido a 1366 × 768, 1920 × 1080 y 2560 × 1440, cada una al 100 %, 125 % y 150 %. Las capturas PNG usan píxeles CSS. Se usaron tanto la presentación predeterminada como la combinación de texto grande y alto contraste.

| Recorrido del agente | Estados | Combinaciones por estado | Perfiles | Capturas medidas |
|---|---:|---:|---:|---:|
| Integración | 6 | 9 | 2 | 108 |
| Visual | 20 | 9 | 2 | 360 |
| Sesión larga y límite por activo | 2 | 9 | 2 | 36 |
| Total | 28 | 9 | 2 | 504 |

Se revisaron en las vistas medidas los anchos de paneles, nombres de controles, recortes horizontales y proporciones de lienzos frente a la densidad. Se comprobó el movimiento con y sin reducción, los modos simple y avanzado, ambos temas y los diálogos con desplazamiento. Las mediciones no notificaron desbordamientos en los elementos inspeccionados ni errores de JavaScript. La revisión manual de las imágenes incluyó una pérdida por stop, una propuesta rechazada, el diario y un fallo real de escritura provocado por QA.

Entre las correcciones quedaron la escala al cambiar rápido de densidad sin modificar el tamaño lógico, la lectura de las tarjetas de sesión en ventanas estrechas, las marcas de operaciones de una sola vela, el último punto de curvas largas, el gráfico al corte confirmado después de un error y los avisos de otra sesión. Las imágenes seleccionadas provienen de las ventanas de QA sin retoques. La prueba no equivale a usar nueve monitores físicos o certificar todos los lectores de pantalla.

### 3. Estabilidad, recuperación y distribución

[La verificación de ventana](../qa/agent_window.py) arrancó primero 0.25.0 con perfil temporal, cambió al tema claro y al modo avanzado y luego abrió 0.26.0 con el mismo perfil. Se conservaron ambas preferencias. Durante una demostración logística volátil a 30 min/s se minimizó la ventana nativa y se midió el avance consultando las secuencias ya confirmadas en SQLite.

| Medición de la prueba de minimización | Observado |
|---|---:|
| Secuencia confirmada al minimizar y antes de restaurar | 34 → 214 |
| Minutos simulados mientras estaba minimizada | 180 |
| Tiempo real del intervalo | 9,250 s |
| CPU del proceso principal en ese intervalo | 0,656 s |
| Memoria residente del proceso principal, al principio y al final | 138,70 → 146,15 MiB |
| Cierres al confirmar la salida de la ventana | 55 |
| Procesos hijos aún activos tras cerrar | 0 de 6 |

Se midió el proceso principal. Los auxiliares de WebView2 consumen recursos adicionales. La velocidad de configuración es un límite y puede variar con el equipo. El primer intento de cierre se canceló y se confirmaron nuevos minutos. En el segundo se aceptó la parada, se conciliaron las posiciones y se verificó el diario.

Se terminó después una instancia temporal con una posición abierta y se volvió a iniciar el EXE. Los tres cortes confirmados seguían íntegros. La posición apareció congelada como último corte guardado. La ventana nueva empezó detenida. Al crear otra demostración se verificaron cuenta independiente, ausencia de posiciones heredadas y conservación de la huella de la sesión interrumpida.

[La prueba portable](../qa/portable.py) contrastó la suma SHA-256, las rutas de las entradas y la integridad del ZIP. Se extrajo fuera del proyecto a una ubicación con espacios. Con solo Windows y System32 en PATH se abrió la aplicación y se ejecutó el modelo logístico sobre el escenario volátil antes de señalar ninguna carpeta externa. Se completaron 19 cierres en esa prueba interactiva. La segunda apertura no reanudó el agente y permitió ver el gráfico de una operación almacenada. También se comprobaron la demostración previa, la biblioteca local, el selector nativo de carpetas, las preferencias y el restablecimiento.

[El inicio nativo sin depuración](../qa/native.py) encontró la ventana en 1,33 s y midió 134,4 MiB de memoria residente del proceso principal tras cargar. No encontró intérpretes Python hijos, puertos TCP en escucha ni procesos hijos activos al salir. Las mediciones corresponden a este equipo y perfil temporal.

Como comprobación adicional se solicitó a Windows la apertura predeterminada de `dist\QuantTerminal\QuantTerminal.exe` mediante `os.startfile`, la misma acción del Explorador que se activa por doble clic. La ventana maximizada apareció en 1,12 s. Se comprobó su título y que se cerraran los seis auxiliares. No se simuló el movimiento físico del ratón en el Explorador.

[El recorrido de regresión de 0.25.0](../qa/exercise.py) se ejecutó contra el EXE de `dist`. Se probaron la búsqueda y el glosario, el gráfico, las capas, el avance causal, la ausencia de interpolación, el bloqueo de una fecha de 2025, la huella de operaciones, el mapa L2 y la falta de sincronía. También pasaron las dos simulaciones de ejemplo, la consulta documental de OI-01 y L2I-01, siete figuras, cuatro paneles, el inventario de fuentes y la cancelación del acceso público. Las vistas históricas se limitaron a consultar las coberturas existentes anteriores a la reserva. No se recalculó ningún resultado de investigación.

## Interpretación y límites

Las simulaciones no evalúan predicción real. Una sesión breve no demuestra una ventaja, incluso si termina con beneficio. Los tiempos de ejecución y consumo difieren entre equipos. La prueba de interrupción abarca confirmaciones de SQLite y terminación del proceso, sin simular todos los modos de fallo físico de almacenamiento. La protección de integridad es local. La salida no está garantizada cuando falta liquidez.

Para habilitar alguna vez una evaluación económica prospectiva harían falta las condiciones de [investigación](research-policy.md), [calibración](statistical-calibration.md) y [separación de fuentes](ai-trader-architecture.md). No hubo acceso a 2025, estudio de retornos posteriores de OI-01, reactivación de hipótesis ni campaña L2I-01.
