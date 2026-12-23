# ASD-07 · Notas técnicas y verificación de integración

Versión 0.34.0. Leer junto al [registro inalterado](protocolo-asd-07.md), el [preflight](preflight-asd-07.md) y la [guía](guia-asd-07.md). La [verificación de CAL-034](validacion-cal-034.md) es una prueba de propuestas sobre datos artificiales separada del QA de la cuenta.

## Diseño antes de evaluar desarrollo

- El coordinador mantiene un único escritor SQLite por sesión con sincronización completa y un dueño exclusivo por perfil. Los trabajadores reciben contratos cerrados por tubería. Se usa `spawn`, sin compartir estimadores ni escribir desde los hijos. Un hilo numérico por proceso. Una selección enlaza configuración y lista ordenada de contratos. No se despacha una regla exterior antes de persistir la selección. Nunca se vuelve a proponer después del cierre.
- Ocho propuestas principales por lote automático más controles. El reparto por modalidad es determinista, según propuestas ya emitidas divididas por el peso efectivo. Se conserva espacio para nuevas anclas, especializaciones, combinaciones y horizontes. Dentro de cada grupo de familia, estilo y frecuencia, como máximo seis padres con actividad y señales distintas. El diagnóstico de cada padre precede a las variantes, con tope de dos generaciones. Los controles se enlazan por identidad, incluso si llegan antes de la propuesta. El agotamiento de un lote no cierra la búsqueda.
- La memoria se reconstruye con propuestas, relaciones, conteos de generadores y barreras terminadas. Un interior despachado sin respuesta conserva su cargo. Podrá volver a intentarse con otro cargo si queda presupuesto. Una respuesta completa es única por fase y ordinal. Un exterior despachado sin respuesta cierra la campaña como incompleta. En la calibración, las interrupciones se registran como paneles faltantes sin repetición.
- Los datos y cachés del simulador están separados por fase. Calendarios por reloj y universo, variables vectorizadas y modelos por tramos, contrato, método, horizonte y corte. Una coincidencia de señales no implica una coincidencia de salidas, precios o tamaño. La huella económica incluye ambas cuentas, todas las operaciones, los diagnósticos y las decisiones por ensayo. Excluye el tiempo de ejecución.
- Para la asignación de riesgo se usan los últimos 20 retornos completos del tramo inmediatamente anterior al primer corte de la fase y desviación típica poblacional. Se exigen 21 cierres. La cartera distribuye 10.000 USDT una vez. El residuo decimal del reparto a ocho posiciones queda en el último símbolo del orden fijo. No se transfieren garantías durante la evaluación. Se registran cotas de margen, riesgo, mantenimiento y nominal al abrir. La caída máxima usa la peor de los compartimentos. El control de volatilidad reduce a la mitad el riesgo por operación en volatilidad alta. La referencia pasiva usa una compra por símbolo y tramo, hasta la última apertura ejecutable, bajo el mismo tope de entrada.
- Se conserva el modelo de órdenes de ASD-06. Una orden conocida al cierre de la barra i se intenta en la apertura i+2. El costo adverso, las liquidaciones, la granularidad y el orden intravela son supuestos de simulación. Los controles de ejecución se informan separadamente. La señal de transición compara las etiquetas de dos días sucesivos ya conocidos. Las salidas y la ocupación pagan los costos de los cambios efectivos. No se eligen ganadores del día.
- El reloj de entrenamiento se comprueba antes de elegir. Cada tramo aporta sus ejemplos después del calentamiento y de excluir etiquetas que crucen su frontera. La suficiencia de las variables y las clases se comprueba en el prefijo. Los cortes son comunes. El último ajuste solo usa datos de desarrollo. Un error impide la selección. Se registran Brier o MSE frente a un predictor simple además del resultado económico incremental frente a la misma regla sin filtro.

## Matriz cerrada del QA económico

