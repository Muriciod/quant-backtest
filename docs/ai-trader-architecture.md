# Arquitectura del Agente IA · 0.26.0

[Guía de uso](ai-trader-user-guide.md) · [Validación](ai-trader-validation.md) · [Política científica](research-policy.md)

## Separación entre fuentes, decisiones y ejecución

La ventana de Quant Terminal usa el puente local de [service.py](../quant_terminal/service.py) y el hilo de [AgentRuntime](../quant_terminal/agent/runtime.py). Python es propietario del reloj, la cuenta y el diario. WebView2 solicita instantáneas y envía comandos limitados. Minimizar, cambiar de página o cambiar el tema no genera decisiones. El proceso termina con la aplicación.

| Modalidad | Datos | Evaluación | Límite efectivo |
|---|---|---|---|
| Demostración | Generador reproducible por semilla, sin archivos de mercado | Reglas o regresión logística y cartera virtual | `agent_start` solo acepta `mode=demo` y una configuración validada. El motor de ejecución exige fuente sintética. |
| Observador | Lectura de la captura pública manual de 0.25.0 | Variables descriptivas con su disponibilidad | No existe una ruta de Observador a la cartera o al modelo. Los datos pierden validez al detener o perder la captura. |
| Paper Trading sobre precios reales | Sin proveedor autorizado | Pendiente de habilitación científica | El puente rechaza el inicio. No existen credenciales, adaptador de órdenes ni interruptor oculto para habilitarlo. |

`MarketDataProvider → MarketScanner → FeatureEngine → MarketContext → DecisionEngine → estimación económica → RiskManager → PaperExecutionEngine → PositionManager → VirtualPortfolio → TradeJournal → PerformanceAnalytics` resume las responsabilidades. La misma clase de ejecución calcula las estimaciones previas y, únicamente después de la aprobación del riesgo, construye la posición. Las estadísticas se actualizan incrementalmente. La interfaz solo recibe cortes confirmados.

## Reutilización y cambios

| Responsabilidad | Componentes y fronteras |
|---|---|
| Adquisición y contexto | [market.py](../quant_terminal/agent/market.py) implementa el proveedor, el escáner, los marcos y el contexto. Reutiliza `Candle`, `Structure`, el acumulador de VWAP de sesión y los extremos previos de `Donchian.observe`. El motor histórico conserva sus reglas de calendario y ejecución. |
| Política | [models.py](../quant_terminal/agent/models.py) define el protocolo `DecisionEngine` y una `Proposal`. El motor recibe un contexto sintético, sin cuenta, rutas de archivos, identificadores de credenciales ni funciones de ejecución. Los valores son de solo lectura y los marcos se copian antes de la llamada. |
| Orquestación | [session.py](../quant_terminal/agent/session.py) interpreta propuestas, verifica su coherencia, mantiene la cola pendiente y ordena cada apertura y cierre. Una decisión de entrada no puede fijar cantidad, precio de ejecución ni límites. |
| Costos y riesgo | [execution.py](../quant_terminal/agent/execution.py) usa `ExecutionCosts`, `evaluate_entry`, `LinearPosition` y el contexto contable Decimal del motor. Añade reservas por posición, exposición simultánea, financiación, gestión de salidas y una cartera multiactivo. |
| Registro y métricas | [journal.py](../quant_terminal/agent/journal.py) almacena cortes completos con índices, compresión y cadena de integridad. [analytics.py](../quant_terminal/agent/analytics.py) calcula las métricas por sesión y activo con las convenciones del proyecto. |
| Observación | [monitor.py](../quant_terminal/monitor.py) reutiliza el colector y el libro sincronizado. [live.py](../research/live.py) transmite también la indicación de precio de marca y tasa para la vista. No se ha modificado ningún protocolo ni reanalizado una hipótesis. |
| Presentación | [Ventana](../quant_terminal/desktop.py), [gráficos](../quant_terminal/ui/15-candles.js) y [sección del agente](../quant_terminal/ui/50-agent.js). Los mismos componentes resuelven temas, glosario, navegación, escalado y accesibilidad. |

## Un minuto de la simulación

