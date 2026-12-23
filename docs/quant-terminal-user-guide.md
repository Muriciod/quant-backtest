# Primeros pasos en Quant Terminal

**Para empezar solo necesitás abrir la aplicación.** No hace falta tener cuenta, escribir comandos ni entender estadística. Podés explorar precios, leer estudios y practicar con dinero ficticio. La aplicación no envía órdenes. Ninguna de las investigaciones confirmó una ventaja económica.

## Investigación histórica real de futuros

Abrí **Research Lab → Investigación**. Para preparar ASD-07, elegí **Futuros reales**, **Procesamiento local** y **Deep Research · 8 h**. Revisá los datos, la letra de la unidad para el diario y las cuotas. **Abrir carpeta de resultados** lleva a los archivos de la investigación seleccionada. El botón **INICIAR INVESTIGACIÓN ADAPTATIVA** abre el resumen. La investigación espera tu confirmación. También podés simular reglas propias o consultar CAL-034 por separado.

La [guía de Research Lab](guia-asd-07.md) explica cómo configurar, pausar, reanudar, leer el descarte de una estrategia y compartir el ZIP compacto. Consultá [Codex y protección de gasto](codex-cli-034.md) para distinguir el modo local del automático. Para una investigación anterior usá **Historial** y la [guía de ASD-06](guia-asd-06.md). Las herramientas previas permanecen en Discovery Lab.

## Abrir por primera vez

1. Si recibiste un ZIP, hacé clic derecho, elegí **Extraer todo** y abrí la carpeta **QuantTerminal**. Dejá la carpeta `_internal` junto al programa.
2. Hacé doble clic en **QuantTerminal.exe**. El nombre puede aparecer sin la terminación .exe.
3. Elegí **Simple**. Marcá las monedas que quieras ver en Inicio. Podés cambiar la selección después.
4. Elegí **Agente IA** para observar una simulación autónoma, **Backtesting** para probar una regla paso a paso, **Ir al inicio** para recorrer la aplicación u **Omitir** para usar los valores iniciales.

Si ya tenés la carpeta del proyecto, podés abrir directamente `dist\QuantTerminal\QuantTerminal.exe`. Para crear un acceso directo en Windows, hacé clic derecho sobre ese archivo y elegí **Mostrar más opciones → Enviar a → Escritorio**.

## Investigar en Discovery Lab

### Diagnóstico del investigador en 0.32.0

Elegí **Abrir diagnóstico** para ver el piloto sintético CAL-032. Con **Seguir una señal** podés comparar la propuesta, los filtros y la elección de cada versión. En **Historial → Historial ASD-05 → Auditar** se leen los resultados guardados. Consultá la [guía del diagnóstico](guia-cal-032.md) para preparar una prueba breve, entender la reserva nocturna y compartir el ZIP compacto.

### Multi-Strategy Alpha Discovery en 0.31.0

Abrí **Discovery Lab → Multi-Strategy Alpha Discovery**. Para practicar elegí **Demostración sintética**. La primaria del titular ya terminó. Para consultar el diseño original leé la [guía de ASD-05](multi-strategy-user-guide.md). La entrega conserva los historiales de las versiones anteriores.

### Alpha Discovery V2 en 0.30.0

Abrí **Discovery Lab → Alpha Discovery V2 → Deep Research nocturno · 8 h**. Leé la [guía de Alpha Discovery V2](alpha-discovery-v2-user-guide.md) antes de iniciar. Una demostración sintética de 15 minutos como máximo permite practicar sin reservar la campaña histórica.

### Investigación nocturna en 0.29.0

Abrí **Discovery Lab → Futuros perpetuos → Investigación nocturna**. Para practicar, elegí **Demostración ficticia → Prueba · 15 min**. Para la primaria ASD-03 elegí **Investigación con históricos → Nocturno · 8 h**, esperá los 360 registros verificados y pulsá **Iniciar investigación** una vez. La computadora debe permanecer encendida y sin suspensión. Elegí **Cerrar ventana y seguir** para dejar el investigador trabajando sin interfaz.