[Integración](../qa/lab_history34.py) en un diario separado. En total 36 casos distintos. Son las tres anclas en seis pares de modalidad y reloj, cinco modelos en persistencia diaria y en reversión residual a una hora, dos carteras de recuperación en 4 h, dos especialistas de la transición con lados opuestos, dos políticas de margen a 5×, una salida parcial de siete días y una referencia de entrada demorada. Un proceso, un hilo, hasta 1.800 s de pared y CPU, 2 GiB de RAM y 512 MiB de disco. Tope absoluto de 96 cargos, incluso si se interrumpe. Una serie cerrada no se abre nuevamente.

Solo prefijos de 2021–23 y simulación de 2023. Sin propuesta adaptativa, elección de parámetros ni cálculo económico de 2024. El verificador reconstruye con aritmética decimal independiente ambas cuentas a partir de las cantidades, los precios de referencia de cada movimiento, los pagos y las tasas registradas. Controla cantidad pendiente tras cada parcial, costos de entrada y salida, nominal, margen, crédito o débito de fondeo, penalidad, PnL bruto y neto, R y saldo. Comprueba el retardo, las fronteras de etiqueta, la integridad del diario y las huellas. Este procedimiento concilia la contabilidad y los relojes. No prueba la exactitud de las hipótesis intravela en un mercado real.

## Rendimiento medido en ficticios

Equipo Windows x64, Ryzen 7 5800XT, ocho núcleos físicos, 16 procesadores lógicos y 32.690 MiB de RAM. Al empezar la serie comparable quedaban 7.917 MiB de RAM y 14.366 MiB de disco. La CPU del equipo estuvo al 100 % con otras aplicaciones activas. Las cifras corresponden a esa situación. La [medición](../qa/lab_scale34.py) usa el mismo orden de propuestas y escenarios en dos rondas, 1–2–4 y 4–2–1. Se incluye preparación, creación de procesos, cálculo, persistencia, verificación del diario y exportación compacta. La auditoría independiente posterior de cada detalle queda fuera del cronómetro.

| Trabajadores | Tiempo total por ronda, s | Ensayos/min | Simulaciones/min | CPU media, s | Pico muestreado, MiB | Escrituras del coordinador, MiB |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 137,44 y 144,38 | 221,42 | 442,85 | 76,27 | 227,46 | 75,56 |
| 2 | 93,44 y 88,53 | 342,92 | 685,83 | 80,18 | 424,75 | 75,01 |
| 4 | 73,88 y 83,52 | 396,46 | 792,93 | 87,63 | 836,34 | 74,92 |

Tasas calculadas con la suma de cargos dividida por el tiempo total de ambas rondas. Las escrituras incluyen el tráfico de E/S del proceso y no equivalen a bytes definitivos. El pico incluye los trabajadores y el incremento de RSS del coordinador durante el cálculo. No incluye la ventana ni todos los picos transitorios de exportación. Los [recibos](../results/discovery-0.34.0/benchmark.json) conservan las mediciones individuales.

| Trabajadores | Arranque | Carga | Ajuste | Cálculo | Guardado | Envío y recepción | Espera |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 17,39 | 0,33 | 0,20 | 78,12 | 29,51 | 1,36 | 99,53 |
| 2 | 19,27 | 0,51 | 0,61 | 80,24 | 29,85 | 1,32 | 48,52 |
| 4 | 18,00 | 1,00 | 1,04 | 93,10 | 40,03 | 1,45 | 25,57 |

Segundos medios. Carga, ajuste y cálculo se acumulan entre hijos, por lo que se superponen. La espera del coordinador incluye arranque, cálculo y comunicación. Envío y recepción miden serialización y transferencia en las tuberías una vez disponibles. No sumar estas columnas para estimar duración.