1. El reloj didáctico empieza el 1 de enero de 2000 a las 00:00 UTC. Se preparan 72 minutos por activo antes de la primera decisión. Las trayectorias de precios tienen semillas separadas por mercado. Otra secuencia controla capacidad, volumen y mechas. Cada cambio está acotado y hay reversión al alejarse del precio inicial. El escenario mixto rota cada 90 minutos entre alcista, bajista, lateral y volátil. En el escenario sin movimiento los cierres permanecen constantes.
2. En la apertura se conocen el precio, el spread y la capacidad por orden. El proveedor todavía no produjo los máximos, mínimos ni cierres de ese minuto. Se comprueban continuidad, UTC, origen, cobertura, valores finitos y coherencia del lote de cinco activos. Se procesan primero las salidas pendientes o por salto.
3. Las propuestas anteriores vencidas se intentan una sola vez, en orden BTC, ETH, NEAR, AVAX y LINK. Cada intento recalcula tamaño, costos, liquidez y límites con la cartera de ese instante. El orden importa cuando varias solicitudes compiten por el mismo presupuesto. Con latencia cero, el cierre anterior y la apertura siguiente comparten marca temporal y son eventos consecutivos. Una latencia de `n` añade `n` minutos completos.
4. El proveedor termina el minuto. Se validan las cinco velas antes de publicar cualquier contexto. Se revisan las protecciones intravela, la financiación si la posición continúa abierta y el vencimiento temporal, en ese orden. Los límites diarios y de caída se vuelven a comprobar con la cartera marcada al cierre.
5. Sin bloqueo, cada mercado puede generar una observación, una espera, una propuesta o una decisión de mantenimiento. Si ya existe posición o entrada pendiente en ese activo, no se la amplía. Una propuesta válida recibe una primera estimación y control de riesgo. Una aceptación preliminar queda en cola para una apertura posterior.
6. Se registra un único corte con estados, propuestas, rechazos, ejecuciones, cuenta y estadísticas. Un fallo de validación no convierte una vela parcial en una decisión. Ante una escritura fallida se descarta el estado mutado y hasta el gráfico se limita al último corte confirmado.

Los valores de precio y volumen del generador son arbitrarios. La capacidad por intento se sortea entre 3.000 y 9.000 USDT ficticios. No se estima capacidad de un mercado real. Las tasas, las mechas y el volumen se generan como supuestos didácticos. El simulador no inventa transacciones agresoras, interés abierto ni niveles L2 para completar variables ausentes.

## Variables y disponibilidad

Cada contexto tiene activo, origen, calidad, hora de corte, valores y marcos. `MarketContext.describe()` expande las variables a valor, unidad, fuente, tiempo de referencia, tiempo de disponibilidad, calidad y validez. Para no repetir textos en cada minuto, el diario normaliza los metadatos comunes en el contexto y el diccionario de unidades del primer corte. El tiempo de disponibilidad sintético coincide con el cierre de cálculo. Un valor nulo significa dato ausente. Los números de presentación se convierten a punto flotante, sin alterar la contabilidad.

- El canal usa 20 velas previas y excluye la actual. La estructura usa pivotes confirmados y eventos del motor existente. Se conservan máximos, mínimos, dirección, desplazamiento y rango.
- La EMA 20 parte del primer cierre y se publica tras 20 observaciones. VWAP se reinicia a medianoche UTC. ATR es la media de 14 rangos verdaderos. El volumen relativo divide el volumen actual por la media de las 20 velas anteriores. El cambio a tres minutos es descriptivo. La volatilidad usa la desviación poblacional de 20 variaciones a un minuto, en puntos básicos.
- Los marcos de 1, 5, 15, 60, 240 y 1.440 minutos se forman de manera incremental. Se muestra el último marco confirmado y el número de minutos disponibles del siguiente. No se anticipa su cierre. Cambiar el gráfico no cambia la frecuencia de las decisiones.
- Observador limita L2 público a BTC y ETH. El Monitor en vivo y esta sección comparten la misma captura RESEARCH, solo tras confirmación por 30 o 60 segundos. Hay una cuota de 64 MiB por captura y una reserva de 4 GiB. Se mantiene la distinción entre hora de mercado y recepción local, sin usar datos previos a 2026 en esta vía.
- El observador invalida el libro ante pérdida de continuidad, reloj no verificado, corte atrasado, puntas cruzadas o profundidad bilateral insuficiente. Distingue profundidad, spread, OBI y concentraciones a 10 pb de las operaciones ejecutadas. Antes de mostrar delta, CVD, presión y POC contrasta los volúmenes de la huella. Muestra hasta 80 precios por corte, con el total de niveles. El POC usa todos los niveles y elige el menor precio en un empate. Los campos de agresión corresponden a un segundo y el CVD acumula el tramo válido.
- La edad se vuelve a comprobar al consultar el monitor, incluso si todavía no llegó otro corte. El libro exige que el evento de origen y la recepción tengan como máximo dos segundos. Una recepción reciente no subsana una marca temporal atrasada en origen. La referencia de interés abierto es la recepción, con antigüedad máxima de 90 segundos. Para precio de marca y tasa se admiten dos segundos desde el evento, con recepción local identificada si falta la hora de origen. La tasa indicativa no acredita un pago. Una orden visible no demuestra intención, absorción, manipulación ni liquidación.