Al volver, usá **Ver informe** o **Historial nocturno**. Consultá la [guía de investigación nocturna](guia-investigacion-nocturna.md) para conocer los controles de recuperación, los límites de recursos, la réplica y cómo compartir un resumen sin divulgar tus diarios.

### Futuros perpetuos en 0.28.0

Abrí **Discovery Lab → Futuros perpetuos**. Todo funciona en esta PC y ninguna orden sale de la simulación. Un perpetuo sigue el precio de una moneda sin fecha de vencimiento. Ir largo apuesta a que suba e ir corto, a que baje. La financiación es un pago entre ambos lados del contrato.

- **Probar con datos ficticios** crea un ejercicio nuevo. Probá primero BTC y ETH con **Señal positiva fuerte** para ver propuestas y operaciones. Después podés probar **Ruido compartido** para entender por qué el programa a veces decide esperar. La señal fuerte es artificial. La semilla identifica la serie generada y permite repetirla.
- **Ver investigación ASD-02** abre el informe incluido. No recalcula nada y funciona aunque no tengas los datos originales. El piloto histórico de BTC, ETH, NEAR, AVAX y LINK en 2021 y 2022 terminó tres veces en efectivo. No obtuvo un candidato. La cuenta virtual de 10.000 USDT quedó intacta en cada corte.
- **Reproducir estudio registrado** pide iniciar explícitamente otra copia de la misma receta bajo otro ID. Requiere los originales y el manifiesto correctos en `%USERPROFILE%\QuantBacktest\ASD-02\data`, fuera del ZIP. Si faltan archivos o difieren sus huellas, no se entrena. No reemplaces archivos ni cambies fechas. La aplicación no descarga históricos.

**Para dejarlo trabajando**, elegí Ahorro, Equilibrado o Intensivo. Los perfiles cambian el consumo, no el número de reglas. Minimizá la ventana y dejá la PC encendida sin suspenderla. El cálculo es finito. Mirá el tiempo estimado, los ensayos completos y el uso acumulado. Un ajuste aprende de ejemplos previos y no garantiza que la regla funcione después.

Para continuar más tarde, usá **Pausar** o confirmá la pausa al cerrar. Volvé a **Discovery Lab → Historial**, abrí el ID y pulsá **Reanudar**. No se repiten los ensayos guardados. **Detener** termina el intento y conserva el registro. Si aparece una búsqueda incompleta, revisá el aviso y los recursos. Eso no indica una pérdida económica.

1. En **Resumen**, cambiá de corte y recorré **Capital** o **Caída** con las flechas. La línea discontinua es una regla sencilla que sigue el último movimiento horario. Cada corte empieza de cero con los mismos 10.000 USDT. Un mejor promedio relativo puede deberse enteramente a no haber operado.
2. En **Selección**, leé los motivos y la puntuación. Se comparan 16 reglas en dos períodos interiores. Si ninguna supera cero con actividad y riesgo aceptables, se guarda efectivo antes de probar el siguiente período exterior. Una combinación puede fallar por varios motivos. En un diario terminado, pulsá el nombre de una regla para ver sus decisiones interiores.
3. En **Decisiones**, elegí un ejemplo o, desde un diario local, un ensayo, una moneda y una hora. Compará ambos márgenes estimados con el mínimo. Por ejemplo, una suba prevista de 20,75 puntos básicos menos 16 de costos previstos deja 4,75 para el largo. Cien puntos básicos equivalen al 1 %. Pulsá **Revelar desenlace** para ver qué pasó después. En el ejemplo interior de NEAR de las 05 UTC, la suba que se esperaba no ocurrió y el largo perdió 52,29 USDT. Ninguna operación interior suma ganancias o pérdidas al exterior.
4. En **Fondeo**, mirá distancia al objetivo y márgenes. Es un perfil hipotético de una etapa. Desde un diario finalizado podés modificarlo y aplicarlo a la misma trayectoria. Si la resolución horaria impide saber si se tocó un piso, el diagnóstico puede quedar indeterminado. No mide la probabilidad de aprobar.
5. **Avanzado** despliega costos, pagos aproximados y sensibilidad. **Ficha técnica** permite comparar huellas. **Exportar** desde un diario terminado guarda un ZIP privado en `%LOCALAPPDATA%\QuantTerminal\discovery` con resumen y detalle CSV/JSON, configuración, unidades y horarios UTC. No lo compartas sin revisar el contenido.