- En las seis corridas se validaron por separado 678 propuestas, 520 cargos interiores, 1.040 simulaciones y 240 usos de ajustes válidos. Las primeras 15 propuestas con filtro y sus controles ponen a prueba el reúso. Se completaron dos lotes de la agenda automática. Hubo 38 propuestas principales evaluadas y 486 controles con cuatro filas compartidas. Ninguna selección exterior. Se cotejaron detalles completos, incluidas señales, operaciones, fondeo, modelos y saldos. Huella sin duraciones `2a5f518b3b2541288b72263c4b323fa1690f2ed7af8328ecc9262e88735654ae`. Órdenes de propuesta y decisión `55bb6bc2902a410201a5a72c886e8fe8bbaa45b8c08346ebc5ea990c278e1a19`.
- La caché privada aportó 225, 210 y 180 aciertos en 240 solicitudes según el perfil. Se reutilizan indicadores y ajustes solo dentro de su fase. En esta prueba la carga acumulada fue de hasta un segundo promedio. Con ese peso y los consumos de RAM medidos, no se introdujeron copias compartidas, mapas de memoria ni dependencias nuevas para leer los paneles. El costo real de preparar tres años puede ser mayor.
- El prototipo previo usaba prioridad reducida en paralelo y barreras por grupo. Sus cuatro recorridos completos dieron 270,1, 281,4, 131,6 y 52,0 ensayos/min. En el quinto, dos procesos completaron solo 170 cargos. El coordinador cerró al reservar tiempo y la comprobación rechazó el tamaño desigual. No se intentó la sexta pasada de ese prototipo. También se guarda un ensayo inicial de 320 cargos. La implementación medida usa prioridad normal, repone el trabajo de cada hijo y mantiene la recepción en orden. Entre versiones también fueron ajustados los controles pasivos. Los prototipos no forman parte de la estimación de aceleración.
- En la implementación comparable, dos y cuatro trabajadores aumentaron el rendimiento un 54,9 % y un 79,1 % respecto de uno. El criterio automático toma el perfil más pequeño que llega al 95 % del mejor ritmo compatible con la memoria y con la mitad de los núcleos físicos, con un mínimo de uno. El límite experto se mantiene en cuatro. Esta comparación entre perfiles del mismo investigador no mide aceleración frente a ASD-06 ni garantiza velocidad sobre mercados.
- `qa.lab_writes34` comparó 150 transacciones completas por recorrido, dos por modo. Los tiempos fueron 2,88 y 3,34 s con DELETE, 2,79 y 2,85 s con TRUNCATE, 3,37 y 3,19 s con PERSIST. Misma huella de resultados. Se mantuvo el primer modo y la sincronización completa, sin dejar un diario de reversión persistente.
- En los 520 detalles de una ronda de un proceso, la representación original ocupó 147.050.072 bytes. Se volvió a comprimir cada detalle con zlib a niveles 1, 3, 6 y 9, se verificó la recuperación exacta y se sumaron longitudes. Fueron 49,22, 46,17, 42,56 y 41,96 MB con 1,84, 2,75, 5,42 y 9,05 s de CPU. Se conserva el nivel 3. El ZIP compacto pesó entre 491 y 493 kB en la serie. El informe de entrega incluye además desglose por lado, actividad y los prefijos de entrenamiento. Su tamaño dependerá de la campaña.

### Capacidad de una noche

El perfil de cuatro reserva 5.632 MiB de RAM y exige además 1.024 MiB libres. El diario y las exportaciones reciben hasta 8.192 MiB. La recomendación resta la reserva mínima de 10.240 MiB y un margen de 256 MiB al espacio libre, y redondea la cuota hacia abajo en múltiplos de 128 MiB. El inicio vuelve a comprobar las condiciones. No se elimina ningún registro para hacer espacio.

Para una estimación local, tomar el menor de los siguientes topes y admitir un cierre anterior por agotamiento o estancamiento.

- 120.000 cargos totales, 240.000 propuestas y hasta tres despachos exteriores incluidos.
- Tiempo activo a ritmo sintético. 396,46 × 480 × 0,94 daría unos 178.885 cargos interiores sin límites adicionales. El histórico tiene más barras y puede cambiar drásticamente el ritmo. La reserva de tiempo no garantiza que alcance para terminar el exterior.
- Tamaño del diario. En la prueba se midieron unos 95.300 bytes por cargo, incluidos eventos y controles. Con cuota de 3 GiB, un 40 % para la búsqueda daría unos 13.500 cargos. Con 8 GiB serían unos 36.000. Son ejemplos condicionados a la misma densidad de operaciones. Las políticas de 15 minutos pueden requerir mucho más espacio. Los índices de almacenamiento se comprueban al avanzar.

