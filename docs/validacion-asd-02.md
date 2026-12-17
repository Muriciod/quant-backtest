# ASD-02 · Verificación y límites

## Orden de los controles

La referencia [9a9b24f](https://github.com/Muriciod/quant-backtest/tree/9a9b24f130b1e5e674ad1b2a9f3890c71ea6c1c3) tenía 974 pruebas aprobadas en Windows con Python 3.11.8. Se publicó y se comprobó en GitHub el [protocolo previo](protocolo-asd-02.md) en [9fd253d](https://github.com/Muriciod/quant-backtest/commit/9fd253dc90b4cbe6c2b545e3304e0b81b6c6e6b9). SHA-256 de la receta con saltos LF, `9ad7bab41c8035cff05be5862595345da6c501a6fef727e6523bb9333d7ec4e9`. Los ensayos de ingeniería usan semillas distintas de las formales. No requieren precios reales ni aperturas de reservas.

## Ciclo 1 · Motor y reloj

- **Hallazgos y corrección.** Dos liquidaciones de financiación separadas por milisegundos podían esconder una caída si se agrupaban por hora. Se agrupan ahora por instante efectivo. Una insolvencia intrahoraria demostrable con las marcas podía quedar oculta al cierre. Ahora detiene la simulación. El margen del diagnóstico de fondeo podía mostrar la recuperación posterior a una infracción. Ahora se calcula al extremo probado.
- **Comprobación.** En una operación plana de dos unidades a 100, pagar 0,20 de comisiones y 0,08 de impacto deja −0,28 USDT antes de financiación. Un pago positivo de 1 pb resta 0,02 en largo y suma 0,02 en corto. Se probaron también tasas negativas, reversión en el instante del pago y 5 ms después, un movimiento favorable insuficiente para pagar costos, ambos lados, posiciones simultáneas, orden inverso, exposición y cierre causal. Las marcas extremas de varios símbolos solo delimitan una posibilidad.
- La sustitución de velas posteriores conserva los observables previos y las etiquetas maduras. Las fechas de reserva de las pruebas son ficticias. Falta de datos, huecos, duplicados, tasa inválida o pago con atraso de un minuto no habilitan una imputación. Se probaron las dos variantes de calendario y la sintética, cierre de día UTC, igualdad de pisos, falta de actividad y objetivo incierto.
- [5558b7b](https://github.com/Muriciod/quant-backtest/commit/5558b7b0c12548eeaaf790d3d8e91343c22d3500) dejó 57 pruebas focalizadas y 1.021 en la suite. [La segunda contabilidad](../research/audit_futures_0280.py) recalcula cantidades y lotes, pagos en (entrada, salida], ambos fills, caja, exposición, curvas, caída, rotación, riesgo y utilidad con 48 cifras. Los importes guardados como decimales se comparan con tolerancia de 10⁻¹⁶ USDT. Las vistas flotantes admiten redondeo. Se inyectaron alteraciones de 14 clases y todas se detectaron.

## Ciclo 2 · Selección, límites y recuperación

- **Hallazgos y corrección.** Un interior posterior puede incluir días de un exterior anterior. Se ocultaron todos los resultados detallados hasta el cierre íntegro, incluidos los motivos por métrica y los estados de evaluación en la actividad. La recuperación y la exportación respetan el mismo cierre. Los descartes totales y la carga de trabajo se mantienen visibles. El ZIP inicialmente solo contenía los ensayos JSON y la tabla general. Ahora incluye también decisiones y operaciones base en CSV y el dictamen con unidades.
- El buscador exige la grilla de 16 ordinales distintos por corte. Al cambiar las aperturas y cierres del primer exterior, se mantuvieron idénticas las huellas interiores y la regla previa. Se ensayaron empate, concentración, caída, pérdidas, efectivo, margen nulo y una media adversa desfavorable. La utilidad se contrastó también mediante la fórmula equivalente para dos utilidades, media menos un cuarto de su diferencia absoluta y menos el cargo por complejidad.
- Cada elección queda en una transacción previa con reloj UTC y huella. Se simularon dos ventanas del programa en el mismo perfil, caída abrupta del coordinador con trabajadores en paralelo y una pausa inmediatamente después de la elección. Se verifican las claves ya escritas al recuperar. En una interrupción abrupta de futuros se cargan además 30 s activos y 30 s CPU por trabajador más coordinador como margen conservador. Límites agotados, falta de espacio o vencimiento impiden seguir. La réplica desde otro diario compara 51 huellas de ensayo, excluyendo telemetría, identificador y fechas de ejecución.

### Dictamen sintético previo a toda adquisición

El [agregado reproducible](../results/discovery-0.28.0/calibration.json) conserva semilla de diseño por referencia a la receta, versiones, huellas, errores Monte Carlo y bandas de Wilson marginales del 95 %. Para cada fila se ejecutaron 12 campañas, cada una con tres elecciones. «Alguno» indica campañas con al menos un corte favorable. «Conjunto» aplica la decisión completa. «Efectivo» cuenta cortes de 36. «Estable» exige el mismo ordinal distinto de efectivo en tres cortes.

| Generador | Alguno / 12 | Conjunto / 12 | Efectivo / 36 | Estable / 12 |
| --- | ---: | ---: | ---: | ---: |
| Ruido independiente | 0 | 0 | 27 | 1 |
| Factor común | 0 | 0 | 20 | 0 |
| Colas pesadas | 4 | 0 | 21 | 1 |
| Volatilidad variable | 3 | 0 | 19 | 0 |
| Alternativa positiva | 12 | 12 | 0 | 3 |
| Alternativa negativa | 12 | 12 | 0 | 1 |
| Señal solo en BTC ficticio | 12 | 9 | 0 | 2 |
| Deriva débil frente a fricciones | 1 | 0 | 19 | 0 |

Se completaron 96 de 96 trayectorias sin sustituciones ni fallos. En la parcial hubo cero atribuciones falsas de 12 bajo la definición registrada. Con cero de 12, el límite superior marginal de Wilson llega al 24,25 %. Un error estándar binomial estimado en cero en ese extremo refleja la proporción observada. No permite descartar una tasa sustancial de falsos candidatos. La proporción de abstención usa el error estándar entre trayectorias, agrupando las tres ventanas. La detección de las dos alternativas fuertes no exige identidad del ordinal.

Se verificaron las 4.896 huellas, compromisos y recuentos. Hubo 4.608 pares configuración–corte, 9.216 interiores y 288 exteriores. Se contabilizaron 9.398 ajustes, 3.496.056 predicciones y 23.040 cuentas por escenario y período contando controles una sola vez. La conciliación abarcó 430.196 largos, 396.932 cortos y 478.375 pagos. Cuatro procesos de un hilo usaron 438,30 s de CPU medidos, 150,56 s de pared y 257.000.986 bytes con el resumen. El contador de procesos se muestreó cada 250 ms o al recibir un resultado, con reserva de 60 s de CPU para cierre y verificación. Los detalles y el diario de intentos quedan fuera de Git y de OneDrive.

**Integridad técnica aprobada para el preflight sin etiquetas. Calibración inconclusa para promoción.** La grilla es íntegra, pero los dos activos simulados y el calendario de 55 días no calibran un universo de cinco activos, regímenes reales, la dependencia de una historia larga ni todas las nulas parciales. No hay ajuste simultáneo para elegir entre generadores. La fase C sigue cerrada.

El 17/12/2026, antes de adquirir precios o tasas, las 1.054 pruebas pasaron en 118,98 s. Las 80 adicionales comprueban el nuevo alcance. El piloto continúa condicionado al registro remoto de este dictamen y a un preflight posterior, separado de toda medición económica histórica.

### Verificación histórica del ciclo 2

El [preflight](preflight-asd-02.md) se publicó y verificó en [af2f87a](https://github.com/Muriciod/quant-backtest/commit/af2f87acc762aa16178669a691a0bf8f15219868) después de 1.091 pruebas aprobadas y antes de las etiquetas. La reproducción requirió dos diarios nuevos. Ambos pasaron la conciliación y coincidieron en 51 de 51 huellas. Las marcas exactas de financiación no estaban en las respuestas. La sensibilidad a ±10 pb en el precio de cada pago aproximado fue nula en efectivo. Para la referencia principal, el efecto absoluto acumulado por corte con el signo más desfavorable fue de 0,01315, 0,00186 y 0,00659 USDT, respectivamente. No es una cota sobre el error real.

| Ejecución | CPU del cálculo | Tiempo activo | Pared con verificaciones | CPU de conciliación | Máximo de RAM de trabajadores | Diario |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primaria | 66,61 s | 38,01 s | 49,94 s | 10,13 s | 696,46 MiB | 11.689.984 bytes |
| Réplica | 66,45 s | 37,89 s | 50,53 s | 10,22 s | 695,36 MiB | 11.689.984 bytes |

La CPU de cálculo suma coordinador y procesos. La CPU de todo el proceso padre, incluido ese mismo coordinador, fue 14,55 y 15,53 s, respectivamente. No se suma como si fueran mediciones independientes. El resumen público se regeneró desde ambos diarios sin recalcular pronósticos. Su SHA-256 es `9d2fa1d07c236489336ae4492bd9fab949c1ccd0a0503fb915c3e6c3696a3e71`. La exportación privada de la primaria pasó la comprobación de todos los miembros ZIP y de las huellas individuales de los 51 JSON. Se recontaron 515.520 decisiones interiores, 7.776 operaciones base interiores y 43.710 pares de hora y activo con efectivo exterior. Generación y verificación de informe y ZIP consumieron 16,02 s de CPU en conjunto. El archivo ocupa 18.695.768 bytes y permanece fuera de Git.

En el [resumen del estudio](../results/discovery-0.28.0/README.md) constan el orden transaccional, el desglose y la decisión. Se cierra ASD-02 en abstención total sin cambios de signos, ventanas, costos, parámetros o umbrales. No se evaluaron los exteriores de reglas descartadas.

## Ciclo 3 · Producto compilado y correcciones

Tras la prueba inicial que detectó la ausencia del selector se integraron las vistas de futuros y se repitió el recorrido en WebView2. La primera revisión de la ficha técnica mostró la política de contado y un umbral inexistente en perpetuos. Se separó la ficha según el contrato. Con texto ampliado a 150 % se detectaron 16 botones por fuera del ancho visible de la tabla. Se incorporó la acción al nombre de cada regla y se repitió la matriz completa. Al cotejar la interpretación con el registro se corrigió la descripción de los siete casos de ruido con algún corte favorable. La primera compilación se volvió a generar para incluir esa corrección y una comparación conjunta de los tres períodos. Los cambios fueron de producto y presentación. No se reabrió la campaña.

### Windows, ZIP y recuperación de la primera distribución verificada

- En Windows 11 x64 se comprobó la versión 0.28.0 en las propiedades del EXE y en la ventana. La acción de apertura predeterminada de Windows inició el EXE extraído en 1,97 s. El proceso principal usó 164,7 MiB al observarlo. Sin Python en PATH, sin consola ni puerto TCP en escucha durante esa prueba nativa. Cerraron los seis hijos. El perfil de prueba tenía preferencias aisladas. El recorrido automatizado usa aparte un puerto efímero local de depuración de WebView2, sin cambiar Windows ni instalar servicios.
- [Prueba del ZIP](../qa/futures_window.py) en otra ruta con espacios y acentos. Se contrastaron SHA-256 y control de cada entrada, rutas, 1.028 nombres y contenido byte por byte frente a la distribución. Coincidieron el SHA de la receta y el del resumen aprobado. La carpeta previa de 0.27.0 conservó íntegros sus 1.022 archivos y su ZIP de 72.521.682 bytes con SHA-256 `a4bede01df6cd358bde54c518e78d155f4de74548aa5d455f28ed509e70d00eb`.
- Ejercicio artificial de cinco contratos, perfil Ahorro y semilla 28003. Con la tarea activa se abrió el glosario en 27 ms en una observación. Se canceló un cierre, se minimizó y restauró y se confirmó otro cierre. El avance pasó de 4 a 5 ensayos minimizado y quedó en 6 tras la pausa al salir. Se verificó el fin de los procesos. En otra apertura se interrumpió deliberadamente **solo la instancia de prueba**. Quedaron 7 ensayos comprometidos y un intento pendiente. Se recuperaron sin duplicados. El cargo conservador de recuperación se mantuvo en el contador. Coincidieron 51/51 huellas con otra ejecución ficticia desde cero. El registro interrumpido conservó su intento abandonado y su cronología propia. La réplica limpia tardó 10,83 s activos con 9,45 s CPU y 177,13 MiB de pico de trabajadores. Huella `0d5fb40bbc1836de9be55ec474f1f7595b3f507f46fd7f30deaf129f315de5a8`. Una tercera prueba ficticia detenida tras 7 ensayos no produjo un veredicto ni permitió reanudarla.
- Se comprobó además la lectura en el EXE de copias temporales de los dos diarios históricos terminados. Se verificaron el veredicto, la huella, la abstención de BTC, la pérdida de NEAR y un cambio de perfil de fondeo sobre el mismo recorrido. Se comprobaron iguales los hashes de archivos originales y copias antes y después. No se inició un trabajador histórico ni se calculó otro pronóstico.
- Dos intentos iniciales de simular otro usuario configurando directamente `USERPROFILE` en el entorno de QA abrieron la ventana pero el controlador web agotó su espera. Se aisló el directorio personal con `HOMEDRIVE` y `HOMEPATH` en el proceso de prueba, comprobando el valor de `Path.home()`. Así se verificó la ventana sin originales. Se abrió el informe y la guía, se bloqueó la reproducción y se ejecutó la demostración ficticia en 5,41 s activos con 329,25 MiB de pico de trabajadores. La huella coincidió con la del ejercicio equivalente desde fuentes. La adulteración del informe en la extracción temporal se detectó antes de mostrar los resultados. La distribución no fue adulterada.

### Interacción y alcance de las pruebas

Se usaron precios artificiales, resúmenes autorizados y rutas temporales. Se abrió cada sección principal. Se probaron el mercado ficticio, la simulación anterior y la guía offline. El agente permaneció aislado y no se activó el monitor en vivo. La desconexión se emuló en el control web. No se desactivó la red del equipo ni se consultaron archivos de mercado reservados.

El [recorrido de futuros](../qa/futures.py) del EXE de `dist` verificó 292 capturas, 73 por presentación. Fue Simple y Avanzado en oscuro y claro, con texto ampliado y contraste alto en Avanzado claro. El panel físico informó 2560×1440 a 100 %. Las combinaciones 1366×768 y 1920×1080 a 100 %, 125 % y 150 % fueron **emuladas** en WebView2. Se revisaron teclado, foco, etiquetas, recortes, tamaño del lienzo, presentación de costos y caída, paginación, revelación explícita del futuro, criterios, fondeo, pausa, historial, exportación CSV y JSON y guía. Las capturas permanecen en carpetas de QA fuera de Git y OneDrive. Las automatizaciones de la ventana nunca aceptaron el inicio del estudio histórico.

El empaquetador avisó de importaciones ocultas ausentes de `pycparser.lextab`, `pycparser.yacctab` y `scipy.special._cdflib`. No se presentó un fallo de ejecución en los recorridos, incluidos Ridge y boosting con los procesos del EXE. No hay firma Authenticode. Quedan fuera de la verificación otras máquinas, pantallas físicas a distintas escalas, lectores de pantalla y el arranque con WebView2 ausente.

El arranque nativo desde `dist` tomó 1,62 s con 164,9 MiB del proceso principal. Se comprobó cierre limpio sin hijos ni puertos TCP en escucha durante el arranque sin depuración. Pasaron además 27 capturas de regresión de contado y 18 del ejercicio aislado del agente, incluido el bloqueo de Paper Trading, cancelación antes de conectar el observador, exportación ficticia y manejo del fallo de SQLite. Los resultados de QA no aportan evidencia económica.

### Revisión de integración del tercer ciclo

El cotejo independiente de los dos interiores por ensayo reprodujo las 48 puntuaciones, los 7.776 cierres y las tres elecciones de efectivo. Se verificaron las seis huellas de los registros y la huella de los 51 resultados. La revisión detectó problemas del producto que se reprodujeron antes de corregirlos.

- El selector sintético de contado ofrecía una quinta familia de perpetuos que el motor rechazaba. [La prueba de ventana](../qa/futures.py) comprueba ahora que se ofrecen exactamente las cuatro familias de contado. También comprueba en la ayuda que la definición de candidato de ASD-02 exige los tres exteriores y el neto adverso agregado positivo.
- [Dos resultados ficticios](../tests/test_futures_runtime.py) idénticos entre sí pero diferentes del publicado podían dar una coincidencia falsa al repetir el primero. El coordinador conserva el ID del progenitor y compara ambas reproducciones contra el estudio publicado. La prueba sustituye el cálculo por un resultado vacío, sin datos ni procesos de mercado.
- Los identificadores de los ejemplos indicaban el signo y el puente admitía filtros por ganancia y pérdida. [Se verifican](../tests/test_futures_results.py) los identificadores neutrales, las 24 horas observables, el rechazo de esos filtros y la revelación de la operación solo a pedido. El informe completo y el muestreo registrado se conservan.
- Una receta dañada impedía llegar al manejo de errores de la ventana. La carga del motor pasa por la protección de inicio. El rechazo de integridad sigue siendo obligatorio.
- En la primera interrupción forzada del nuevo ZIP, entre observar siete ensayos y cerrar el proceso se confirmó el octavo. El control de intento abandonado falló. La [prueba compartida](../qa/discovery_window.py) espera ahora un nuevo despacho pendiente después de identificar los procesos. Se conservan las exigencias de abandono, recuperación, unicidad y coincidencia íntegra.

Las correcciones no cambian la receta ni el circuito económico. Se preservaron la campaña y la réplica. La verificación posterior solo inició trabajos ficticios.

Se verificó también la exportación privada del piloto. Las huellas SHA-256 de los 51 archivos JSON de detalle coincidieron con las publicadas. Se contaron 559.230 decisiones en CSV, de las cuales 43.710 eran exteriores en efectivo. Cada uno de los 7.776 cierres interiores tenía su decisión, cantidad, reloj y neto correspondientes. Se reconstruyó el neto desde el bruto y los costos y, por separado, desde ambos precios de ejecución. La tolerancia fue 10⁻¹⁶ USDT por operación.

### Comprobación del paquete definitivo

La [distribución final](informe-0.28.0.md) pesa 72.650.829 bytes en ZIP. Las 1.028 entradas coincidieron con la carpeta entregada. La apertura nativa desde `dist` tomó 1,74 s con 165,4 MiB de memoria del proceso principal. Desde la extracción en otra ubicación tomó 1,97 s con 164,5 MiB. No quedaron procesos hijos. La copia temporal bloqueó tanto el informe alterado como la receta dañada. El error de receta produjo un aviso propio de Quant Terminal y la causa en el registro local de inicio. También se volvió a comprobar la lectura de las dos copias de los diarios históricos sin modificar las huellas de ningún archivo.

Con la misma semilla artificial 28003, el glosario se abrió en 28 ms en una medición. La aplicación minimizada avanzó de tres a cuatro ensayos y la pausa al salir conservó cinco. La interrupción posterior dejó siete íntegros y un intento abandonado. Se recuperaron los 51 resultados sin repetir los confirmados. Los 51 coincidieron con la réplica limpia, incluida la huella conjunta de la prueba anterior. La réplica consumió 11,03 s activos, 9,05 s de CPU y 177,53 MiB de pico de trabajadores. La cancelación de otra prueba tras ocho ensayos bloqueó el veredicto. Sin originales, el ejercicio ficticio de dos contratos terminó en 5,70 s activos con 329,98 MiB de pico de trabajadores.

En la distribución definitiva se repitieron los 337 controles visuales de la matriz, 292 de futuros, 27 de contado y 18 del agente. No se detectaron recortes de controles, etiquetas faltantes ni desbordamientos. En otra extracción del ZIP también se probó [la recuperación de contado](../qa/discovery_window.py) con precios ficticios. La pausa conservó 15 ensayos. La interrupción posterior dejó 22 completos y dos intentos en curso. Se recuperaron y contrastaron los 75 resultados con una réplica iniciada desde cero. La huella conjunta fue `b1166882e964144fbf9c8ddf679b31106bf507095ea5046fe08c357c08b36159`.

### Recuento de pruebas

La batería empezó con 974 casos. Pasaron 1.100 en 131,02 s y, tras la revisión de integración, **1.103 en 130,67 s**. Una segunda ejecución completa de Pytest aprobó los mismos 1.103 casos en 125,31 s. La diferencia de 129 se descompone en 47 hasta el motor, 33 de selección, recuperación, conciliación y calibración, 37 hasta el preflight, 3 del cierre histórico, 6 de distribución y 3 de regresión sobre filtros y referencia de reproducción. Se preservaron sin cambios las 974 pruebas originales de Pytest. Las pruebas de adquisición usan respuestas o entradas ficticias. Las pruebas de resultados leen el agregado autorizado. La matriz de escritorio se ejecuta por separado de Pytest.
