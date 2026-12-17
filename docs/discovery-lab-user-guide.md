# Discovery Lab · Guía de uso

**Discovery Lab compara reglas y explica por qué pasan o fallan.** Trabaja en tu computadora, con un límite de tiempo y de recursos. Podés usarlo sin Python instalado, sin Codex y sin conexión. Las operaciones tienen capital ficticio. La aplicación no pide claves, no envía órdenes y nunca transfiere una regla al Agente IA.

Para **Futuros perpetuos** desde 0.28.0, usá la [guía para principiantes](quant-terminal-user-guide.md) y el [informe de ASD-02](informe-0.28.0.md). Las secciones siguientes describen **Contado** y conservan el procedimiento de ASD-01.

## Una primera investigación de contado

1. Si recibiste el ZIP, elegí **Extraer todo**. Abrí `QuantTerminal\QuantTerminal.exe` con doble clic. Conservá la carpeta `_internal` junto al programa. Requiere Windows x64, WebView2 Runtime y .NET Framework 4.6.2 o posterior.
2. Elegí **Simple** y entrá en **Discovery Lab** desde el menú o Inicio. En una pantalla angosta el acceso se llama **Discovery**. Si estás viendo otra campaña, usá **Nueva investigación**.
3. Dejá **Sintético** y **Ruido compartido**. Los símbolos identifican series inventadas. Con las opciones iniciales se estudian dos activos, velas horarias y una posición de cuatro velas. La pregunta es si el precio subirá entre la entrada y la salida.
4. Elegí **Equilibrado** o **Ahorro**. En **Ver reglas y límites** podés revisar capital, costos y restricciones. Pulsá **Iniciar investigación**. No necesitás dejar abierta esta conversación.
5. En **Resumen**, mirá qué regla se está procesando. Podés minimizar la aplicación o visitar otras secciones. Si querés continuar después, elegí **Pausar** y esperá **En pausa**. Si apagás el equipo, el cálculo no avanza.
6. En **Explorador**, elegí un ID y consultá las curvas, los datos usados y el motivo de clasificación. **Estadísticas** muestra lo que ocurrió en los tres períodos exteriores. Si no se encontró ningún candidato, el resultado sigue guardado.

![Configuración del ejercicio sintético](quant-terminal/discovery/configuracion.png)

## Elegir una campaña

**Sintético** genera 1.320 velas por activo desde un reloj ficticio que comienza en 2000. Podés elegir BTC, ETH, NEAR, AVAX o LINK y velas de 1, 5, 15 o 30 minutos, 1 o 4 horas o 1 día. Cambiar la duración de la vela cambia el tiempo representado. La escala del ruido artificial por vela no reproduce la volatilidad típica de cada mercado.

- **Ruido independiente** y **Ruido compartido** permiten examinar coincidencias por azar. Las colas pesadas y los cambios de volatilidad ponen a prueba la estabilidad. La autocorrelación y la deriva introducen dependencia.
- **Señal en todos** y **Señal en el primero** agregan un patrón horario deliberado. Necesitan velas intradiarias. La segunda requiere al menos dos activos y aplica el patrón al primero seleccionado en el orden del catálogo. Detectar una relación creada a propósito solo comprueba el funcionamiento del método.
- **Semilla** permite regenerar la misma trayectoria con la misma versión y opciones. Probar más semillas o variantes para quedarse con la más favorable aumenta el riesgo de confundir azar y evidencia.
- **Qué predecir** fija un objetivo para toda la campaña. Se puede clasificar una subida, clasificar si el movimiento supera el costo aproximado de 32,05 puntos básicos o estimar el retorno. Un punto básico equivale a 0,01 %. Para el retorno se usa regresión Ridge. Para clasificación se puede comparar logística, árbol y boosting, que ajusta una sucesión corta de árboles.
- **Mantener la posición** fija 2, 4 o 6 velas. **Precio**, **Actividad**, **Estructura** y **Entre activos** habilitan grupos definidos de antemano. El último requiere varias monedas. Al reducir el máximo de reglas, solo se prueban las primeras de la lista fija. En **Ficha técnica** podés consultar qué entró.

**ASD-01 · Contado** reproduce el [piloto registrado](protocolo-asd-01.md). Si aparece deshabilitado el inicio, elegí **Datos → Localizar carpetas**, indicá la raíz de Quant Backtest y volvé al laboratorio. Se necesitan los mismos archivos horarios de BTCUSDT y ETHUSDT de 2022 bajo `market-data\processed\<símbolo>\1h\2022-01-01_2023-01-01\ohlcv.csv`. Los CSV no están en el ZIP. Se comprueban sus huellas y el calendario. Un archivo distinto, redirigido o con más de un enlace físico impide el cálculo.