El [recorrido seco](../qa/lab_agenda34.py) alimentó el planificador con diagnósticos ficticios, sin simular precios. Se agotó después de 622 lotes, 49.559 propuestas y 32.113 identidades, 4.624 principales. Las generaciones 0, 1 y 2 aportaron 1.399, 2.531 y 694 principales. El reparto inicial 60/40 cambia si se agota una modalidad. La trayectoria de la agenda depende de las respuestas y de los límites. Este conteo no mide rentabilidad ni fija la cantidad de ensayos que tendrá el titular.


## Comprobación de búsqueda y recuperación

En la [prueba funcional con cuatro procesos](../qa/lab_scale.py) se pidió una agenda sintética de 1.803 cargos, con tres reservados al exterior. La búsqueda cerró al alcanzar los 1.800 interiores. De 2.591 propuestas, 776 fueron duplicados y 15 identidades quedaron pendientes. Las 223 propuestas principales y los 1.664 controles incluyen 87 estrategias con ambos roles. Se completaron 28 lotes. Hubo 71 principales de persistencia, 76 de reversión residual y 76 de recuperación. La agenda nueva produjo 121 de primera generación y 102 derivadas, 93 de primer nivel y nueve de segundo.

El ejercicio produjo 205 trayectorias activas diferentes, 106 principales con bruto positivo, 53 con neto positivo y dos elegibles. Solo una pasó a la fase siguiente. El registro `seleccion.json` precede al cargo exterior 808. Ese caso ficticio perdió y quedó descartado. El exterior artificial de 30 días tampoco permite reunir ocho bloques de siete días. Esta corrida comprueba el funcionamiento y la conservación de los descartes. La detección de mecanismos artificiales se estudia por separado en CAL-034.

Se contabilizaron 881 usos de ajustes válidos y 70 fallidos. Todos los fallidos fueron de Ridge en siete configuraciones sin prefijo suficiente tras calentamiento y purga. Se registraron 417.960 predicciones y 24.545 activaciones aceptadas por el filtro, antes de ocupación y margen. Un uso puede proceder de caché. No se sustituyó por una regla sin entrenar ningún ajuste inviable.

- 208,062 s activos, 337,047 s de CPU y 380,41 s hasta completar las comprobaciones. Última lectura de memoria de la sesión de 1.057,17 MiB. Diario de 175.906.816 bytes, ZIP compacto de 2.147.857 y privado de 164.669.522. Huella económica de 1.801 detalles `da8a98c32a750993d86e61b688925176e8b09f145b08a872391895dfc12aad14`.
- Se verificó por separado el ZIP compacto, usando sus 15 huellas, el protocolo, todos los cargos, el orden de selección, el único detalle exterior y las huellas conjuntas de resultados. No contenía rutas de usuario ni credenciales conocidas. Ninguna llamada externa del investigador.
- La ventana WebView2 pasó 57 comprobaciones del recorrido de investigación, editor, diagnóstico, confirmación cancelada, escalado, pausa, reanudación, operaciones y exportaciones. En un perfil sin datos ni CLI se comprobó un panel de desarrollo de CAL-034, limitado deliberadamente a 180 cargos. El sello precedió al resultado. La verificación publicada y la evaluación final quedaron cerradas.
- Se contrastaron los casos de [cuenta](../tests/test_lab_account.py), [cartera](../tests/test_lab_portfolio.py) y [conciliación independiente](../tests/test_lab_history34.py), incluidas salidas parciales, fondeo, demoras y liquidación. El historial de ASD-06 reprodujo los recuentos desde el diario sin recalcular precios. Sus dos huellas de archivo coinciden con la auditoría.


## Dictamen previo al QA histórico

