# Diagnóstico del investigador · CAL-032

**El fallo reproducible más claro está antes del ranking.** En desarrollo, la referencia no propuso la regla de flujo bidireccional en ninguno de los tres cortes. La misma regla, sin acceso a precios futuros, pasó sola y ganó al insertarla en el último puesto. Cambiar la cobertura permitió que ganara autónomamente. Hay otros fallos. Una ventaja rara se quedó sin actividad, una débil no cubrió costos, otra caducó y una interacción siguió sin proponerse. El diagnóstico no acredita potencia.

[AUDITORÍA de los registros de 0.31.0](auditoria-asd-05.md) · [mediciones ficticias completas](../results/discovery-0.32.0/development.json) · [banco de desarrollo](../qa/cal_development.py) · [pruebas de selección](../tests/test_cal_engine.py) · [economía y cronología](../tests/test_cal_economy.py)

## Mismo motor y distinta pregunta

Desde [la vista ASD-05](../quant_terminal/ui/78-multi.js), el servicio local despacha hacia [Multi](../quant_terminal/discovery/multi/runtime.py), contrato, supervisor y [campaña](../quant_terminal/discovery/multi/campaign.py). «Deep Research» designa un presupuesto, no un modelo. La [pantalla anterior](../quant_terminal/ui/74-alpha.js) inicia ASD-04 y su propio selector. Los cuatro recorridos de ASD-05 usan cinco contratos, márgenes y costos de la receta, cuenta conjunta de 10.000 USDT y ambos sentidos. La etiqueta de un sintético antiguo se usaba para generar el panel y para diagnosticarlo, nunca como columna.

| Componente | Histórica ASD-05, primaria guardada | Sintético de prueba ASD-05 | Calibración y suplemento ASD-05 | Deep Research sintético ASD-05 |
|---|---|---|---|---|
| Generación | Verificación del manifiesto y carga local solo en EXE | Generador de 63 días | 17 escenarios, nueve comunes con ASD-04 | Espejo artificial de 730 días |
| Visible | 2021–22, 15/60/240 min | Año ficticio 2000, 60/240 | Igual a prueba | 2001–02, 5/15/60/240, solo ficticios |
| Propuestas | Gramática, seis anclas EMA y diez de margen | Misma, no llega al ordinal 28 | Igual a prueba | Misma con reloj adicional |
| Ajustes | Ridge, boost, hist o regla. Ocho columnas, ajuste agrupado y purgado | Idéntico, menos barras | Idéntico | Idéntico |
| Caché | Por proceso y panel, clave de reloj, horizonte, modelo y ventana | Igual | Panel nuevo por corte, reutilización de exteriores idénticos por regla | Igual a primaria |
| Adaptación | Primeros 400, luego 333 lotes de 100 por corte con dos trabajadores | 12 + 8 | 12 + 8, con controles de selección posteriores | Mismo dimensionamiento por trabajadores que la primaria |
| Poda y riesgo | Cortar ante fallo grave base o adverso | Igual | Igual, verificación adicional de podas del objetivo parcial | Igual |
| Escala | 101.100 ensayos en total | 60 | 60 por repetición, hasta 3.400 repeticiones | 101.100 con dos trabajadores |
| Selección | Mejor elegible o efectivo, tres decisiones cerradas | Igual | Brazo primario igual, especialistas y controles aparte | Igual |
| Exterior | Tres ventanas de unos cuatro meses, base y estrés, sensibilidades aparte | Tres de ocho días | Mismas puertas, sin detalles extensos | Mismas ventanas que primaria en calendario ficticio |

CAL-032 ejecuta [el selector congelado](../quant_terminal/discovery/diagnosis/reference.json) y [una variante](../quant_terminal/discovery/diagnosis/engine.py) sobre el mismo prefijo, presupuesto de ensayos y techo de propuestas. Usa firmas de cierres, incluso para la referencia reducida. El informe antiguo reducía la firma a métricas en calibración, sin intervenir en la elección de la referencia. La coincidencia con su elección y sus costos se prueba en fixtures. La escala representativa de CAL-032 retiene 15/60/240 min del histórico y excluye 5 min. En todos los tamaños el calendario de cada par es idéntico.

