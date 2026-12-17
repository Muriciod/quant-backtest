# Discovery Lab 0.27.0 · Validación técnica

## Ciclo 1 · Causalidad, ajuste y recuperación

El [protocolo ASD-01](protocolo-asd-01.md) se publicó y verificó en [07cac41](https://github.com/Muriciod/quant-backtest/commit/07cac41bd3ff1023f39932e3dcd3ae6e1ff83086) antes de simular resultados económicos. La [calibración ejecutada](../research/discovery_0270.py) se fijó en [6f10055](https://github.com/Muriciod/quant-backtest/commit/6f10055f664abf0d17ee3b96fbba5545b1a06b36). Los controles iniciales y la calibración no requieren leer históricos. Esta sección trata de funcionamiento y error de medición. No acredita rentabilidad.

1. Se conservaron las 838 pruebas iniciales. En el entorno restringido de Windows diez controles de rutas largas y uniones fallaron por permisos o longitud. En el mismo equipo, con temporales normales, pasaron las 838. No se omitieron ni relajaron. Se usó Python 3.11.8 de `.venv`.
2. Los [controles de cálculo](../tests/test_discovery.py) incluyen una variable deliberadamente contaminada, recalcular el prefijo, alterar aperturas futuras, congelar la selección de cada corte, escalar en el ajuste purgado, comprobar costos contra importes conocidos y detectar una caída de cuenta que la otra cuenta oculta. Solo se permite el catálogo registrado. La semilla 26999 sirvió para comprobar aprendizaje y dimensionar un corte sintético. La 26998 compara el recorrido completo en una señal y ruido. La 26997 se usa para conciliar operaciones. No pertenecen a la muestra de calibración.
3. Las [pruebas del controlador](../tests/test_discovery_runtime.py) usan directorios temporales. Incluyen concurrencia entre ventanas, rechazo de IDs y enlaces, cuota, errores, modificación del diario, cancelación, un cierre normal y muerte abrupta del padre con trabajo activo. Se verifican la salida de los hijos, la reanudación sin recalcular trabajos confirmados y la igualdad de huellas de una réplica. Las versiones, configuración y huellas se comprueban antes de reutilizar ensayos. No se redirige una fuente ausente hacia sintéticos.
4. La [conciliación](../research/audit_discovery_0270.py) reconstruye saldo y posiciones por separado con 45 dígitos, a partir de las aperturas, cierres y órdenes registradas. Comprueba las cuentas, la espera, exposición, drawdown, rotación, comisiones, impacto, caída de cuenta, elegibilidad, utilidad y selección, sin llamar a los modelos ni al simulador para reproducir los importes. Se ensayaron quince alteraciones deliberadas y [las quince se detectaron](../tests/test_discovery_validation.py).

## Cómo leer la calibración

Se simula el procedimiento **completo** de [ASD-01](protocolo-asd-01.md), incluidas las dos ventanas interiores, reajuste, purga, exposición, costos, selección y filtros. Se repite tres veces en el calendario de cada trayectoria. La unidad de Monte Carlo es una trayectoria de dos activos, nunca una etiqueta, una configuración o una ventana. Cada escenario usa 32 trayectorias con semillas 270100 a 270131 y un identificador de escenario en el generador. Los controles técnicos separados usan otras semillas.

- **Alguno** mide si pasa al menos un corte. **Tres** exige el procedimiento completo favorable en los tres. El éxito en un corte exige que la misma regla elegida haya pasado sus dos interiores y su exterior. Cada proporción lleva un [intervalo Wilson bilateral marginal del 95 %](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html), sin corrección de continuidad. No se controlan simultáneamente las ocho proporciones.
- **Estable** cuenta trayectorias con la misma regla distinta de efectivo elegida en los tres cortes. **Efectivo** cuenta exteriores sin rival elegible. Los cortes con neto positivo pueden incumplir los demás requisitos.
- Solo en las cuatro martingalas se comprueba si cero cae en el intervalo central percentil del 90 % para la media diaria bruta del procedimiento. Cada exterior se trata por separado con 199 remuestreos móviles de bloques de dos días. Las cuentas se suman por reloj antes de remuestrear. La semilla incorpora escenario, corte y un separador. Se incluyen intervalos degenerados en efectivo. La cobertura es el promedio entre trayectorias de la fracción cubierta de sus tres cortes. El error Monte Carlo es el desvío muestral de esas fracciones dividido por la raíz del número de trayectorias.
- En los escenarios con AR y deriva se informa sensibilidad a dependencia predecible. Las dos señales de 55 pb son controles de detección con efecto fuerte. Su frecuencia de detección no estima potencia a un efecto económico mínimo de mercado. La alternativa parcial no constituye una calibración completa de nulas parciales.

### Alcance del control de multiplicidad

| Método | Evaluación para esta versión |
|---|---|
| [PBO de Bailey y colaboradores](https://escholarship.org/uc/item/4w1110bb) | La partición combinatoria simétrica puede mezclar entrenamiento posterior y evaluación anterior. Solo hay resultados exteriores del elegido. Construir la matriz completa de resultados exteriores por variante cambiaría el diseño. |
| [Deflated Sharpe Ratio](https://davidhbailey.com/dhbpapers/deflated-sharpe.pdf) | Harían falta supuestos defendibles sobre número de pruebas independientes y distribución de Sharpe. Los umbrales comparten modelos, ventanas y operaciones. Se conserva el recuento nominal. El Sharpe mostrado es descriptivo. |
| [Reality Check de White](https://onlinelibrary.wiley.com/doi/10.1111/1468-0262.00152) y [SPA de Hansen](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=264569) | Exigen definir diferenciales comparables, benchmark, dependencia y tratamiento de reglas débiles. El exterior recibe una sola política adaptativa, con reinicios. No hay una matriz exterior de todas las reglas fijas alineadas. |
| [Bloques móviles de Künsch](https://doi.org/10.1214/aos/1176347265) | Se reutiliza el [motor de remuestreo](../src/quant_backtest/bootstrap.py) como diagnóstico. Ocho días, cambios de escala y dependencia entre cortes no sostienen una garantía asintótica. Remuestrear una serie elegida tampoco repite su selección. |

La ejecución de la búsqueda dentro de cada trayectoria permite observar falsos favorables del procedimiento bajo estos procesos concretos. Quedan sin calibrar tamaños de efecto mínimos, conjuntos completos de nulas, control familiar simultáneo y confirmación en datos independientes. La fase C permanece cerrada.

## Resultado de la calibración previa

El 17/12/2026 UTC a las 03:47 se inició el lote y a las 03:51 se cerró. Se completaron las 256 trayectorias sin sustituciones ni errores. Fueron 12.288 ensayos interiores, 24.576 ajustes en sus dos períodos y 720 reajustes exteriores, **25.296 ajustes en total**. En 48 de 768 exteriores se eligió efectivo. Se recontaron las elecciones desde los registros compactos y se verificaron los 256 SHA contra el recibo.

Cada fila tiene 32 trayectorias y 96 exteriores. Las columnas «alguno» y «tres» muestran recuento sobre 32 e intervalo Wilson del 95 % para su probabilidad, en porcentaje. «Pasan» exige la decisión conjunta en ese corte. «Estable» usa el denominador 32. «Neto +» se refiere al escenario base de los exteriores.

| Escenario | Neto + | Efectivo | Sin operaciones¹ | Estable | Pasan | Alguno e IC | Tres e IC |
|---|---:|---:|---:|---:|---:|---|---|
| Normal IID | 12 | 3 | 10 | 1 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| Factor común | 8 | 1 | 10 | 3 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| Colas t₃ | 8 | 3 | 13 | 2 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| Cambio de volatilidad | 14 | 4 | 13 | 2 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| AR(1) | 57 | 0 | 1 | 4 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| Deriva persistente | 40 | 37 | 37 | 2 | 0 | 0 [0,0–10,7] | 0 [0,0–10,7] |
| Señal en ambos | 96 | 0 | 0 | 9 | 90 | 32 [89,3–100] | 28 [71,9–95,0] |
| Señal parcial | 96 | 0 | 0 | 14 | 11 | 6 [8,9–35,3] | 1 [0,6–15,7] |

¹ Incluye efectivo y reglas seleccionadas que luego no abrieron ninguna posición.

Las cuatro martingalas produjeron 42 exteriores con neto base positivo sobre 384. En 11 cortes la mejor regla elegible tuvo neto medio interior positivo. Ninguna superó todos los filtros. **Cero falsos candidatos observados sigue siendo compatible con una probabilidad de hasta 10,7 % por trayectoria en cada escenario** según estas bandas marginales. La señal fuerte produjo 87,5 % de detección conjunta en tres cortes y la parcial 3,1 %. La variación de las reglas seleccionadas incluso con señal fuerte muestra por qué se evalúa el procedimiento entero. En AR hubo dos exteriores que por sí solos superaron los filtros, ambos sin cumplirlos en los dos interiores. No se seleccionó retrospectivamente ninguno.

| Martingala | Cobertura empírica | Error Monte Carlo | Intervalos degenerados de 96 |
|---|---:|---:|---:|
| IID | 76,04 % | 5,02 pp | 10 |
| Común | 87,50 % | 3,59 pp | 10 |
| Colas | 82,29 % | 3,66 pp | 13 |
| Volatilidad | 77,08 % | 4,84 pp | 13 |

La cobertura quedó debajo del nominal de 90 % en todos los casos, aun contando como cubiertos todos los intervalos [0, 0]. No se usa esta técnica para probar rentabilidad ni se cambia el largo de bloque tras el resultado.

### Reproducción y recursos

Desde la raíz, en el entorno de pruebas, ejecutar `python -m research.discovery_0270 <directorio-absoluto-nuevo>` fuera de OneDrive y Git. El programa rechaza reutilizar una salida. Los archivos contienen configuración, reloj, semillas, predicciones resumidas, resultados por ventana y huellas de los detalles completos regenerables. No se versionan los experimentos locales.

- Ryzen 7 5800XT, Windows 11 x64, 8 núcleos físicos, 16 lógicos y 32.690 MiB de RAM. Tres procesos de prioridad baja con un hilo de cómputo por proceso.
- Python 3.11.8, NumPy 2.4.6, pandas 3.1.2, SciPy 1.17.1, scikit-learn 1.8.0, joblib 1.5.3 y threadpoolctl 3.6.0.
- 261,11 s de pared y 759,42 s de CPU muestreada sobre el máximo de 3.600. Pico residente sumado 679.669.760 bytes. Salidas 20.152.767 bytes sobre el máximo de 256 MiB. El muestreo puede omitir parte del último intervalo de cálculo. La holgura supera ese margen.
- SHA-256 del script ejecutado `ee02f2180a43b5c6680886874420adca9e008a5aa1a7cf71f02231579915a018`. Huella canónica del mapa de archivos de trayectoria `3a20843c55e1ececcfa62ec23c8ed37f59a21b61def4b35b0f0517f38f08c883`.

### Dictamen técnico anterior al acceso histórico

**Apto para el inventario y, sujeto a integridad del panel, el piloto exploratorio A/B exactamente registrado.** Se completaron las 948 pruebas existentes a este corte y la batería sintética prefijada. Hay evidencia de funcionamiento de los controles y de detección de la señal artificial fuerte. La baja cobertura, la escasa precisión para eventos raros y la falta de calibración de promoción impiden cualquier conclusión confirmatoria. No se ha leído ningún precio para el piloto a la fecha de este dictamen. La reserva de 2025, los protocolos archivados, OI-01 y L2I-01 permanecen aislados.

## Inventario posterior al dictamen

Se verificó en el remoto [da2c5ec](https://github.com/Muriciod/quant-backtest/commit/da2c5ec498eded4bf6e5dcf4c43431d3efbb09cb) antes de abrir el panel. La [matriz de cobertura de 70 filas](../results/discovery-0.27.0/coverage.csv) se genera con `python -m research.coverage_0270 <csv-nuevo>`. Cinco símbolos, dos instrumentos y siete frecuencias. Las fechas son días UTC inclusivos. Hay 13 series de archivos por frecuencia de origen, 8 series de panel horario, 33 agregables en principio y 16 sin serie continua inventariada. Estas categorías no constituyen permiso de uso.

- En contado BTC y ETH existen [manifiestos fijados por SHA](../quant_terminal/spot.py). Se comprobaron las fechas y recuentos de cada manifiesto, el tamaño de los archivos locales y la unión de calendarios, sin duplicar tramos. 255.264 barras de 15 minutos y 63.816 horarias por activo entre 18/08/2017 y 31/12/2024, con 34 días ausentes. Las de 4 horas cubren 16.032 barras y faltan 21 días. Las diarias comienzan un día antes y cubren 2.694 días. Estas son cantidades de catálogo. Solo se validaron los bytes y contenido de los dos CSV de ASD-01.
- Para los otros tres activos de contado se informa el [panel 0.13](../results/carry-0.13.0/coverage.csv). La [interrupción de dos horas](addenda-carry-0.13.0.md) en 2023 deja 17.542 horas utilizables en 2023–2024. El mismo panel contiene BTC y ETH, que ya tienen filas de catálogo propias. No se rellenan con esa fuente. Las variables son OHLC, volumen de base, de cotización y número de operaciones.
- En perpetuos, los cinco contratos tienen [17.544 horas](../results/leadlag-0.21.0/coverage.csv) por activo según los registros ya auditados. Las series de marca, índice y pagos tienen relojes particulares y los precios de marca publicados con los pagos son parciales. Las [velas de 1 minuto](../results/ofa-preflight-0.15.0/inventory.csv) solo cubren noviembre de 2023 a enero de 2024, con la [exclusión de un día de BTC y cuatro reparaciones](informe-0.16.0.md). Se comprobaron por nombre y tamaño los 23 archivos de velas y correcciones, sin reabrir los precios. La fecha de alta observada y el sesgo por supervivencia están documentados en [0.12](activos-0.12.0.md) y [0.21](informe-0.21.0.md). Se excluyen OI, L2, sesiones de detalle elegidas por eventos y cualquier emparejamiento retrospectivo.
- `valid` y `gaps` son barras nominalmente cubiertas y ausentes entre extremos según ese origen. En `derivable` indican la cota de agregados UTC completos, sin generarlos ni atravesar huecos. En `absent` no se conoce el denominador. El costo de procesamiento se aproxima por `input_rows` y `bytes` de entrada para una pasada lineal. Un panel compartido vuelve a aparecer con su tamaño total. No sumar filas ni bytes entre frecuencias. La calidad y el costo real dependen de una futura verificación de cada entrada.
- Para ampliar cobertura se propone **por separado** una auditoría de metadatos de un activo, una frecuencia y un mes, máximo 2 horas humanas, 600 s de CPU y 64 MiB. Cero compras, descargas de mercado y capturas. Cualquier adquisición o estudio adicional exigiría presupuesto y alcance explícitos. No se ejecutó esa propuesta.

### Entrada efectiva de ASD-01

El único panel de desarrollo es BTCUSDT más ETHUSDT de contado, 1 h de 2022. Se contrastaron objetos Git de los manifiestos y SHA-256 de los mismos bytes leídos por el motor. Cada serie contiene 8.760 barras desde 01/01 00 UTC hasta 31/12 23 UTC, sin duplicados ni huecos. Son 876.607 y 848.346 bytes respectivamente. No existe volumen cotizado en ninguno de los dos CSV. Se utilizó la aproximación preregistrada de volumen base por cierre. El chequeo de panel y la reconstrucción del prefijo tomaron 0,25 s de pared. El reloj común tiene 8.730 etiquetas potenciales por activo antes de cortes y purgas.

| Entrada | SHA-256 |
|---|---|
| BTC | `2383a81efa09f88d357e497cdc82f5c2c47b952744414b146cd3d7356f94c8be` |
| ETH | `107d8f28d0fc6b2d78f25a17a889ba64b4617898c5acbb5b563a617de8bcb836` |
| Reloj canónico | `bfb15e1da3ab7f721f6e580822986cd867e3e8a83269fc8884b36b67de7b6397` |

## ASD-01 · Resultado exploratorio

**Ningún candidato.** De 48 ensayos interiores, 26 se descartaron principalmente por riesgo, 18 por número insuficiente de operaciones y 4 por inestabilidad. Las categorías son excluyentes por prioridad. Entre las causas superpuestas, 44 incumplieron el margen de 10 pb, 28 no mejoraron el Brier de 0,5 en al menos un período y 15 concentraron más de 60 % de las ganancias en una operación. Los 48 son 16 reglas dependientes evaluadas tres veces. El [resumen público](../results/discovery-0.27.0/summary.json) conserva las pérdidas y los cortes sin modelo.

| Exterior, UTC inclusivo | Aptos para competir | Riesgo / datos / inestabilidad | Procedimiento | Cierres | Bruto | Neto | Adverso | Pasiva base |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 19/08–02/10 | 0 | 12 / 4 / 0 | Efectivo | 0 | 0 % | 0 % | 0 % | −4,529 % |
| 03/10–16/11 | 0 | 7 / 9 / 0 | Efectivo | 0 | 0 % | 0 % | 0 % | −2,022 % |
| 17/11–31/12 | 4 | 7 / 5 / 4 | Regla 11 | 4 | −0,355 % | −0,483 % | −0,713 % | −0,357 % |
| Media con reinicio | | | | | −0,118 % | −0,161 % | −0,238 % | −2,302 % |

La media neta quedó 2,141 puntos porcentuales por encima de la pasiva porque el procedimiento mantuvo efectivo en dos períodos de caída. Perdió respecto del efectivo. No se concatenaron curvas ni se anualizó ese promedio. El peor drawdown de un exterior fue 0,489 %.

Las reglas 9, 11, 13 y 15 pudieron competir en el tercer corte. El puntaje de −111,06 eligió la 11, una logística C = 0,05, siete columnas, umbral 0,60 y RMS mínima de 20 pb. Sus interiores cerraron 13 y 9 operaciones, con netos de −0,777 % y −0,399 %. Se evaluó la elección aun con puntuación negativa tal como estaba previsto. En el exterior hubo cinco señales y cuatro operaciones. El neto fue −48,27 USDT sobre 10.000. El costo fue 12,73 USDT, de los cuales 8,75 fueron comisiones, 0,80 medio spread acumulado y 3,18 deslizamiento. El resultado bruto ya era negativo. El criterio conjunto conservó el rechazo interior por inestabilidad. En el exterior tampoco llegó a seis operaciones.

Sobre 2.148 observaciones exteriores solapadas de la regla elegida, el acierto fue 50,23 % y el Brier 0,250417, frente a 0,250000 constante, 0,250009 de la prevalencia entrenada y 0,252314 del signo reciente. El Sharpe descriptivo fue −2,79. La posición en el rango representó 45,9 % de la suma absoluta de coeficientes reescalados del ajuste final. Eso describe el modelo sin atribuir causalidad al rango.

| Modelo | Ensayos internos | Brier medio | Bruto medio | Neto medio | Adverso medio |
|---|---:|---:|---:|---:|---:|
| Logística | 24 | 0,250335 | −0,674 % | −2,931 % | −5,051 % |
| Boosting | 24 | 0,249470 | +0,097 % | −1,207 % | −2,815 % |

Son promedios descriptivos de validaciones interiores, con ventanas reutilizadas y ajustes compartidos por variantes de umbral. El Brier algo menor del boosting no se tradujo en resultado económico positivo. Ninguna variante de boosting pudo competir tras los controles de riesgo y actividad. No se alteró la grilla.

### Trazabilidad y decisión

Se utilizó el coordinador de la aplicación con `source=asd` y `profile=balanced`, dos procesos, un hilo por proceso, 2.048 MiB de memoria, 1.800 s y 256 MiB de archivos por ejecución. El 17/12/2026 UTC se ejecutó el original a las 03:56 y la réplica ligada bajo otro ID. Ambos quedaron en el historial del usuario. La salida agregada permite verificar versiones y huellas sin publicar el diario ni sus órdenes. Para reproducir dentro de la aplicación elegir **Historial → Repetir** con los mismos archivos de entrada. Para una comprobación independiente se puede pasar el diario cargado con `Journal.load(..., verify=True)` y el panel de `prepare` al [auditor](../research/audit_discovery_0270.py).

Cada ejecución completó 48 evaluaciones internas y tres exteriores, 97 ajustes. Se conciliaron por ejecución **19.580 órdenes** incluidas las repeticiones de comparadores, 10.700 de las reglas en base, 8.088 en adverso y 396 por escenario de la pasiva. Hubo 5.350 operaciones base cerradas entre todas las ventanas y variantes superpuestas. Solo cuatro pertenecen al exterior del procedimiento. Coincidieron las 51 huellas de detalle y los dos informes de conciliación. Huella conjunta `8668b6f13fe761b4ce78179f6128f0b6a9b64d54fd2de5f01eed266573233a0e`.

| Ejecución | Pared activa | CPU de cálculo | Pico RSS trabajadores | Diario |
|---|---:|---:|---:|---:|
| Piloto | 11,30 s | 17,64 s | 353,20 MiB | 9.121.792 bytes |
| Réplica | 11,17 s | 17,84 s | 352,27 MiB | 9.125.888 bytes |

La suma medida de 35,48 s de cálculo más el tiempo completo de ambos padres, comprobación del panel y lectura adicional del diario da menos de 50 s aun duplicando la cuenta del coordinador. Los dos diarios suman 18.247.680 bytes. Hay margen amplio bajo 7.200 s y 1 GiB. No se hicieron nuevas capturas ni adquisiciones.

**Decisión de ASD-01.** Conservar este resultado adverso y la especificación. No promover, recalibrar, conectar al agente ni activar negociación. El universo incluye supervivientes y el período ya fue estudiado. No hay nuevas hipótesis o reservas liberadas. El desarrollo técnico del laboratorio continúa.

## Ciclo 2 · Ventana de escritorio

[El recorrido reproducible](../qa/discovery.py) se ejecutó con la ventana real de pywebview y WebView2 en Windows 11, perfil de QA aislado y WebView sin conexión durante el recorrido. Se ejercitaron la configuración, el glosario con teclado, controles de límites, datos ausentes, cambios de objetivo, actividad, pausa, navegación fuera del laboratorio, reanudación, finalización, filtros, comparación, clasificación interior y exterior, gráficos con flechas, costos adversos, historial, verificación y exportación con CRC. Se comprobó que la huella de resultados no cambia al reordenar o filtrar.

- Tres resoluciones del área web por emulación de métricas del control real, 1366 × 768, 1920 × 1080 y 2560 × 1440. Tema claro y oscuro, modos Simple y Avanzado. Nueve pantallas por combinación, **108 controles con captura**. La actividad permite animación y el resto usa movimiento reducido. Se inspeccionaron nombres accesibles, dimensiones, desbordes y densidad de los lienzos.
- Con texto grande y contraste alto también se probaron las tres resoluciones en modo Avanzado oscuro al 150 % y Simple claro al 125 %. A 911 píxeles CSS se encontró un botón de historial fuera del campo visible. La acción pasó al ID de la primera columna. Tras la corrección pasaron las 54 comprobaciones adicionales. Las tablas anchas admiten desplazamiento.
- El ejercicio de interfaz usa ruido común, semilla 2717, dos activos sintéticos, un proceso, un hilo y 120 s máximos. Completó 48 ensayos interiores y tres exteriores. Ningún candidato. Las ejecuciones repetidas para revisar la presentación no se agregan a la calibración. Se bloqueó además la combinación de señal horaria con velas diarias y la de señal parcial con un solo activo, incompatibilidades exclusivas de la configuración sintética.
- El primer empaquetado detectó ejemplos de prueba comprimidos de scikit-learn. Se excluyeron en la receta sin flexibilizar la auditoría de archivos. La segunda compilación, lanzada sin Python en PATH, completó el recorrido de 27 controles en las tres resoluciones. La revisión final desde el ZIP se detalla por separado.

## Ciclo 3 · Rendimiento y recuperación del ejecutable

El [recorrido de la distribución](../qa/discovery_window.py) empieza por verificar SHA-256, integridad de los miembros y contenido del paquete. Extrae una copia en una ruta temporal con espacios y diéresis. Todos los precios y perfiles de esta prueba son sintéticos. El [instructivo de compilación](quant-terminal-build.md#discovery-lab) detalla los comandos.

- **Apertura.** La [acción predeterminada de Windows](../qa/native.py), equivalente al doble clic, abrió la ventana sin depuración en 3,27 s. PATH contenía solo Windows y System32. Había seis hijos y 163,80 MiB residentes en el proceso principal. Sin puertos TCP en escucha ni hijos tras cerrar. En las demás instancias se usó el control de prueba local con WebView2 en modo sin conexión. No se desconectó la red de Windows. Durante el cálculo se verificó la ausencia de conexiones de Internet del ejecutable y sus trabajadores en el instante observado.
- **Interacción.** Con dos trabajadores del mismo EXE hubo ocho descendientes contando WebView2. El cálculo avanzó aun minimizado. Cambiar a Estadísticas, Explorador y Resumen tomó 46, 44 y 33 ms en esa ejecución, incluida la espera de presentación. Son observaciones de un equipo. No son garantías de latencia. La prueba de Ahorro verificó un proceso de prioridad inferior a la normal.
- **Interrupción.** Con cinco símbolos, tres clasificadores, cuatro grupos, semilla 2721 y 24 reglas por corte se canceló un primer intento de cerrar la ventana. Al aceptar el siguiente se pausó con 18 evaluaciones confirmadas. Tras reabrir se interrumpió deliberadamente solo el proceso principal de QA. Se conservaron 19 evaluaciones íntegras y dos intentos truncados. Se comprobó la salida de los hijos. Al volver a abrir, el cálculo esperó hasta que se eligió reanudar. Se preservaron las 19 huellas sin resultados duplicados.
- **Reproducción.** La campaña recuperada completó 72 interiores, tres exteriores y 147 ajustes. Cero candidatos. La réplica, en un diario nuevo, reprodujo las 75 huellas. SHA-256 conjunto `b1166882e964144fbf9c8ddf679b31106bf507095ea5046fe08c357c08b36159`. Coincidieron las versiones de cálculo y el identificador de protocolo del paquete y del piloto.
- **Casos límite.** Al detener una clasificación de movimientos superiores al costo quedaron cinco evaluaciones y un intento abandonado. El caso Ridge de 15 min completó 24 ajustes y tres exteriores en efectivo. La interfaz omitió los pesos del modelo inexistente y explicó la abstención. La señal artificial de control, semilla 26998, pasó los tres cortes. La interfaz mostró el origen sintético, la confirmación pendiente y el bloqueo de la fase C. El agente permaneció inactivo.
- **Regresión del agente.** Se cargaron preferencias de un perfil desechable creado con 0.26.0. El [recorrido del agente](../qa/agent_window.py) verificó minimización, confirmación de cierre, tres sesiones, una posición congelada de solo lectura tras la interrupción, cero duplicados y cero huérfanos.

| Campaña del ZIP | Tiempo activo | CPU registrada | Máximo RSS de trabajadores | SQLite |
|---|---:|---:|---:|---:|
| Recuperada | 16,88 s | 24,78 s | 329,98 MiB | 7.221.248 bytes |
| Réplica continua | 7,61 s | 10,25 s | 329,69 MiB | 7.221.248 bytes |

El cómputo recuperado incluye arranques y una imputación conservadora del intervalo perdido. La memoria se muestrea y no incluye la ventana ni el sistema operativo. No se probó un corte eléctrico físico. Se corrigieron una carrera de la prueba al esperar el inicio de una réplica y la presentación de memoria activa después de una interrupción. Ahora se conserva el pico y se muestran cero trabajadores y cero RAM activa al salir.

**Aceptación.** Pasaron las 974 pruebas de `python -m pytest -q`, incluidas las 838 originales. `pip check` no encontró conflictos en los dos entornos. Se probaron los cuatro tipos de estimadores dentro del EXE. La compilación emitió avisos sobre `pycparser.lextab`, `pycparser.yacctab` y `scipy.special._cdflib`, nombres ausentes también en el entorno de origen. No se observaron fallas de carga en los recorridos. Se repitieron las 162 comprobaciones visuales del ciclo 2 en la compilación y otras 27 desde `dist`. Las diez [capturas publicadas](informe-0.27.0.md#capturas-de-la-aplicación) corresponden a la revisión previa al ajuste del reloj del agente, con idéntica interfaz. Se verificaron contra los originales de QA. El ZIP y la carpeta de 0.27.0 coinciden archivo por archivo en 1.022 entradas. Se repitió el cotejo de las 849 de 0.26.0 antes y después de conservar su carpeta con el nombre de versión.

### Comprobaciones de cierre de la versión

Una repetición de la batería detectó una carrera del reloj del agente sintético de 0.26.0. Cuando el plazo vencía mientras se guardaba la pausa, el hilo podía salir y la interfaz volvía a indicar actividad sin que avanzara el reloj. Se reprodujo tres veces, se añadió una [prueba de regresión](../tests/test_agent_runtime.py) y se corrigió el bucle sin ampliar el plazo de la prueba original. Se recompiló y verificó el ZIP. En tres sesiones del EXE se retuvo el bloqueo de escritura de una base temporal de SQLite durante 550 ms al solicitar la pausa. El reloj permaneció detenido hasta la reanudación, volvió a avanzar en las tres sesiones y se verificaron los tres diarios. Este cambio no interviene en Discovery Lab ni en los resultados de ASD-01.

La revisión independiente encontró que un fallo de SQLite al guardar la pausa podía confundirse con actividad del coordinador, y que distintos límites sin efecto en la grilla ocultaban repeticiones. También se revisaron los perfiles con poca memoria y la protección de los originales. Las siete pruebas adicionales cubren el diagnóstico, la reanudación en la misma ventana, los límites equivalentes y distintos, cuatro casos de memoria y la exclusión de un CSV con más de un enlace físico antes de leer sus bytes. Se verificó que ambos originales tienen un único enlace. No se modificaron las reglas, los precios, los cortes ni el resultado registrado.

Se comprobó el ZIP final extraído en una ruta con espacios, acentos y 162 caracteres hasta el EXE. La ruta de archivo más larga tuvo **248 caracteres**. No se modificó la configuración de rutas de Windows. Se usaron cinco activos sintéticos, ruido común, la semilla 2721, una hora, tres clasificadores y cuatro grupos. El tope solicitado de 100 dejó 48 reglas distintas por corte. Las tres ejecuciones se identificaron como la misma búsqueda con presupuestos diferentes.

| Perfil | Procesos × hilos | Resultado | Tiempo activo | Pico RSS | Diario |
|---|---:|---|---:|---:|---:|
| Intensivo | 4 × 1 | 147 de 147, 291 ajustes, cero candidatos | 12,59 s | 660,72 MiB | 10.149.888 bytes |
| Personalizado | 2 × 2 | 106 de 147, parada por límite de 8 MiB | 9,20 s | 331,26 MiB | 8.073.216 bytes |
| Ahorro | 1 × 1 | 71 de 147, parada por límite de 10 s | 10,00 s | 165,63 MiB | 6.336.512 bytes |

La vigilancia es periódica. En la última prueba de Ahorro se registraron 10,00 s activos y 10,88 s desde el inicio hasta la lectura del resultado. En una compilación anterior el tiempo activo superó el límite en 32 ms por el intervalo de comprobación y finalización. El límite de disco reserva espacio para guardar el cierre. Se comprobó que el historial conservaba los tres estados y que los procesos liberaron la memoria. En una comprobación previa de la cuota con velas sintéticas de 1 min y semilla 2750, la salida de 7.172.096 bytes cabía en 8 MiB. La aserción de que se alcanzaría el tope falló. Para ejercitar la parada se usó un caso horario de mayor tamaño. Ambos casos fueron pruebas técnicas separadas de la calibración.

Se volvió a abrir la campaña histórica y su réplica desde copias locales temporales de sus diarios, con las rutas de mercado vacías. Se cotejaron las fichas, los 48 motivos finales, los tres exteriores, las cuatro operaciones y la explicación de la regla 11 contra el [resumen publicado](../results/discovery-0.27.0/summary.json). No se inició ningún cálculo histórico. Se compararon los bytes de los diarios antes y después de la consulta. Las imágenes de este último control permanecen privadas.