**GO técnico acotado al control de integración de 36 casos**, sujeto a verificar la publicación de este dictamen en `main`. La matriz se identifica mediante el SHA-256 del JSON canónico `a0bf6d2460932ffb9a4c2a28491ef29be85064d729c5768f32fd2143136dd84e`. Su ejecución íntegra con las series ficticias de prueba, bloqueando el lector de mercados reales, permitió conciliar 3.280 operaciones base y 2.781 adversas con 5.244 pagos en total. Se registraron 70 usos de ajustes válidos y 65 fallidos sobre esos prefijos de duración reducida. Los mismos controles de cantidad, precios, costos, pagos, fechas y saldo se aplicarán en desarrollo.

La revisión verificó la compatibilidad de diarios de 0.33 en modo de lectura. Se comparó la huella de la copia de un ejercicio de doce cargos antes y después de consultar el informe y el detalle desde el escritorio. No se ofrecieron reproducción ni reanudación. Se comprobó el rechazo de inicios históricos y de la evaluación reservada desde código sin el EXE, la selección previa a cualquier cargo exterior, la conservación de cargos interrumpidos y el cierre del canal de propuestas al congelar.

La suite completa `python -m pytest -q` terminó con **1.929 pruebas aprobadas** en 1.079,67 s, 181 más que las 1.748 informadas en la entrega anterior. La primera pasada de integración registró 1.917 aprobaciones y seis fallos. Cinco superaron las esperas de procesos en ahorro con la CPU ocupada. La sexta suponía que quedaba RAM suficiente para el perfil nocturno de CAL-032. La segunda, iniciada antes de cambiar esa prueba, registró 1.926 aprobaciones y dos fallos, RAM y agotamiento de tiempo en la recuperación de CAL-032. Se comprobaron explícitamente memoria suficiente e insuficiente en el test del puente. La última pasada usó prioridad normal de Windows para los descendientes de pruebas ficticias que bajaban su prioridad. No se cambiaron el plan de energía, los procesos ajenos, los protocolos ni los plazos de prueba. El antiguo modo de ahorro puede demorarse en equipos saturados.

Este dictamen habilita únicamente la matriz cerrada con precios y etiquetas hasta 2023. En el QA quedan excluidos la búsqueda de candidatas, el ajuste de parámetros por el resultado y el uso económico de 2024. No habilita la primaria del titular, la reserva de CAL-034 ni confirmación científica.


## Resultado cerrado del QA histórico · 23 de diciembre de 2026 UTC

Se publicó y cotejó el dictamen en `1f2566bc8df2d71c06fbefc5450cb25845934d54` antes del primer cargo. El control se ejecutó una sola vez en un diario separado. La lista de acceso comprobó 60 lecturas de 15 paneles distintos de 15 minutos de 2021, 2022 y 2023, cinco contratos y cuatro frecuencias de trabajo. Los prefijos terminan antes del 1 de enero de 2024. La simulación cubre solo los tramos válidos de 2023. No se abrió el panel exterior. Sin búsqueda, cambio de parámetros, elección de finalistas ni uso de la reserva.

**Se completaron los 36 casos y 72 simulaciones.** Cero cargos anteriores, interrupciones o repeticiones. Tiempo registrado de 20,672 s y 18,188 s de CPU con un proceso. El diario ocupa 6.443.008 bytes. Se comprobaron sus 74 eventos, la cadena de huellas, cada detalle y el control de integridad SQLite. Una segunda conciliación tomó directamente los flujos de los precios ejecutados, cantidades, pagos, penalidades y comisiones. La primera había reconstruido además los precios desde las referencias y costos. Se verificó el saldo de cada escenario con una tolerancia de 0,00000001 USDT. Cero ejecuciones indeterminadas. Doce casos intravela ambiguos en el conjunto de operaciones bajo la prioridad conservadora del protocolo.

| Escenario | Operaciones | Long | Short | Más de 24 h | Pagos | Bruto positivo | Neto positivo | Neto negativo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 7.620 | 3.635 | 3.985 | 1.163 | 12.342 | 8/36 | 4/36 | 32/36 |
| Adverso | 6.065 | 2.897 | 3.168 | 1.120 | 11.393 | 7/36 | 4/36 | 32/36 |