## Registro de hallazgos y decisiones

| Observación y gravedad | Alternativas y prueba discriminante | Resultado, tratamiento y regresión |
|---|---|---|
| Alta, 60 ensayos dan cobertura escasa | Ausencia de adaptación frente a omisión estructural. Contar lotes, padres y ordinales en [calibración](../quant_terminal/discovery/multi/calibration.py) | Hay 41.339 intentos de mutación. La primera propuesta fresca de flujo correspondería al ordinal 17, ya ocupado por mutación. En los cortes sin colisiones con padre, no puede aparecer. Limitación de diseño. Pruebas de agenda, cobertura e inyección |
| Alta, el oráculo gana y el ciego falla | Contrastar ventaja inaccesible, riesgo, rival de mayor score y omisión con [cuatro controles](../quant_terminal/discovery/diagnosis/experiment.py) | En hidden el signo se oculta, en rare no alcanza la actividad y en both falla la propuesta. El contador anterior no permite distinguirlos. Pruebas de oráculo oculto, caducidad, ganador por ruido y efectivo |
| Alta, 120 Long | Inversión doble, clase incorrecta, caché cruzada o concentración de pronósticos. Reflejar precios y cambiar modelo, lado, inicio y horizonte | Regresión continua, sin clases. Claves independientes, lados suman la predicción conjunta. Otros boost generan Short. Causa exacta histórica incierta por falta de registro direccional previo al veto. Se instrumentó cada lado, sin alterar signos |
| Media, sobran configuraciones idénticas en comportamiento | Comparar huellas de regla, señal, orden, exposición, cierre y PnL de dos márgenes | flat1 y flat2 coinciden salvo regla y garantía. No implica identidad futura. Un representante por firma activa solo para elegir padres en la variante. Pruebas de firmas y empates |
| Media, generalistas, 4 h y reglas simples | Comparar tasas por ensayo, oportunidad y día en la auditoría, igualar horizonte y horas aquí, y añadir confirmación redundante | Persisten diferencias de actividad y costos. A igual trayectoria una confirmación resta 0,10 pb. La evidencia no aísla una prima propia de 4 h. Se conserva la [puntuación](../quant_terminal/discovery/multi/search.py) y el efectivo |
| Alta, objetivo 2R excepcional | Barreras, precio efectivo, ambigüedad o tamaño. Casos exactos Long y Short, con y sin costos | En [Book.exits](../quant_terminal/discovery/multi/margin.py) llegar al objetivo no garantiza cobrar 2R. Se observa al cierre, se toma el peor entre barrera y apertura siguiente. Sin cambio de economía. Regresiones de objetivos, liquidación, déficits, funding y dobles toques |
| Alta, riesgo de sesgo temporal | Desplazar extremos y precios futuros en 15/60/240, contrastar contexto disponible y purga | Se mantienen señales y elecciones anteriores. [Regresiones de indicadores](../tests/test_multi_signals.py), purga y datos defectuosos. Se rechaza un prefijo con columnas ajenas o longitud incorrecta |
| Alta, reanudación en el prototipo nuevo | Reutilizar un lote y recomputar con caché fría | La huella incluía contadores variables de ajuste. Ahora los totales se derivan de las filas y el uso de caché se informa aparte. Regresión de lote guardado y orden incorrecto |
| Media, dos generadores nuevos necesitaban corrección | Medir salto en apertura y signos de funding en el nulo | Una caída intravela no creaba hueco y un pago siempre positivo subsidiaba al Short. Se corrigieron en CAL-032 antes de la reserva. Pruebas de salto del 15 % y pagos centrados. Se conservaron ambos resultados previos en verification y los nuevos en corrections |