En este equipo los dos diarios del estudio aparecen en **Historial** si se conserva el perfil que los creó. El ZIP portable no incluye diarios. Una réplica usa los mismos datos y no obtiene evidencia independiente. La calibración fue inconclusa. Siguen bloqueadas la confirmación científica y cualquier conexión a cuentas.

### Contado en Discovery Lab

1. Entrá en **Discovery Lab**. Para practicar sin históricos, dejá **Sintético** y **Ruido compartido**. Las monedas identifican series inventadas. Usá **Cómo funciona** para consultar conceptos.
2. Elegí objetivo, duración de la posición, modelos y familias de variables. **Ver reglas y límites** explica el capital ficticio y los costos de contado. El perfil **Ahorro** deja más recursos para otras aplicaciones. Con **Personalizado** podés limitar procesos, hilos, memoria y disco.
3. Pulsá **Iniciar investigación**. Cada corte compara reglas en dos períodos internos. Solo la elegida pasa al siguiente período exterior. Puede quedar todo en efectivo. Mirá **Avance**, **Recursos** y **Actividad reciente**. Podés minimizar la aplicación.
4. **Pausar** conserva los resultados terminados y libera los trabajadores. Para continuar, usá **Historial**, abrí el ID y pulsá **Reanudar**. Si se interrumpe Windows, se vuelve a calcular únicamente el trabajo pendiente. **Detener** cierra el experimento sin borrar sus resultados.
5. En **Explorador**, filtrá por **Descartados** y abrí un ID. Cambiá de período y de costos, recorré los gráficos con las flechas y consultá **¿Por qué fue descartada esta estrategia?**. Una ganancia bruta puede desaparecer tras los costos. Una importancia alta describe el ajuste y no demuestra causalidad.
6. En **Estadísticas** revisá los tres exteriores. El promedio incluye los cortes en efectivo. Un candidato es exploratorio y necesita una evaluación independiente, que sigue bloqueada. Ningún resultado activa el agente.
7. **Ficha técnica** comprueba la integridad. **Exportar** guarda un ZIP privado. **Repetir** crea otro registro con la misma configuración y compara las huellas al terminar. Los diarios quedan en `%LOCALAPPDATA%\QuantTerminal\discovery`. La aplicación puede usarse sin Codex ni conexión.

**ASD-01 · Contado** solo permite reproducir una especificación fija con las dos series horarias de BTCUSDT y ETHUSDT de 2022. Requiere los originales en la raíz del proyecto elegida en **Datos**. Se verifican sus huellas. El piloto terminó sin candidatos. Repetirlo reutiliza la misma muestra.

## Iniciar y detener el Agente IA