## Modelo, decisión y calibración

**Referencia determinista, versión 1.0.** Un cierre por encima del techo propone `ENTER_LONG` y por debajo del piso, `ENTER_SHORT`. Dentro del rango, menos de un cuarto de ATR de distancia al borde da `WATCH`. En caso contrario se espera. Se reutiliza el cálculo del canal. Esta demostración no reabre la investigación histórica de la regla.

**Regresión logística sintética, versión 1.0.** El evento es `cierre[t+1] > cierre[t]` en pasos de un minuto, con igualdad contada como ausencia de subida. Las entradas son `[1, cambio_1m_pb / 10, cambio_3m_pb / 20]`. Se ajustan tres coeficientes mediante 100 pasos de descenso de gradiente con tasa fija 0,25. La calibración ajusta intercepto y pendiente sobre el logit en otra muestra. Se combinan ambos ajustes y se aplica la sigmoide al logit acotado entre −35 y 35.

| Corriente independiente | Finalidad | Ejemplos |
|---|---|---|
| `train-26` | Ajustar coeficientes | 2.400 |
| `calibration-26` | Recalibrar el logit | 2.400 |
| `test-26` | Medir Brier y frecuencias por tramo | 2.400 |

Cada muestra contiene 600 pares por cada uno de los cuatro regímenes básicos. Se separan las semillas de estas trayectorias y las de la demostración. Los minutos de una misma trayectoria no son observaciones independientes. El ensayo de calibración no incluye el escenario sin movimiento ni valida los cambios de régimen del escenario mixto. Los resultados dependen del generador.

La regla de conversión está fijada en `p ≥ 0,65` para largo y `p ≤ 0,35` para corto. En el medio da `WAIT`. El evento de un minuto no representa el PnL tras costos ni el éxito de la salida a otro horizonte. La estimación de beneficio esperado permanece ausente. La configuración y los pesos se fijan al inicio, sin reentrenamiento durante la evaluación. Cada predicción guarda versión, evento, variables, ámbito y probabilidad. La sesión comprueba los valores frente a sus entradas y pesos autorizados. Respuestas inválidas producen rechazo y cuentan para la pausa técnica.

Una futura política requeriría implementar `DecisionEngine`, declarar una versión, el dominio y el contrato verificable de entradas y salidas, y registrarse explícitamente en el código. El puente no admite importar políticas, archivos o servicios desde la interfaz. El conjunto de motores admitidos en esta entrega se limita a dos.

## Economía de cada ejecución

`Settings` es inmutable. La [guía](ai-trader-user-guide.md) explica los valores al iniciar. Los porcentajes de exposición y riesgo son sobre la cuenta virtual, mientras que los costos y las distancias de salida se introducen en puntos básicos. Se trabaja con `Decimal` y 34 dígitos de precisión en el ciclo contable. No se redondea la posición a los lotes de un mercado real.

Para dirección `d` de +1 o −1, referencia de entrada `P`, de salida `X`, cantidad firmada `q` y movimiento adverso por lado `a = (deslizamiento + spread/2) / 10.000`, las identidades que se concilian son las siguientes.

| Magnitud | Cálculo |
|---|---|
| Nominal de referencia | `min(capital inicial, equity) × tamaño en % / 100` |
| Cantidad | `d × nominal / P` |
| Entrada y salida simuladas | `P × (1 + d × a)` y `X × (1 − d × a)` |
| Comisiones | Tarifa por lado sobre el importe absoluto de cada ejecución ajustada |
| Bruto | `q × (X − P)` |
| Costo de spread | `abs(q) × (P + X) × spread / 20.000` |
| Deslizamiento | `abs(q) × (P + X) × deslizamiento / 10.000` |
| Neto | `bruto − comisiones − costo de spread − deslizamiento + financiación firmada` |
| Equity | `capital inicial + neto realizado + neto abierto` |
| Disponible | `equity − suma de nominales absolutos a la última marca` |