## Señal, reloj y cartera

```text
UTC, ejemplo de una hora
10:00          11:00                           12:00                   16:00
abre i         cierra i, disponible, decisión  abre i+2, intento        vence h=4
               abre i+1, envío lógico          fill y margen            si sigue abierta
               └──── una barra de demora ──────┘
```

El reloj de envío es lógico, sin latencia medida de una bolsa. La apertura i+1 comparte el instante del cierre, se la excluye por contrato. El experimento i+1 se limita a una cuenta ficticia y cambia su trayectoria. El último contexto completado usa la división entera del cierre por la duración lenta. Los pivotes requieren dos barras posteriores al extremo, el quiebre se conoce al cierre, FVG usa dos barras anteriores y un cuerpo intermedio, el bloque se publica al cumplir el quiebre y ATR. Retesteo consume la primera visita. El VWAP móvil usa 20 barras y la recuperación diaria se reinicia en UTC. [Implementación](../quant_terminal/discovery/multi/features.py).

Calentamiento de 168 h. Entrenamiento hasta antes de la ventana menos 36 h, hasta 2.048 orígenes por activo y etiqueta de aperturas i+2 a i+2+h. La última etiqueta termina estrictamente antes de la validación. El escalador se ajusta solo en entrenamiento. Las últimas 36 h de señales se ponen a cero. Se aprueba una magnitud estimada en pb mayor que costo estimado más umbral, sin convertir el filtro en una comisión. La ejecución aplica sus costos reales de receta. En pair, la segunda regla es el cruce EMA en tendencia de los cinco activos, aun si la primera es especialista. Se anulan los opuestos y prevalece el mayor módulo de los coincidentes. La [traza](../quant_terminal/discovery/diagnosis/trace.py) reconstruye la rama principal y contrasta la salida combinada exactamente. Separa setup bruto de una señal armada que puede seguir vigente, la primera exclusión del total solapado y los vetos de cartera del rechazo de una regla. Ejemplos por activo y lado en una ventana interior por selección o por muestra ante abstención y en cada exterior causal. El instante de entrada de un ejemplo es el primer intento posible. No implica ejecución.

Reflexión lineal alrededor de 100 con máximo y mínimo intercambiados, volumen constante y marcas reflejadas. Invierte los patrones contrastados, sin exigir simetría a cocientes, ATR relativo, límites de garantía, costos sobre nominal, funding o redondeo. El modelo alinea el retorno firmado con la dirección una vez, después devuelve magnitud residual con ese lado. No se exige una cuota de Short. En apertura, funding puntual de la posición anterior, liquidación, salidas y luego entradas. Pagos tardíos por su reloj y extremos adversos después. Sin inferir el orden intravela. Con entrada 100 y ATR 2, tight implica distancia 1,50 y objetivo 103 o 97. Apertura siguiente en 101 o 99 cobra un punto bruto, con 13,29787234 unidades tras provisionar 0,38 por unidad. [Pruebas originales de margen](../tests/test_multi_margin.py).

A nominal fijo los cinco multiplicadores 1, 2, 3, 5 y 10 producen 64,413685 USDT netos en la trayectoria controlada. La garantía baja de 7.497,56 a 749,76. Al permitir variación por los topes registrados, 3, 5 y 10 en ambos modos dan exposiciones máximas 1,5000, 2,0000 y 2,3265, riesgo máximo 64,43, 85,88 y 99,88 USDT. No hay perfiles ampliados 1× y 2× en la receta. Mantenimiento de 50 pb hasta 5.000 y 100 pb marginales después, duplicados en estrés. Ninguna alteración de la receta de margen.

## Pruebas emparejadas de desarrollo