1. Abrí **Agente IA → Demostración**. El panel muestra 72 velas de un minuto por moneda. Son precios sintéticos, con un reloj ficticio en enero de 2000. Todavía no hay una sesión activa.
2. Para empezar, dejá **Canal de Donchian · reglas** y el escenario **Mixto**. En **Configurar** podés revisar el capital virtual, la semilla y los límites. Los valores iniciales son un ejemplo de uso.
3. Pulsá **Iniciar**. El agente evalúa cinco mercados al cierre de cada minuto simulado. **1 min/s** intenta reproducir un minuto por segundo de reloj. Podés elegir un ritmo más rápido antes de empezar. Una propuesta puede rechazarse incluso después de aparecer en pantalla.
4. Elegí una moneda para fijar el gráfico. En **Análisis** podés consultar la última vela cerrada de cada escala. La columna de avance cuenta minutos de la siguiente vela. El triángulo señala una entrada y el rombo una salida. Hay zoom, arrastre y flechas del teclado.
5. Pulsá una fila de **Actividad del agente** o **¿Por qué tomó esta decisión?**. Podés abrir el gráfico hasta el momento de la decisión. **Avanzado** despliega las variables, sus unidades y su disponibilidad. **Ver recientes** vuelve a los registros nuevos si estabas leyendo otros.
6. En **Posiciones** revisá el tiempo, el riesgo restante, los costos y los niveles de salida. **Límites** muestra el riesgo en el momento de abrir la consulta. La configuración queda fija mientras corre la sesión.
7. **Pausar** congela el reloj, las propuestas y la cartera. **Reanudar** continúa la misma sesión si el riesgo lo permite. Al minimizar la ventana el motor sigue trabajando mientras Windows esté activo. Al cambiar de sección podés regresar al agente o detenerlo desde la barra superior.
8. **Detener** cancela propuestas e intenta cerrar las posiciones con costos. Si la capacidad disponible no alcanza, el diario conserva la posición sin inventar una salida. Al cerrar la ventana durante una sesión podés cancelar el cierre o confirmar la parada.
9. **Historial** muestra las operaciones cerradas con su gráfico. **Diario** incluye esperas y rechazos. **Resultados** separa la curva total de las estadísticas de cierres. **Verificar** comprueba los registros encadenados. **CSV** y **JSON** crean copias nuevas e indican dónde quedaron.
10. **Sesiones** permite volver a consultar una demostración detenida. Ante una interrupción se abre el último registro confirmado en modo de lectura. Para volver a operar con saldo virtual iniciá otra sesión. El diario se guarda en `%LOCALAPPDATA%\QuantTerminal\agente` y se conserva al restablecer preferencias.

### Qué está decidiendo

**Canal de Donchian** aplica una regla. Un cierre fuera del rango de las 20 velas anteriores puede originar una propuesta. **Regresión logística** utiliza aprendizaje automático local solo con ejemplos sintéticos. Estima si el próximo cierre de un minuto subirá respecto del actual. Incluso una subida puede resultar en una pérdida tras los costos. Los dos motores pasan por los mismos controles. El escenario **Sin movimiento** permite practicar con un agente que espera sin operar.

**Observador** comparte el Monitor en vivo de BTC y ETH. Exige confirmar una captura pública de 30 o 60 segundos. Muestra los datos verificables y oculta los que pierden calidad. No crea posiciones ni resultados económicos. **Paper Trading** con precios reales queda bloqueado hasta contar con una hipótesis elegible y un protocolo autorizado. Ninguna modalidad usa dinero real.

## Un primer ejercicio de dos minutos con Backtesting

1. Entrá en **Backtesting** y seleccioná **ETH · 1 h**. El archivo contiene 105 períodos con precios ficticios.
2. Dejá el capital en 10.000 y la posición en 5.000. La posición es la parte que usaría una entrada simulada.
3. Elegí **Simular con estos datos**. La línea muestra el valor de tu capital virtual. Mové el puntero sobre ella para leer distintos momentos.
4. Hacé clic en **Caída desde el máximo**. Esta vista permite ver cuánto llegó a bajar el capital desde su punto más alto.
5. Bajá hasta **Resultado en USDT**. El bruto muestra el resultado previo a los costos. Las comisiones y la diferencia de precio de ejecución se descuentan para obtener el neto.
6. Probá **BTC · 1 d**. El ejemplo deja una posición abierta. La aplicación le asigna un valor al terminar. Por eso puede cambiar el capital sin que haya una operación cerrada.