El PnL abierto incluye el costo de apertura y los pagos ya ocurridos. Las comisiones de salida se reconocen al cerrar. El desglose de spread y deslizamiento explica la diferencia entre referencias y ejecuciones, por lo que no se vuelve a descontar de un PnL calculado con precios de ejecución. La marca sintética es el último cierre válido, distinto del precio de marca público del observador.

Se calcula el neto para el stop y para el objetivo, el equilibrio después de costos y el cociente entre beneficio potencial y pérdida al stop. Se exige un cociente de al menos uno. La financiación sintética se calcula cada ocho horas UTC como `−q × marca × 0,0001` si la operación sigue abierta y es anterior al pago. El filtro previo reserva los débitos posibles hasta el vencimiento usando la referencia actual. No descuenta créditos supuestos del riesgo. La cifra realizada puede variar. La probabilidad del modelo no entra en esta contabilidad.

Solo hay órdenes simuladas de mercado completas. No se modelan cola, prioridad, parciales ni órdenes limitadas. Si falta capacidad se rechaza la entrada. Un intento fallido de salida deja la posición marcada y pendiente para la próxima apertura. Una apertura adversa que salta el stop se cierra a la apertura más costos. Un salto favorable se limita al objetivo. Si una vela alcanza ambas barreras, tiene prioridad el stop. El tiempo intravela exacto se desconoce y se registra el cierre del intervalo en el que pudo comprobarse. El diario distingue señal, ejecución y liquidación.

## Límites y parada

`RiskManager` compara el mayor nominal entre referencia y ejecución prevista con la capacidad por orden. Impide duplicar un activo y examina simultaneidad, riesgo al stop con costos, concentración, disponibilidad, exposición total y exposición del mismo signo. Esta última suma largos o cortos como aproximación conservadora, sin estimar correlaciones estadísticas. El tamaño no crece para recuperar pérdidas. No hay margen prestado.

Antes de admitir una entrada, los tres límites de exposición se comprueban con la equity actual y también con la proyectada tras abrir. Esta última resta la comisión y el costo de marcar a referencia, `cantidad firmada × (entrada simulada − referencia)`. El costo es positivo en ambas direcciones si la ejecución es adversa. La segunda comparación usa el nominal a referencia. Si cualquiera de las dos excede un límite se rechaza la entrada sin modificar la cartera.

Para las posiciones vigentes se suma `max(0, riesgo inicial + neto abierto)` por posición. Se resta esa reserva y el riesgo nuevo de la equity y se contrasta el resto con los pisos diario y de caída desde máximos. El saldo de referencia diario cambia a las 00:00 UTC. Se conserva el máximo de la sesión. Estos controles limitan nuevas entradas. Los saltos, la falta de capacidad y los costos efectivos pueden superar una pérdida estimada. La caída, el agotamiento diario o la falta de saldo activan una pausa que impide reanudar mientras persista la infracción. Los errores de modelo o apertura inválida cancelan la cola y pueden pausar al umbral configurado. Un minuto incompleto tras la apertura se invalida en conjunto.

- **Pausar** congela reloj, posiciones y entradas pendientes. **Reanudar** conserva la misma secuencia.
- **Detener** cancela entradas pendientes e intenta liquidar cada posición al último precio válido con sus costos. Si falta capacidad, la posición se conserva congelada, sin atribuirle una ejecución ficticia. Una nueva sesión obtiene otro identificador y cuenta.
- El cierre de la ventana con una sesión en curso pide confirmación nativa. Al aceptar se aplica la parada, se espera el fin del hilo y se cierra SQLite. Una terminación abrupta deja accesible el último corte confirmado. Al volver a abrir, la sesión incompleta se puede consultar y exportar, sin reproducir órdenes ni volver a sumar PnL.

`AgentRuntime` usa un único hilo de simulación por ventana y un reloj monotónico. Espera una condición cuando está en pausa. El ritmo de 1, 4, 12 o 30 minutos simulados por segundo es un objetivo, sujeto al costo de calcular y guardar cada minuto. No se saltan minutos si el equipo se retrasa. La aplicación no instala servicios ni se inicia con Windows.

## Diario, reconstrucción y estadísticas

