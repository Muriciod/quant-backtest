# ASD-04 · Alpha Discovery V2

**Registro de desarrollo R1, 20 de diciembre de 2026 UTC.** Titular de Quant Backtest y Codex. Base [dddeec6](https://github.com/Muriciod/quant-backtest/tree/dddeec6b376872c78ec7c0133d9d06352a4e4003). Fases A y B del [permiso](research-policy.md). El registro se completa con una adenda de dimensionamiento antes de habilitar históricos. Esta primera parte solo habilita desarrollo, medición ficticia y comprobaciones sin etiquetas. Sin gasto monetario, descargas ni capturas.

## Hipótesis y estimando

¿Puede la selección adaptativa con abstención, condicionada por información ya disponible, mantener un neto positivo tras los costos registrados en cada una de tres cuentas posteriores y en el promedio bajo estrés? Se estudia **una política de selección** que puede cambiar de regla. Se estima la media aritmética de tres retornos de cuenta con reinicio y su diferencia emparejada con cada control. No anualizar ni encadenar. El resultado refuta la candidatura si falla cualquier puerta. Predicciones útiles pueden resultar inejecutables. Se conserva la alternativa de que todo provenga de dependencia, selección sobre ruido, riesgo y costos.

Es una continuación deliberadamente dependiente de [ASD-03](auditoria-asd-03.md), ASD-02, ASD-01 y de los estudios previos de tendencia, reversión y flujo. Se reutilizan los años 2021 y 2022, ya consumidos, con cinco supervivientes. No se reabre ninguna investigación previa. Se exceptúan novedad y potencia confirmatoria para explorar. Sin evidencia independiente, inferencia de causalidad ni acceso a C.

## Contrato de métodos

El [método de máquina](../quant_terminal/discovery/alpha/methods.json) tiene SHA-256 `9a8c3ac442f2af4abc6879c94b66ba14216a142b3d5d838f52fdc2ea5ca48dea`. Hereda de la receta ASD-03 por SHA y lista cerrada sus cinco familias, variables, fechas, costos, cartera y reloj. La receta de [calibración reducida](../quant_terminal/discovery/alpha/calibration.json) tiene SHA-256 `0bff61ac22869245c50f79c7a4027ac28b065ca12dfd9540b15fd686d5ef810d`. Cualquier revisión se anexa por separado con razón y huella antes de los resultados afectados.

| Familia | Hipótesis y contraparte plausible | Control de mecanismo |
|---|---|---|
| Continuación | El fraccionamiento de órdenes puede sostener dirección contra proveedores de liquidez | Tendencia simple |
| Reversión | Al cesar un desequilibrio temporal, los demandantes urgentes pueden pagar por liquidez | Reversión sin condición |
| Expansión | La actividad posterior a compresión puede superar el precio de la liquidez disponible | Eliminar compresión |
| Contrato, volumen y marca | La presión agresiva agregada y la base podrían distinguir una desviación informativa de ruido | Solo precio |
| Contexto | Abstenerse fuera de un estado observable puede evitar pagar por señales débiles | Misma señal sin filtro |

El diagnóstico se separa de la puntuación. Ningún indicador OHLCV se interpreta como libro, profundidad ejecutable, liquidación u OI. El funding solo se contabiliza. Controlar la posibilidad de que la abstención solo reduzca la exposición. Una superioridad relativa no compensa pérdidas. Sin combinación, calibración probabilística, modelos externos ni ajustes de tamaño para multiplicar candidatos.

### Calendario UTC

Fuentes del manifiesto fijo `fdcaab24d16363ce8f20de4addc6c29253af55d64653afcb2edc5fd634700d56`. BTC, ETH, NEAR, AVAX y LINK contra USDT, perpetuos lineales USD-M. Solo meses de contratación 1 h, marca 1 h y pagos de 8 h. Verificar cada byte, reloj, lote, continuidad y unidades con el lector de ASD-02 y cotejar cobertura de ASD-03. Sin relleno, archivos mixtos, otras fechas, OI ni L2. Todo 2025 cerrado. Subhora solo factibilidad. Los intervalos son semiabiertos, todos a medianoche.

| Corte | Inicios de los tres interiores de 30 días | Inicio y fin exterior |
|---|---|---|
| 1 | 03 oct, 02 nov, 02 dic de 2021 | 01 ene a 01 may de 2022 |
| 2 | 31 ene, 02 mar, 01 abr de 2022 | 01 may a 01 sep de 2022 |
| 3 | 03 jun, 03 jul, 02 ago de 2022 | 01 sep de 2022 a 01 ene de 2023 |

Ajuste expansivo desde 01 ene de 2021, calentamiento 96 h. Vela i conocida al cierre i+1, predicción en pb de la variación entre aperturas i+2 e i+2+h. Solo entrenar con i+26 < frontera. Las decisiones de 4 h requieren cuatro horas completas alineadas. Horizontes 2/4/8 h para 1 h, 12/24 h para 4 h. La demora de sensibilidad suma una hora y excluye salidas que crucen el final. Ventanas de 12 o 24 barras. Ajustar únicamente dentro del entrenamiento purgado. Cada trabajador recibe el prefijo exacto. Antes de evaluar los exteriores, sellar las tres selecciones y la parada. Ningún descarte se simula en su exterior.

### Economía y decisión

Mismas convenciones de [ejecución de ASD-03](protocolo-asd-03.md#ejecución-control-y-auditoría). Cuenta conjunta 10.000 USDT, 10 pb por entrada, límite conjunto 100 pb, nominal operativo 0,50×, 0,20× por activo, congelamiento por caída de 8 % o exposición superior a 1×, cantidades truncadas a 10⁻⁸. Costos por lado comisión, medio spread, deslizamiento de 5/1/1 pb y 8/2/4 pb. Pago único con signo y marca, diagnóstico de aproximaciones. Efectivo cero, log1 y pasiva larga con riesgo común. Sin fricción, demora, financiación y perfil ilustrativo de fondeo son diagnósticos posteriores. La exposición de una orden sin stop no acota pérdidas por saltos.

Antes de ordenar exigir tres interiores, seis cierres y tres días por ventana, 30 cierres y diez días agrupados, dos ventanas base positivas, medias base y adversa estrictamente positivas, sin infracciones. Limitar las tres mejores operaciones y el mejor día al 60 % según métodos. Sin denominador positivo no hay aprobación. En pb del capital inicial, puntaje = mínimo de las dos medias menos 0,25 por la peor caída base o adversa, menos 0,50 por la desviación poblacional de retornos base, menos 0,10 por unidad de complejidad. Umbral estrictamente mayor a cero. La referencia no es sumando. Desempatar por menor complejidad y ordinal. Sin elegibles elegir efectivo.

Exigir tres exteriores íntegros, neto base positivo en cada uno, media adversa positiva, al menos 12 cierres y seis días por corte, riesgo, actividad y concentración admisibles, verificaciones temporal y contable. Efectivo impide candidatura. Informar decisión, incertidumbre y límites incluso al rechazar. Intervalos descriptivos de cartera con bloques temporales comunes, 399 réplicas, cuantiles 5/95, semilla base 300400, bloque primario cinco días y sensibilidad 2, 10, 20. No cruzar cortes ni huecos. No corrigen la búsqueda. Toda candidatura solo permite proponer un protocolo independiente posterior.

## Medición previa sin históricos

- Desarrollo y pruebas acotadas por caso, sin mercado. Preflight de dimensionamiento hasta 7.200 s CPU, 8 h humanas y 1 GiB de salida adicional. Referencia publicada de 720 ensayos ASD-03 y benchmark V2 con reloj ficticio espejo, 240 por corte en lotes 80 + 4 × 40, semilla 3040001 y escenario positivo. Cuatro trabajadores de un hilo como máximo. Medir almacenamiento y tiempos por lote y tipo, cachés, recursos y cierre. La tasa real puede cambiar. La adenda fijará la cuota completa con margen, sin elegirla por resultados económicos.
- Diagnóstico reducido separado según [plan](alpha-calibration.md). Dos semillas por escenario, cinco activos, nueve escenarios y tres procedimientos emparejados, 12 compartidos y otros 8 para el brazo adaptativo por corte. Hasta 1.800 s activos, 3.600 s CPU, 512 MiB. No reemplaza la calibración profunda, ni justifica inferencia confirmatoria. Preservar todos los intentos. Sin seleccionar semillas por rendimiento.
- Solo el titular puede iniciar desde el EXE la primaria de ocho horas y, por separado, una réplica con otro diario. El perfil intensivo requiere su propia confirmación y contrato. Nunca sumar tiempo, reiniciar cargos, ejecutar exteriores para admitir una regla ni cambiar receta al ver resultados. Cualquier falla técnica bloquea la evaluación.

## Adenda R1 de dimensionamiento · 20 de diciembre de 2026 UTC

Se completa el [registro previo](https://github.com/Muriciod/quant-backtest/commit/6dc8a7d58e06f225af950ac23f30e7c5e9c1a0b6) sin etiquetas históricas. Son parte de la especificación la [receta](../quant_terminal/discovery/alpha/recipe.json) SHA-256 `2d4abc4ea3892b87ab1a61f4e1a0fefb448ea332bac95dfb7db28d2ccd200125`, los contratos R1 sin cambios, el [diccionario de variables, filtros y algoritmo](alpha-methods.md), el [benchmark](../results/discovery-0.30.0/benchmark.json) y el [dictamen de calibración](../results/discovery-0.30.0/calibration.md). Software registrado en ambos JSON de evidencia, Python 3.11.8 en Windows x64. Semilla principal 3040001. El calendario, los cortes y la regla de decisión son comunes entre perfiles históricos. La reserva de primaria se comparte entre perfiles y no se permite elegir una segunda primaria tras observar resultados.

| Perfil y alcance | Presupuesto activo / CPU | Exploración por corte con cuatro trabajadores | Objetivo conjunto | Reserva cierre / cuota incluyendo ZIP |
|---|---|---|---:|---|
| Prueba ficticia | 900 / 2.700 s | 12 + 8 | 60 | 120 s / 1 GiB |
| Equilibrado ficticio | 7.200 / 21.600 s | 1.200 + 18 × 400 | 25.200 | 600 s / 2 GiB |
| Nocturno N8 | 28.800 / 86.400 s | 4.000 + 40 × 800 | 108.000 | 3.600 s / 4 GiB |
| Intensivo I24, confirmación separada | 86.400 / 259.200 s | 3.900 + 36 × 1.000 | 119.700 | 10.800 s / 4 GiB |

La rama I24 tiene contrato propio en `profiles.intensive`. No puede extender N8. Para todas las filas salvo prueba, multiplicar cada lote por el número inicial de trabajadores dividido por cuatro. Todos los valores son enteros. Calibración local separada, 9 trayectorias de 60 en prueba o 18 de 60 en equilibrado y noche, sin I24. En la demostración corta se usa el calendario ficticio de 63 días y en las otras escalas ficticias el espejo de 730 días. Los ejercicios ficticios no crean derechos de apertura histórica.

**Planificación.** La medición completa de 720 pares en cuatro trabajadores requirió 165,672 s activos y 446,984 s CPU. Se redondean hacia arriba a 0,2301 y 0,621 s por par. En N8 quedan hasta 25.200 s para preparación, controles, exploración, adaptación y validación de finalistas en conjunto. 108.000 × 0,2301 = 24.850,8 s y 108.000 × 0,621 = 67.068 s CPU. La proyección prudente es el menor entre objetivo y parte entera del mínimo de ambas capacidades dividido por 1,10, escalando la tasa de pared por trabajadores y descontando la reserva en ambas. Es una alerta, no habilita seleccionar un prefijo. A mayor escala la reutilización puede ayudar, pero ni tasa de poda ni costo se suponen constantes. I24 deja 100 intentos extraordinarios por corte. En N8 quedan 4.000. Corte duro 40.000 despachos y 80.000 propuestas por corte, incluidos fallidos y reintentos. Una reconstrucción contable de una regla ya cerrada, controles y fricciones no proponen políticas nuevas.

**Secuencia exacta.** Por corte, tres controles interiores, lote estratificado y lotes adaptativos con barrera por ordinal. Cada propuesta incluye riesgo, costo adverso y robustez durante su evaluación, salvo poda irrevocable. Tras elegir, auditar en detalle el primer descarte por ordinal si existe y el único finalista elegido si existe. Recalcular y comparar métricas y huella del detalle. Sellar las tres decisiones antes de las referencias y elecciones exteriores. La fase interior entera comparte el límite acumulado anterior sin esperas por subfase. La mitad del margen reservado habilita las tres evaluaciones y su auditoría. El resto protege la conciliación y el informe. Parar al faltar integridad o recursos, incluidas operaciones individuales mayores de 300 s. Margen final mínimo de 15 s y 60 s CPU. Una sesión incompleta no da ganador. El ZIP voluntario se genera por separado después del informe.

**Cola opcional.** Con todas las elecciones ya evaluadas y sin cambiar la decisión, emplear el tiempo residual anterior a la reserva final en el diagnóstico ficticio reducido emparejado de R1. En N8 hasta 200 rondas de nueve casos, empezando por semilla 3041000 e incrementando uno por ronda. En I24 hasta 600 rondas desde 3042000. Orden fijo del contrato de calibración. Solo iniciar otro caso con al menos 120 s de margen en pared y CPU y 64 MiB del diario. Guardar cada semilla, intento, resumen y huellas. No repetir casos completados, ni compensar escenarios sin terminar. Informar el alcance del prefijo ejecutado sin atribuirle precisión de campaña profunda. Una réplica compara la huella económica de las tareas obligatorias, independiente de la longitud de esta cola.

**Recursos.** Límite de cuatro trabajadores, núcleos físicos disponibles y mitad de hilos lógicos. Un hilo numérico por proceso. Memoria conjunta limitada al menor de mitad de RAM física y 70 % de la disponible, reservando 1 GiB. Presupuestar 1.536 MiB de coordinación y 896 por trabajador. Aplicar la misma escala a toda reanudación y réplica sin aumentar saldos. Disco libre exigido por encima de la cuota, 8 GiB. El diario admite el 40 % entero en MiB. Los BLOB comprimidos de 80, 240, 480 y 720 interiores ocuparon 247.711, 795.306, 1.593.840 y 2.378.438 bytes. A 120.000, la extrapolación de estos últimos es 378 MiB de cargas interiores antes de SQLite, índices, detalle y escenarios. El diario total medido fue de 52,7 MiB incluyendo controles y detalle fijo. No se escala linealmente la parte fija. SQLite usa diario de retroceso, sin WAL persistente. Cada exportación se escribe en flujo en el mismo volumen, se renombra y se reutiliza si coincide su huella. No hay nueva caché persistente ni descarga.

La publicación del manifiesto técnico con huellas de fuente y software es una puerta adicional. Ninguna receta habilita iniciar la primaria durante el desarrollo.
