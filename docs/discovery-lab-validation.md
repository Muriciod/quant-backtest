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