Una propuesta por reloj, 60 señales idénticas, 60 cierres, 12 días y 720 horas de posición por reloj con horizonte exógeno común de 12 h. El neto base fue 2,39868 % en 15 min y 2,57927 % tanto en 1 h como en 4 h. Costos 60,04 y 42,04 pb de capital. Bajo estrés, 1,79751 % y 2,15839 %. Estos horarios de control no amplían la gramática.

Seis reglas de flujo de 1 h, cuatro barras, mismo capital y presupuesto de un ensayo por regla en el primer corte. La generalista tuvo 390 oportunidades en 21 días frente a 78 por activo en los mismos 21 días. Con ventaja repartida, 376 ejecuciones y 1.504 horas frente a 78 y 312 por especialista. El score conjunto de 2.651 pb superó los individuales de 753–812 pb. Con ventaja solo en NEAR, el conjunto hizo 342 cierres en 1.368 horas, 406 pb adversos frente a 808 pb en NEAR con 78 cierres. Los cuatro especialistas distractores fallaron. Agregar propuestas de cinco cuentas separadas no reproduce el límite de la cartera conjunta. Son efectos deliberadamente grandes.

| Desarrollo, una campaña por fila | 0.31 | Cobertura sola | Vecinos solos | Padres distintos solos | Conjunto 0.32 |
|---|---:|---:|---:|---:|---:|
| Long | 1 | 0 | 1 | 1 | 0 |
| Short | 0 | 1 | 0 | 0 | 1 |
| Bidireccional | 0 | 1 | 0 | 0 | 1 |
| Localizada | 0 | 0 | 0 | 0 | 1 |
| Interacción | 0 | 0 | 0 | 0 | 0 |
| Nulo iid, candidatura genérica | 0 | 0 | 0 | 0 | 0 |
| CPU de búsqueda en segundos | 13,02 | 16,88 | 12,03 | 13,13 | 16,92 |

Un 1 en positivos exige el mecanismo y la decisión económica. Long y Short produjeron candidaturas genéricas en ambos motores. Una alternativa como Donchian puede ganar el ranking de una tendencia sin ser la EMA objetivo. La regla inyectada ganó en ambos motores en bidireccional, localizada e interacción. La primera exploración con más vecinos ya mostró la pérdida en Long, los aciertos de flujo y la ausencia de interacción. Se reservaron dos lugares para propuestas ordinarias en el segundo lote. La selección de padres distintos limita duplicación sin mejora demostrada por sí sola. En verificación de 17 casos con ruido uniforme, ambos reconocieron Long y Short, solo la variante reconoció bidireccional y localizada, ninguno reconoció interacción. Cero candidaturas en los cinco nulos. Es desarrollo y verificación de código, sin inferencia confirmatoria.

Con otra pareja de paneles, ahora de tres frecuencias, ambos motores tuvieron 60 y luego 180 ensayos, por prefijos de los mismos lotes. Solo la variante recuperó both en ambos tamaños. Con 1,5 s de CPU por corte y contando lotes completos, la referencia completó 80 ensayos y la variante 60, con el mismo resultado. En iid ambos completaron 60 a tiempo igual y ninguno dio candidatura en ningún nivel. Añadir traza costó entre 0,14 y 0,34 s de CPU por par en esas mediciones secuenciales. El dictamen fue idéntico sin instrumentación.

En 730 días, lotes 400 + 100 por corte, 1.500 ensayos por motor, la referencia tuvo 201 elegibles y ninguna coincidencia, la variante 214 y cinco, con coincidencia de signo 1 en los tres ganadores. La inyección pasó en ambos. CPU de búsqueda 44,16 frente a 55,02 s. Corrección con traza 16,52 s, sin traza 15,27 s. Total del banco incluyendo ambas correcciones, 131,03 s CPU, 134,60 s de pared y pico de 492 MiB. Un solo mercado both, sin inferencia sobre otra ley o tamaño. Los costos y cantidades reales de propuestas brutas están en el JSON. Las diferencias de tiempo dependen del equipo y de la densidad de señales. Ninguna de estas mediciones consume la evaluación final.