Los números de estos ejercicios son ficticios. Una simulación sirve para entender las reglas y los costos. No predice ganancias.

En **Avanzado** podés elegir una de siete reglas, cambiar sus parámetros, el capital, la posición y los costos. Diez puntos básicos equivalen al 0,10 %. Cada archivo incluye su propio activo e intervalo. El laboratorio solo acepta estos dos ejemplos. Si volvés a Simple, se recupera la regla de demostración cuando corresponde.

## Qué significa cada etiqueta

| Etiqueta | Qué estás mirando |
|---|---|
| Histórico | Información de fechas pasadas. El último precio mostrado no es la cotización de hoy. |
| Datos sintéticos | Datos inventados deliberadamente para practicar. |
| Monitor en vivo | Mensajes públicos que llegan mientras una captura está activa. |
| Sin dato o raya | El valor falta o no puede calcularse con la información disponible. |

En **Inicio**, elegí una moneda favorita para cambiar el gráfico de 48 cierres horarios. La fecha identifica la apertura de la vela, en hora universal **UTC**. Las últimas simulaciones muestran el resultado neto de cada ejercicio en USDT ficticios.

## Encontrar tus datos

Abrí **Datos** y elegí **Localizar carpetas**. Buscá la carpeta que contiene los archivos, no un CSV individual. Solo necesitás indicar las ubicaciones que tengas.

| Opción | Carpeta que hay que elegir |
|---|---|
| Proyecto Quant Backtest | La que contiene `docs`, `market-data` y `results`. |
| Datos de minutos e interés abierto | La que contiene `um-0150` y `oi-0220`. Normalmente está en `%LOCALAPPDATA%\QuantBacktest`. |
| Piloto del libro histórico | La que contiene `L2-0170`. Normalmente está en `%USERPROFILE%\QuantBacktest`. |

En Windows podés pegar una ruta con los signos % en la barra de direcciones del Explorador. Si faltan archivos, todavía podés usar los ejemplos y la biblioteca sin conexión.

Elegí un conjunto para ver el origen, el rango, los huecos y la ubicación. **Verificar** compara las huellas digitales de los archivos con las registradas. No completa huecos ni cambia los originales. La fecha de verificación corresponde a la sesión actual. El catálogo de contado se consulta por separado. Los gráficos de mercado usan contratos perpetuos. Todo 2025 está reservado.

## Explorar un gráfico

1. En **Mercado**, elegí **Histórico** o **Ejemplo**. Los ejemplos solo muestran precio y volumen.
2. Elegí moneda, intervalo, fecha y hora UTC. Una vela muestra la apertura, el máximo, el mínimo y el cierre de ese período.
3. Usá la rueda del mouse para acercar o alejar. Arrastrá para moverte. Las flechas del gráfico recorren la ventana cargada. Para ir más lejos, cambiá la fecha.
4. En **Capas**, activá los indicadores que te interesen. Vas a encontrar una breve explicación junto a cada uno. Una capa deshabilitada indica que no hay información suficiente en la selección actual.

Los históricos horarios, de cuatro horas y diarios cubren 2023 y 2024. Las velas de 1, 5 y 15 minutos cubren noviembre de 2023 a enero de 2024, con un hueco de BTC el 10 de noviembre. Delta y CVD requieren información sobre el lado que inició cada transacción. La tasa de financiación aparece donde consta un pago. El interés abierto histórico muestra observaciones con una demora supuesta.

## Reproducir el pasado

En **Inspección** se puede ver lo que ocurrió antes y después. Hacé clic en una vela y elegí **Replay causal** para ocultar las posteriores. Si elegís el final de la serie, la aplicación retrocede para dejar un tramo que reproducir.

