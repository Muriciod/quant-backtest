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