El archivo `%LOCALAPPDATA%\QuantTerminal\agente\agent.sqlite3` utiliza WAL y sincronización `FULL`. Cada sesión tiene un UUID. La clave primaria combina sesión y secuencia. Los disparadores prohíben actualizar o borrar filas. Desde el corte cero, cada inserción debe continuar la secuencia y respetar el sellado final. Se guarda un bloque JSON comprimido con zlib por minuto o cambio de control. Los decimales se preservan con su representación textual exacta. El primer corte registra configuración, creación en hora real UTC, unidades, política, versión, validación cuando corresponde y las velas de preparación.

Dentro del corte cada evento se identifica por índice. Las operaciones se identifican por sesión, activo y secuencia de señal. Los eventos repetitivos, incluidas las esperas, comparten cuenta y contextos por minuto. Solo `EXIT` realiza un resultado. Los estados en memoria se publican tras la transacción. Cada corte encadena SHA-256 de `UUID en ASCII || secuencia de 8 bytes big endian || digest anterior || bloque comprimido`. El primer antecedente son 32 bytes cero. También se verifican los campos auxiliares de búsqueda y de las curvas contra el bloque leído.

**Verificar**, abrir un archivo de sesión y exportar recorren la cadena. Es un control de integridad local. Alguien con acceso de escritura al equipo podría sustituir el archivo, recalcular la cadena o quitar el final. Para comparar copias, conservá el número de cortes y la huella final por separado. No hay firma de terceros ni custodia externa. El listado de sesiones revisa encabezado y último corte, sin leer todo el historial hasta que se abre.

El gráfico que explica una decisión termina en la señal original. El detalle histórico de una operación incluye la evolución hasta la salida. Los datos se leen por secuencia, con 12 cortes por página de diario y 30 sesiones por página de archivo. Las exportaciones únicas en `agente\exportaciones` se escriben primero en `.part`. El JSON contiene todos los cortes. El CSV guarda una fila por evento con referencias, contexto y estimación. Solo la salida `EXIT` lleva el resultado, el neto, los costos finales y la duración, incluso si se abrió y cerró en una misma vela. El exportador no acepta rutas arbitrarias.

El motor mantiene en memoria hasta 300 velas por activo e intervalo, 80 eventos recientes, 40 cierres y 500 marcas. Para dibujar curvas largas reduce los puntos y añade el último corte. Las estadísticas y la verificación usan el registro completo. Una curva reducida puede omitir extremos breves que sí figuran en la métrica de caída máxima. El presupuesto de carga comprimida es de 256 MiB por sesión, con comprobación antes del siguiente minuto. La aplicación reserva 512 MiB libres al iniciar y revisa el espacio cada 30 cortes. La estructura de SQLite, WAL y las exportaciones ocupan espacio adicional. No se purgan sesiones automáticamente.

`PerformanceAnalytics` acumula por sesión valores netos cerrados, extremos de rachas, duración y subtotales por activo. Las ganancias son estrictamente positivas y las pérdidas negativas. Un cero interrumpe ambas rachas. La media por cierre o *expectancy* es el neto realizado dividido por los cierres. El factor de beneficio divide las sumas ganadoras por el valor absoluto de las perdedoras. Si falta denominador, se deja sin estimar. La distribución reserva un grupo para los ceros. Separa tanto las ganancias como las pérdidas en dos grupos según su magnitud, por debajo del 0,1 % del capital inicial o a partir de ese umbral. Se conservan también los motivos de rechazo. No se agregan configuraciones ni se ordenan agentes por supuesta rentabilidad.

## Qué haría falta para datos prospectivos

Sigue vigente la [política de investigación](research-policy.md) y la [calibración estadística](statistical-calibration.md). Antes de evaluar una política sobre observaciones reales harían falta una hipótesis nueva elegible, una revisión de factibilidad, presupuesto de captura, cobertura y relojes auditables, así como un protocolo publicado y aprobado. El protocolo debe fijar muestra futura independiente, purga, costos y escenarios adversos, controles, potencia de la decisión conjunta y paradas. El preflight sin etiquetas debe aprobarse y publicarse antes de abrir los resultados. Con autorización expresa, la fuente se implementaría y validaría por separado del observador y del generador.

Todo 2025 continúa reservado. Se preservan la parada de OI-01 sin retornos posteriores, la pausa de la campaña L2I-01 y los resultados archivados. El programa no contiene un adaptador para enviar órdenes financieras.