- **Reproducir** avanza automáticamente. **Pausar** detiene el avance.
- **Avanzar una vela** permite observar un solo paso. **Reiniciar** vuelve al punto de partida.
- Cambiá la velocidad o elegí otra fecha y hora. El reloj identifica la vela que ya se cerró.
- El interés abierto permanece oculto en la reproducción causal porque no se conoce con certeza cuándo se publicó.

## Entender Order Flow

**Operaciones ejecutadas** muestra cuánto se negoció realmente por precio. Elegí el 3 o el 6 de febrero de 2024 y cambiá la hora con el control bajo el gráfico. El **POC** es el precio con mayor volumen en esa vela. El **Delta** compara compras y ventas iniciadas de forma agresiva. El **CVD** acumula esa diferencia desde el inicio de la sesión.

**Libro de órdenes** muestra los primeros diez minutos del 1 de junio de 2024 para BTC y ETH. Elegí un segundo para ver las órdenes visibles y la diferencia entre la mejor compra y la mejor venta. La intensidad representa cantidad. Las franjas marcadas como **Sin mapa** indican cortes sin cobertura. Una orden visible puede desaparecer antes de ejecutarse. El mapa no identifica liquidaciones ni cancelaciones.

## Consultar investigaciones

En **Investigaciones** buscá por nombre, versión o activo. **Más filtros** incluye familia, tipo y horizonte. Cada ficha explica qué se aprendió y conserva la decisión original. Abrí las fuentes para ver informes, protocolos y gráficos. Los documentos tradicionales pueden conservar términos técnicos.

**Guía de estados** explica las letras A, B, C y D. Una candidata aún necesita pruebas. En OI-01 el estudio se detuvo antes de medir retornos posteriores. L2I-01 continúa pendiente de factibilidad. La investigación sigue en pausa.

## Monitor en vivo, opcional

La aplicación arranca sin capturar. Esta es la única función que requiere una conexión pública de mercado.

1. Abrí **Monitor en vivo** y elegí 30 o 60 segundos.
2. Revisá el directorio de almacenamiento. Usá una carpeta local fuera de Git y OneDrive. Se crea una subcarpeta diferente por sesión.
3. Elegí **Revisar e iniciar demo**. La vista previa muestra BTC y ETH, duración, perfil, destino, cuota de 64 MiB y reserva de 4 GiB. Si solo querés mirar la configuración, elegí **Cancelar**.
4. **Confirmar e iniciar** activa la conexión. En el visor podés consultar mensajes, espacio utilizado, errores y sincronización. Si se pierde la sincronía se ocultan los valores del libro que podrían estar desactualizados.
5. Usá **Detener captura** o esperá el final. Al cerrar la ventana el programa espera a que terminen las escrituras. Evitá interrumpirlo desde el Administrador de tareas.

No se inicia una campaña científica. No se solicitan claves. Las capturas terminadas se conservan y ocupan espacio.

## Personalizar y resolver problemas

- **Configuración** permite cambiar tema, nivel, favoritos, unidades, capas, carpetas, tamaño del texto, contraste y movimiento. **Restaurar preferencias** limpia la lista de demostraciones recientes y recupera los valores iniciales. Conserva los archivos de datos y captura.
- **F1** abre el glosario. **Ctrl + K** busca monedas, pantallas y términos. **Tab** mueve el foco, **Enter** activa el control y **Esc** cierra un panel. En un gráfico, probá las flechas y las teclas de suma y resta.
- Si una fuente aparece como **No disponible**, comprobá que elegiste su carpeta principal y usá **Actualizar inventario**. Si falla una huella, recuperá los archivos originales antes de volver a verificar.
- Si falta un panel histórico interactivo, consultá su informe en Documentos. Los paneles que contienen series locales se conservan fuera del ZIP.
- Si el programa no abre, comprobá que extrajiste todo el ZIP en Windows de 64 bits y que el ejecutable sigue junto a `_internal`. Se necesitan Microsoft Edge WebView2 Runtime y .NET Framework 4.6.2 o posterior.