Solo se pueden cambiar los recursos de esta réplica. **El piloto no encontró candidatos.** En los dos primeros cortes se mantuvo efectivo. El tercero cerró cuatro operaciones y perdió 48,27 USDT sobre 10.000 simulados. El promedio neto de los tres fue −0,161 %. Es una muestra ya estudiada. La confirmación independiente está bloqueada y todo 2025 permanece reservado.

## Darle recursos sin ocupar todo el equipo

El panel consulta los núcleos, los hilos y la memoria disponibles. Los valores mostrados pueden variar al abrir otra aplicación.

| Perfil | Procesos de cálculo | Cuándo usarlo |
|---|---:|---|
| Ahorro | 1, prioridad baja | Mientras usás otras aplicaciones |
| Equilibrado | Hasta 2 | Primera investigación |
| Intensivo | Hasta 4, solo si lo elegís | Cuando tenés recursos libres |
| Personalizado | Según núcleos y RAM | Para fijar también hilos por proceso, memoria y espacio local |

El producto de procesos por hilos tiene un máximo de ocho y se reduce en equipos pequeños. Cada proceso requiere un presupuesto de al menos 512 MiB. Un GiB son 1.024 MiB. Los perfiles limitan la memoria de cálculo a la mitad de la RAM física como máximo y dejan una reserva de 512 MiB de RAM y otra de disco. Los controles se revisan periódicamente, de modo que un pico corto puede escapar a la medición. El uso de memoria del panel corresponde a trabajadores. La ventana y WebView2 también consumen recursos.

El tiempo máximo es de trabajo activo, incluidas las preparaciones. El valor predeterminado es 1.800 segundos, equivalentes a 30 minutos. Es un tope. El cálculo termina antes si se agota la lista de reglas. La CPU acumulada suma el tiempo de los trabajadores y del coordinador y puede superar al reloj de pared. Al principio, la estimación restante es imprecisa.

**Máx. reglas por corte** limita la búsqueda, con un techo de 100. La lista disponible puede ser menor. Por ejemplo, con dos modelos y dos grupos hay 16 combinaciones de complejidad, variables y entrada. Se prueban en tres cortes, con 48 ensayos internos y tres evaluaciones exteriores. Cada ensayo interno incluye dos ajustes. El contador de modelos incluye los ajustes repetidos en períodos diferentes.

## Leer los resultados

En cada corte hay una secuencia. Primero se aprende de datos anteriores. Después se comparan reglas en dos períodos posteriores, se guarda una elección y recién entonces se evalúa esa elección en el período siguiente. El ajuste excluye las observaciones cuyas respuestas futuras cruzarían el límite. La referencia pasiva compra una vez por activo y mantiene hasta el final. El efectivo mantiene el capital inicial.

| En pantalla | Cómo interpretarlo |
|---|---|
| **I2·05** | Regla 5 en los dos períodos interiores del corte 2. La tabla promedia retornos, toma la peor caída y suma operaciones. |
| **E2·03** | En ese ejemplo la regla 3 pasó a la evaluación exterior del corte 2. Puede haber sido descartada al considerar el conjunto. |
| **E2** sin regla | Nadie cumplió los mínimos para competir. El procedimiento se quedó en efectivo. |
| **Elegida** | Tuvo prioridad según el puntaje interior, que puede ser negativo. No supone que haya superado los demás filtros. |
| **Estabilidad** | Fracción de períodos con neto positivo. Un exterior aislado solo puede marcar 0 % o 100 %. |
| **Sharpe** | Relación entre retorno y variabilidad, expresada a escala anual. Con pocas operaciones puede ser engañosa. El guion indica que no se pudo calcular. |
| **Puntaje y K** | En Avanzado se ven la puntuación de selección y la complejidad. Se penalizan fricciones, exposición, rotación, caídas, diferencias entre períodos y complejidad. |

En **Explorador** podés filtrar por etapa, estado, modelo o corte, cambiar el orden e invertirlo. Marcá dos reglas interiores del mismo corte para compararlas. El orden de pantalla no cambia ninguna decisión. Elegí **Exteriores** para ver el resultado conjunto de las reglas elegidas. El recuento por motivos finales está en **Estadísticas**. Si un ensayo fue elegido, se cuenta una sola vez.

### Entender un descarte

Abrí el ID y pulsá **¿Por qué fue descartada esta estrategia?**. El cuadro usa cifras de cada período. **Datos** puede significar que hubo muy pocas operaciones aun con velas completas. **Costos** indica que las fricciones eliminaron el margen. **Riesgo** señala que una cuenta alcanzó el límite. **Inestabilidad** indica deterioro del resultado, margen insuficiente o concentración. **Sobreajuste** es una advertencia sobre el error de predicción o el deterioro al pasar al exterior. La etiqueta por sí sola no demuestra la causa.

