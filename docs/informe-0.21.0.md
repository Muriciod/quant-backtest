# Quant Backtest 0.21.0 · Cross-Market Lead-Lag Research

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/491a361020d6473bc846ddabc3c3d1d343e104fc) · `491a361020d6473bc846ddabc3c3d1d343e104fc` · 496 pruebas aprobadas.

**CML-01 · C, económicamente desfavorable.** En 2.243 eventos de 2024, seguir el signo de BTC durante la hora siguiente dio **−2,28 pb brutos y −14,32 pb netos** por evento. El límite superior del neto base fue −11,27 pb. Agregar el movimiento de BTC al control aumentó el error cuadrático medio en 31,67 pb². El intervalo de esa diferencia incluye cero. La evidencia exploratoria no justifica una estrategia ni demuestra que haya una relación causal.

[Registro previo](protocolo-0.21.0.md) · [Preflight](../results/leadlag-0.21.0/preflight.json) · [Intervalos y decisión](../results/leadlag-0.21.0/decision.json) · [Factibilidad económica](economia-0.21.0.md) · [Desglose completo](../results/leadlag-0.21.0/evaluation_summary.csv)

![Correlación contemporánea y posterior, mejora del MSE y netos por activo, semestre y escenario](leadlag-0.21.0.svg)

## Qué pregunta se registró

¿El movimiento de BTC durante una hora contiene información sobre la siguiente hora de ETH, NEAR, AVAX y LINK una vez conocida la reacción simultánea de las demás monedas? BTC podría incorporar una noticia común antes por su liquidez y atención. También es posible que la reacción termine dentro de la propia hora. Las velas no permiten ordenar mensajes dentro de ese intervalo.

Revisamos AGENTS, README, ROADMAP, la [auditoría de herramientas](tooling-audit.md), los informes desde 0.2.0 y los registros previos. El repositorio estaba limpio en `3c02308` y pasaron las **478 pruebas originales** antes de trabajar. La revisión distingue el mecanismo de las líneas cerradas.

- [0.3–0.5](informe-0.5.0.md) y [0.7–0.9](informe-0.9.0.md) estudiaron reglas propias de precio, tendencia, flujo y salida. [0.6](informe-0.6.0.md) evaluó sesión, compresión y fuerza relativa. Aquí cambia el emisor de la información respecto al contrato evaluado.
- [FRC](informe-0.11.0.md) usó funding predictivo y [CAR](informe-0.13.0.md) cobró financiación con cobertura. Aquí solo entra como flujo contable. [CSM-01](informe-0.12.0.md) clasificó contratos por desempeño de siete días. CML-01 mantiene cuatro destinos fijos y una dirección común sin ranking.
- [OFA](informe-0.15.0.md) y [FPR](informe-0.16.0.md) probaron reversión por flujo ejecutado dentro del contrato. No se usan sus señales, sesiones elegidas por presión ni resultados para seleccionar parámetros. [L2I-01](protocolo-0.17.0.md) estudia órdenes pendientes y continúa por separado.

La pregunta es distinta, pero la muestra ya se estudió. También se conocían noviembre de 2023 a enero de 2024. El año 2024 está fuera del ajuste de coeficientes y sigue siendo exploratorio. **2025 permanece reservado**. No se construyó un ensayo de signo inverso.

## Antecedentes académicos

