# Reserva fuera de muestra · protocolo congelado al cierre de 0.4.0

**Estado cerrado. Lista de candidatas autorizadas ∅. Cantidad de pruebas autorizadas sobre la reserva en esta versión 0.** La decisión es conservar todo 2025 intacto. Este documento no habilita acceso a precios, indicadores, metadatos de rendimiento ni simulaciones de ese año.

## Registro de admisión

La [decisión](../results/study-0.4.0/tables/classification.csv) resulta de aplicar [los criterios previos](protocolo-0.4.0.md) al [plan histórico](../examples/lab.toml). Ninguna combinación superó los requisitos. El SHA-256 del plan archivado es `2d93acef819da6c2c4bacb7105da1d86259e0caa69c8d43a00a7a5b73aa02da8`. El del protocolo 0.4.0 es `40f1d72bf5fbc0d145417e8a0d536238e77cded1f45749a2c546e87ff7b09aea`.

| Hipótesis archivada | Parámetros de referencia en velas | Admisión |
|---|---|---|
| EMA | rápida 20, lenta 50 | Inconclusa, excluida |
| Donchian | entrada 20, salida 10 | Inconclusa, excluida |
| Bollinger | ventana 20, 2 desviaciones poblacionales | Descarte provisional |
| RSI | Wilder 14, entrada 30, salida 50 | Descarte provisional |
| MACD | rápida 12, lenta 26, señal 9 | Descarte provisional |
| Momentum | retardo 24, umbral 0 | Descarte provisional |

Las variantes porcentuales y las perturbaciones de ventanas quedan excluidas. Toda alta posterior exige otra versión, justificación con evidencia ajena al período reservado, autorización expresa y un registro fechado de candidatos, código y hashes anterior a cualquier consulta. Este protocolo permanece inmutable. Una lista vacía impide ejecutar la prueba. Nunca seleccionar según un adelanto de la reserva.

## Diseño fijado para una eventual fase posterior

- Única apertura conjunta, sin resultados intermedios para el investigador. BTC/USDT y ETH/USDT spot, 1h y 4h. Dos semestres UTC disjuntos con cortes el 1 de enero, 1 de julio y 1 de enero siguiente, último instante exclusivo. Mantener los cuatro mercados por semestre. Verificar procedencia, checksum, continuidad y unidades antes de simular. Ante huecos, detener y registrar el incidente. No sustituir activos, frecuencias ni fechas.
- Cada celda empieza con 10.000 USDT, nominal fijo de 5.000, sin apalancamiento. Usar las [reglas de 0.3.0](protocolo-0.3.0.md) con indicadores vacíos para el análisis principal. Como contraste causal separado, repetir con las últimas 250 velas completas inmediatamente anteriores al corte, sin órdenes ni saldo heredados. Señal al cierre, intento en la apertura siguiente, registrar rechazos y expiración. Valuar al último cierre sin forzar venta.
- Costos por entrada, salida y deslizamiento por lado en puntos básicos, respectivamente. Control 0/0/0, base 10/12/5 y estrés 25/25/20. Buy and Hold con presupuesto inicial de 50 % incluida comisión para el contraste predictivo, entrada en la segunda apertura. Mantener efectivo a tasa cero, pasivo pleno y pasivo a igual peso medio observado como referencias descriptivas.
- Registrar por celda retorno neto, PnL abierto y cerrado, costos, rechazos, exposición, cierres, Sharpe, Sortino, profit factor, expectancy, drawdown máximo, Calmar, concentración 1/3/5/10, pérdidas en racha y recuperación. Para la inferencia usar la [convención diaria](informe-0.4.0.md), incluidos tamaño efectivo, intervalos del 95 % y diferencia media emparejada. MBB conjunto por semestre, semilla 4003, 10.000 réplicas, L principal 10 y sensibilidad 5 y 20 días. El máximo incluye todas las celdas y escenarios registrados de todas las candidatas. Holm sobre los dos máximos globales y multiplicador dos para los valores p individuales de máximo.

## Reglas de decisión antes de abrir

Aplicar igual peso a las ocho celdas base de cada regla. Mantener el descarte provisional si las medianas de retorno y exceso frente al pasivo equiparado son ambas no positivas. Exigir conjuntamente para aprobar la prueba histórica reservada los siguientes filtros.

1. Al menos seis de ocho celdas con 30 cierres o más, mediana de drawdown ≤25 % y mediana de participación de las tres mejores ganancias ≤50 %.
2. Medianas positivas de exceso frente al control equiparado, retorno de estrés, retorno de cada activo, cada frecuencia y ventanas sin alza sostenida. La definición de alza sigue siendo retorno del activo ≥20 % y al menos dos tercios de meses positivos.
3. Mismo activo y frecuencia con diferencial diario positivo y p ajustado ≤0,05 en ambos semestres, escenario base principal y exceso positivo con los bloques alternativos. Medianas positivas con calentamiento previo y al restar las tres mejores operaciones.
4. Publicar todas las celdas y controles juntos. Un filtro fallido impide la aprobación. Faltantes, datos defectuosos o contrastes no estimables dejan el estudio inconcluso. Una vez consultado, el período pierde su carácter reservado. No repetirlo para corregir parámetros ni reemplazar estrategias.

La aprobación histórica solo permitiría continuar la investigación. No habilita operación ni demuestra rentabilidad futura.