![Explicación de un descarte real del ejercicio sintético](quant-terminal/discovery/motivos.png)

- Para competir se necesitan **seis cierres como mínimo en cada interior** y respetar el riesgo. En cada cuenta de 5.000 USDT se permite una posición de 1.000. Una caída de 8 % desde su máximo bloquea entradas adicionales. Una posición abierta puede perder más.
- La decisión usa velas cerradas. Se espera otra vela completa antes de la apertura de entrada. Si falta actividad mínima o la cuenta no puede comprar, se omite la entrada. Los precios de ejecución son supuestos. No se conoce la cola ni la profundidad real de ese instante.
- **Bruto** mide el resultado previo a fricciones. **Neto** descuenta comisiones, medio spread y deslizamiento. Alterná **Base** y **Adverso** para ver cómo cambian el capital simulado y las operaciones. **Caída** muestra cuánto retrocedió el capital desde su máximo. En las curvas usá el puntero o las flechas izquierda y derecha.
- **Importancia de variables** describe qué pesó en ese ajuste. El modelo puede aprender coincidencias. El error Brier compara probabilidades con lo que ocurrió. Menor es mejor. Una mejora predictiva puede resultar insuficiente para pagar los costos.
- Para ser **candidato exploratorio** se deben superar [todos los filtros](protocolo-asd-01.md#cribado-exploratorio) en ambos interiores y en el exterior del corte. Un corte favorable sigue pendiente de evaluación independiente. Aun si los tres pasaran, el sistema no puede confirmar ni desplegar nada.

## Pausar, cerrar y volver otro día

| Acción o estado | Qué queda guardado |
|---|---|
| **Pausar** | Espera los ensayos ya asignados, guarda el punto de control y libera los procesos. Elegí **Reanudar** para seguir con el mismo ID y presupuesto restante. |
| **Cerrar la ventana** | Con trabajo activo aparece una confirmación. Aceptarla guarda la pausa. Si también tenés una demostración del agente, su cierre se confirma por separado. |
| **Interrumpida** | Tras un corte abrupto, abrí **Historial → ID → Reanudar**. Solo vuelve a calcular trabajos sin resultado confirmado. Los intentos truncados se conservan. Se descuenta un margen de tiempo por el período sin medición. |
| **Detener** | Cancela lo pendiente y conserva lo que terminó. Esa campaña queda cerrada. Para empezar desde cero usá **Repetir**. |
| **Límite alcanzado** o **Con error** | Revisá el mensaje y la ficha. La campaña se conserva incompleta. Si necesitás otro presupuesto, iniciá otra investigación. |
| **Revisar diario** | No se pudo verificar el registro. Conservá el archivo original, evitá editarlo y revisá el disco o una copia de seguridad. |

La aplicación admite una investigación en marcha por perfil. Para comenzar otra, pausá la actual. Los ajustes que hiciste al ordenar o navegar no cambian los experimentos.

## Reproducir y exportar

1. En **Historial** abrí el ID. Las fechas están en UTC. El recuento incluye campañas con cero candidatos. **Búsqueda repetida** señala que ya se registró una campaña con los mismos datos y reglas, aunque haya cambiado un máximo. Por ejemplo, si solo existen cuatro combinaciones, pedir cuatro o dieciséis genera la misma búsqueda. **Ficha técnica** comprueba la cadena del diario y los detalles. Desplegá **Grilla de reglas** para ver parámetros y parentescos.
2. **Repetir** abre un diario distinto con la misma semilla, configuración y presupuesto. Deben coincidir las entradas y las versiones del cálculo. Si la campaña de origen se completó, al finalizar se comparan las huellas de todos los detalles. Las duraciones e identificadores pueden diferir. Un resultado repetido no agrega evidencia nueva.
3. **Exportar** en una campaña cerrada crea un ZIP local. `summary.csv` resume las evaluaciones, `experiment.json` contiene el registro, `panel.json` contiene el reloj si pudo prepararse y los archivos de cada ensayo incluyen ajuste, órdenes, operaciones y curvas. En el CSV los retornos son fracciones del capital. Por ejemplo, −0,001 corresponde a −0,1 %. Las fechas numéricas de operaciones se expresan en segundos UTC desde 1970.

Los diarios y las exportaciones están en `%LOCALAPPDATA%\QuantTerminal\discovery`. Podés pegar esa dirección en la barra del Explorador de Windows. Los ZIP son privados y consumen el presupuesto de disco de su campaña. Evitá compartirlos o ubicar la carpeta de trabajo en OneDrive, Git o los directorios de mercado. La aplicación no borra resultados negativos.

[Inicio](../README.md) · [Informe de 0.27.0](informe-0.27.0.md) · [Arquitectura](discovery-lab-architecture.md) · [Validación](discovery-lab-validation.md)