- [Sifat, Mohamad y Mohamed Shariff (2019)](https://doi.org/10.1016/j.ribaf.2019.06.012) encontraron resultados mixtos y en gran medida bidireccionales entre BTC y ETH en datos horarios y diarios, con poco margen para explotar el liderazgo. Esto motiva separar asociación y rentabilidad.
- [Yousaf y Ali (2020)](https://doi.org/10.1016/j.bir.2020.10.003) documentaron variación en la transmisión de retornos y volatilidad entre criptomonedas en torno a la pandemia. El vínculo de volatilidades puede cambiar sin dar un pronóstico direccional estable.
- [Albers et al. (2021)](https://arxiv.org/abs/2108.09750) estudiaron formación de precios de BTC entre mercados a escala subsegundo y el papel de las tarifas. Su evidencia sobre el mismo subyacente en distintas plazas no identifica liderazgo horario entre activos diferentes.
- [Jia et al. (2023)](https://doi.org/10.1016/j.jempfin.2023.101428) describieron predictibilidad intradía negativa desde monedas grandes hacia otras. Es una alternativa al mecanismo de continuación registrado. Su universo y método difieren de esta prueba.

## Auditoría de datos

Solo perpetuos USDT de Binance USDⓈ-M. Se verificó el SHA-256 del panel de 0.13.0 y se leyeron únicamente precios, actividad y pagos de perpetuos. La interrupción spot de marzo de 2023 no se traslada al calendario de futuros. No hubo descargas de mercado. Las [fechas de primera negociación observada](activos-0.12.0.md) proceden de minutos con operaciones y pueden diferir del anuncio o del primer funding.

| Contrato | Primer minuto UTC | Volumen diario mediano 2023 / 2024, millones USDT | P10 diario 2023 / 2024, millones |
|---|---|---:|---:|
| BTC | 08/09/2019 17:57 | 10.349 / 16.236 | 4.424 / 6.913 |
| ETH | 27/11/2019 07:45 | 5.000 / 7.491 | 2.336 / 3.844 |
| NEAR | 15/10/2020 08:00 | 93 / 199 | 37 / 98 |
| AVAX | 23/09/2020 07:00 | 158 / 280 | 68 / 152 |
| LINK | 17/01/2020 08:00 | 231 / 219 | 101 / 106 |

| Escala | Intervalos comunes | Integridad y uso |
|---|---:|---|
| 15 min | 8.736 | Noviembre de 2023 a enero de 2024. Verificación de minutos, volúmenes horarios y grupos completos. 8.832 por destino y 8.736 en BTC. Se conserva el hueco del 10/11 en BTC y las cuatro reparaciones REST del 14/11 según [0.15.0](calidad-0.15.0.md). Dos días piloto de febrero aparte. |
| 1 h | 17.544 | 8.760 + 8.784 por contrato. Grilla UTC idéntica sin duplicados ni huecos. Velas y actividad válidas. Única resolución predictiva. |
| 4 h | 4.386 | Grupos UTC de cuatro horas consecutivas de la misma fuente. Sin información adicional independiente. |

El panel representa cinco supervivientes elegidos por prioridad del proyecto. El [filtro de liquidez](../results/leadlag-0.21.0/coverage.csv) dejó 345 días elegibles en 2023 y 366 en 2024 en todos los contratos. No mide profundidad ni precio ejecutable. Hubo 2.193 pagos por contrato cada ocho horas. En 2023 faltan 910 marcas de pago por contrato. Ese tramo solo ajusta precios. En 2024 los 1.098 pagos por contrato tienen marca y se verificó su instante efectivo. Los hashes fijan la versión histórica disponible, sin demostrar cuándo llegó cada vela ni excluir revisiones previas del proveedor.

## Preflight y población

Se publicó el [registro 324c944](https://github.com/Muriciod/quant-backtest/commit/324c944bedb99c648eef93d5f528f4d19db0b5d6) y luego el [preflight c078296](https://github.com/Muriciod/quant-backtest/commit/c07829629ac37ccdaf0376165f31486058cdb7f2) antes de calcular etiquetas. Un evento exige un movimiento absoluto de BTC de al menos una RMS de las 24 horas anteriores. Se aplican a las cinco monedas los filtros diarios conocidos al inicio del día. La última apertura de cada año no permite salida dentro de ese año.

| Año | Calentamiento o liquidez | Frontera | Sin evento | Alzas | Bajas | Eventos |
|---|---:|---:|---:|---:|---:|---:|
| 2023 | 480 | 1 | 6.367 | 977 | 935 | 1.912 |
| 2024 | 0 | 1 | 6.540 | 1.167 | 1.076 | 2.243 |

Dos recorridos independientes coincidieron en cada instante. Los [trimestres de evaluación](../results/leadlag-0.21.0/counts.csv) aportaron 564, 532, 562 y 585 eventos. Todos tienen control y los cuatro diseños ampliados alcanzaron rango 8. La mediana de la escala media fue 75,50 pb frente a 22 pb brutos requeridos como referencia. La escala no es un pronóstico de beneficio.

Con las dispersiones supuestas del registro, la cota conjunta de potencia para +10 pb de neto y exceso fue 98,93 % bajo independencia temporal y **86,27 %** con dependencia diaria y semanal. El tamaño efectivo de planificación bajó de 2.243 a 1.119,34 y el mínimo detectable común subió de 6,52 a 9,23 pb. Se superó el 80 %. La cifra depende de supuestos de dispersión y persistencia y no mide la potencia de la mejora predictiva ni de todos los requisitos de A.

## Correlación, transmisión y predicción

En todas las horas de 2024 las [correlaciones entre destinos](../results/leadlag-0.21.0/correlation_summary.csv) fueron de 0,669 a 0,747. En los eventos, la correlación contemporánea del panel con BTC fue 0,801 y la de BTC con la hora posterior fue −0,0005. Las correlaciones del panel apilan filas con igual peso y son descriptivas. La inferencia usa **2.243 relojes**, cada uno con cuatro observaciones alineadas.

| Destino | Pearson simultáneo | Pearson posterior | Coeficiente BTC en 2023 | Mejora MSE 2024, pb² |
|---|---:|---:|---:|---:|
| ETH | 0,882 | −0,0003 | −0,056 | +5,92 |
| NEAR | 0,775 | −0,0153 | −0,084 | −32,95 |
| AVAX | 0,826 | +0,0076 | −0,127 | −53,85 |
| LINK | 0,784 | +0,0084 | −0,153 | −45,81 |

Los [ajustes por contrato](../results/leadlag-0.21.0/fit_summary.csv) se congelaron al terminar 2023. El control conoce la selección de horas por magnitud de BTC. La comparación incremental aísla la adición del movimiento firmado de BTC dentro de esos eventos. No mide el valor de conocer la hora del evento frente a un calendario ajeno a BTC.

| Pronóstico acumulativo salvo la referencia cero | MSE 2024, pb² |
|---|---:|
| Cero | 13.813,49 |
| Movimiento propio | 13.843,78 |
| Más retorno previo | 13.883,01 |
| Más RMS y rango actual | 13.903,68 |
| Más momentum de 24 h | 13.911,78 |
| Más media de los otros tres destinos | 13.931,49 |
| Más BTC | 13.963,16 |

La mejora del MSE fue −83,50 pb² en el primer semestre y +17,85 en el segundo. El contraste global dio −31,67 con IC del 90 % [−99,70, +39,31]. Tampoco se superó la referencia cero. No hay evidencia estable de transmisión direccional aprovechable a una hora. Movimientos simultáneos, noticias comunes o desfases dentro de la vela siguen siendo compatibles con estos datos.

## Inferencia, decisión y continuidad

Se promediaron primero los cuatro destinos por reloj. Se remuestrearon bloques móviles conjuntos de siete días UTC, incluidos días vacíos, 10.000 veces con semilla 2100. Las predicciones quedan fijas, sin reestimar incertidumbre del ajuste. Los límites percentiles del 90 % bilateral equivalen a límites unilaterales del 95 %. El criterio de promoción exige superar todos los requisitos de una única hipótesis global. Los desgloses no constituyen contrastes adicionales de selección. Los intervalos son marginales y la dependencia de más de una semana podría reducir su cobertura.

El [balance económico](economia-0.21.0.md) determina **C** porque incluso el límite superior del neto base es negativo. El intervalo del bruto abarca cero. No se declara probada una reversión, ni se descartan otras escalas o mecanismos. Cerrar esta especificación sin reoptimizarla. Toda pregunta nueva necesitará mecanismo independiente, registro previo, muestra adecuada y costos justificados.

**L2I-01 queda pendiente de factibilidad**. Se conservan el [protocolo técnico](protocolo-0.17.0.md), el [calendario prospectivo](protocolo-0.18.0.md) y el [bloqueo del piloto](informe-0.20.0.md). No se modificaron el recopilador, Windows Time, los umbrales ni la cobertura. No hubo capturas. Para esa línea siguen pendientes estabilidad temporal, capacidad y autorización antes de una campaña prolongada.

## Reproducción

Python 3.11.8, NumPy 2.4.6 y Pandas 3.1.2. Se consultó Context7 sobre las ventanas de Pandas. Las variables excluyen la apertura de entrada y la escala excluye la hora del evento. Para las rutas y comandos véase la [guía técnica](../TECHNICAL_GUIDE.md#cross-market-lead-lag-research--0210). El [preflight](../results/leadlag-0.21.0/preflight.json) identifica fuentes, versiones y hashes. La traza local de 8.972 filas se genera como `events.csv` y su SHA-256 figura en la decisión.

La réplica en directorio nuevo coincidió byte por byte en los ocho archivos y el SVG. Un control independiente releyó los importes decimales del CSV horario, localizó pagos por búsqueda binaria y contrastó las 8.972 filas de bruto, comisión, funding y ambos netos a menos de 10⁻⁸ pb, con 1.300 incidencias de pago. En la revisión se corrigió el orden de conversión del exceso para efectuar la resta en Decimal antes del análisis estadístico. Solo cambiaron decimales por debajo de 10⁻¹³ pb, sin cambiar la decisión.