En base, 28 perdieron antes de los costos y otras cuatro pasaron de ganancia bruta a pérdida neta. Los resultados dependen de reglas, períodos y mercados compartidos. No se suman las ganancias ni los saldos de distintas simulaciones. En conjunto hubo 3.346 operaciones con varios pagos, hasta 22 por operación, 16 salidas parciales y una permanencia máxima de siete días. Ambas carteras llegaron a cinco posiciones simultáneas dentro del capital inicial de 10.000 USDT. No hubo liquidaciones en estos casos. Ese camino se probó con precios artificiales.

El reloj real del archivo puede apartarse unos milisegundos del límite de barra. Se cotejaron el orden y las dos fronteras de todos los pagos. En 1.370 operaciones entre ambos escenarios, el primer pago cayó en el primer segundo tras la entrada. En el ejemplo de 22 pagos, la entrada se registró el 19 de marzo de 2023 a las 00:00:00 UTC, el primer pago 13 ms después y el último coincidió con la salida del día 26 a las 00:00:00. La convención registrada incluye pagos estrictamente posteriores a la entrada y hasta la salida inclusive. La ejecución de mercado a esa precisión queda sin verificar. Se preservaron tasas, relojes y reglas de contabilización.

### Verificación del entrenamiento

Las diez políticas con filtro produjeron 135 ajustes válidos y cero fallidos. Se probaron los cinco modelos en cuatro contratos a 1 h y en cinco contratos a 1 día, con tres cortes en cada caso. Las 179.645 predicciones y 17.235 activaciones previas al filtro corresponden a denominadores distintos. Pasaron 2.812 activaciones, antes de las restricciones de ejecución.

| Corte UTC | Muestras de 1 h | Muestras de 1 día | Menor recuento de clase diario |
|---|---:|---:|---:|
| 1 ene 2023 | 4.096 | 663 | 313 |
| 1 jul 2023 | 4.096 | 844 | 399 |
| 1 ene 2024 | 4.096 | 976 | 465 |

El caso 19 de persistencia diaria con Ridge y horizonte de tres días tuvo 15 ajustes. El último ejemplo diario termina el 9 de noviembre de 2023. El tramo anterior al hueco aportó 976 muestras por contrato y el siguiente aportó cero. En 25 tramos de predicción diarios, correspondientes a los cinco modelos por cinco activos, faltó calentamiento tras el hueco. El motor registró las abstenciones y no empalmó precios. En los tramos disponibles de 2023, Ridge produjo 1.565 predicciones, filtró 230 oportunidades, admitió 78 y la cuenta base cerró 27 operaciones. El caso tuvo pérdida bruta, retorno neto de −0,1309 % y actividad insuficiente. La corrección de entrenamiento se verifica con una política nueva, sin volver a evaluar la descartada de ASD-06.

### Lectura de evidencia y capacidad de disco

[Recibo del control](../results/discovery-0.34.0/history-qa.json), SHA-256 `019c71fde2a03057e415184bfb80ab666ae98a52367b7d8a9454e76d0868137f`. Huella de resultados `8bc06ed96c3237ed2c76dcea049c333ef1c66db44376485018babcd7849e060c` y económica sin tiempos `3155bd89718ea8aa54399b5a61bbe9775518efd419e1226d1536b0e14c9c8f55`. Para revisar los casos usar el recibo o `qa.lab_history34.receipt` sobre el diario cerrado. No volver a lanzar el control.

La media observada fue de 178.972 bytes por cargo en el diario técnico. La fila de informe que añade el motor de campaña representaría 5.418 bytes más en promedio. Dividiendo el 40 % de la cuota por 184.391 bytes se obtienen unos 2.330 cargos por GiB. Con 2 GiB serían aproximadamente 4.660, con 3 GiB cerca de 6.990 y con 8 GiB unos 18.630. Esta referencia incorpora operaciones reales simuladas sobre 2023, con una mezcla fija de casos. La agenda, el tamaño de los registros, la actividad, el tiempo disponible y los pagos pueden cambiar en la campaña. Es una estimación de capacidad de almacenamiento. No se extrapola una tasa de cálculo histórico a partir de este control.
