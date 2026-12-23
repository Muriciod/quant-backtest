# ASD-06 · Auditoría de la investigación histórica principal

23 de diciembre de 2026 UTC. **Resultado desfavorable, cero candidatas exteriores.** Campaña iniciada por el titular desde Quant Terminal 0.33.0, revisión de diario 2. Se auditó la exportación compacta y su SQLite entregados por el titular. Solo se usaron resultados guardados y el [protocolo previo](protocolo-asd-06.md). No hubo nuevas simulaciones históricas, adquisiciones, consultas de mercado ni accesos a 2025 o 2026. El intervalo de 2024 solo contiene resultados de las tres finalistas congeladas. Todos los años estudiados siguen consumidos. La fase C permanece cerrada.

## Cierre y alcance

| Registro | Resultado |
|---|---:|
| Estado | Completada, agenda agotada |
| Tiempo activo | 1.767,813 s (29 min 28 s) |
| CPU registrada | 1.529,625 s |
| Máxima RSS de trabajador observada en el diario | 568,07 MiB |
| Presupuesto | Local, 8 h, 120.000 cargos, un trabajador, 8 GiB |
| Propuestas | 13.743 |
| Duplicadas | 3.086 |
| Cargos interiores | 10.657 |
| Cargos exteriores | 3 |
| Cargos sin resultado / únicos pendientes | 0 / 0 |
| Consultas a Codex | 0 |

El diario se creó a las 11:14:11, congeló las tres selecciones a las 11:43:36 y cerró a las 11:43:39 UTC. El presupuesto de ocho horas y 120.000 cargos es un máximo. El generador finito terminó antes de agotar los recursos. La comprobación de la secuencia de eventos y del motivo registrado distingue este cierre de un fallo, una pausa o un agotamiento de cuota. Se exploraron Day y Swing en BTC, ETH, NEAR, AVAX y LINK, con 15 min, 1 h, 4 h y 1 día.

Los 10.657 interiores contienen 9.261 variantes principales, 1.439 controles y 43 roles compartidos, cada uno cobrado una vez. Se observaron 5.807 trayectorias distintas con actividad entre las variantes principales.

## Identidad e integridad

| Objeto | SHA-256 |
|---|---|
| Diario físico, 1.295.278.080 bytes | `e268bf830236ef24b392fed00f92f5a1ecfb9e63570fd257d61bd55c798f7fb1` |
| ZIP, 10.087.165 bytes | `afe01323b8ac8a2b1784a23263c1bfcdf011f6da3a6e6750325fe224e51e643b` |
| Detalles incluidos tiempos | `526c6dcc5825b6f5530f1a4faf95e6cc131bdbae9c0428a6aad39325eee93943` |
| Detalles económicos sin tiempos | `eb1df3975a84f588ad4ebe8d5f91b68880e97eaac89a0f9eba9ec9b76e962fa9` |
| Inventario histórico registrado | `dc8c94fa80bcfe7efae91e81063aae9060efbcc68c9f92199d72e7dee099ded2` |

Se abrió SQLite exclusivamente con `mode=ro`, esquema no confiable y `query_only`. `PRAGMA quick_check` fue satisfactorio. Se verificaron los 25.200 eventos encadenados, los 13 miembros con SHA-256 del ZIP, las configuraciones, cargos, roles compartidos, sellos y 234.520 campos del CSV frente a JSON y al diario. Se reconstruyeron también 13.332 contrastes entre padres e hijos interiores, sus diferencias de tasas, escalados descriptivos y coincidencia de actividad. El primer evento fija el protocolo `eedd650` y el inventario `c19bdc2`. El evento de congelación ocupa la posición 25.190. No hay propuestas posteriores ni cargos exteriores anteriores a él. Los tres exteriores fueron cobrados y guardados una única vez.

La conciliación independiente de los detalles comprimidos, con `Decimal` de 45 cifras y sin importar el simulador, verificó los 10.660 SHA-256 y la huella económica. Se reconstruyeron 1.775.182 operaciones base y 1.372.136 adversas, 2.876.487 pagos de funding, 8.851 posiciones con salidas parciales y 223.931 con duración de al menos un día. Son recuentos de evaluaciones dependientes, incluidos ambos escenarios. Coincidieron cantidades, signos, precios ejecutados a partir de la referencia guardada, comisiones, funding registrado, penalidades, saldos, resultados mensuales, exposición, filtros y puntuaciones. Se conservaron los timestamps de pago reales, incluidos desfases respecto de la frontera exacta de ocho horas. No se cotejó la completitud de esos pagos contra precios u originales. Los 6.910 ajustes con extremos temporales registrados respetaron `last_label < first_test`, y los exteriores ajustados usaron etiquetas anteriores a 2024.

La auditoría reconstruyó las 97 variantes interiores elegibles y los ordinales congelados 6.173, 2.725 y 9.573 en ese orden. Duración del recálculo y cotejo de archivos 519,4 s con Python 3.11.8. El trabajador de la campaña registró Python 3.11.8, NumPy 2.4.6, Pandas 3.1.2, SciPy 1.17.1 y scikit-learn 1.8.0. Semilla de modelos y remuestreo registrada 3306. La revisión de regresión focalizada de estudio, seguridad, cuenta y motor aprobó 87 pruebas con `python -m pytest -q tests/test_lab_study.py tests/test_lab_safety.py tests/test_lab_account.py tests/test_lab_engine.py`. La corrida inicial desde stdin falló al crear un proceso Windows por la ruta `<stdin>`. La ejecución del módulo de pytest corrigió la invocación. No se modificó código.

## Selección y resultado económico

Retornos sobre 10.000 USDT iniciales por ensayo. Las tasas exteriores corresponden a 2024 y las interiores a 2023. Cada cuenta es una evaluación separada.

| Finalista y regla | Interior base | Interior adverso | Cierres interiores | Exterior bruto | Exterior neto | Exterior adverso | Cierres exteriores |
|---|---:|---:|---:|---:|---:|---:|---:|
| 6.173 · VWAP Trend Pullback, Swing 4 h, boosting, cinco contratos, ambos lados | +1,1709 % | +0,9240 % | 44 | −0,8732 % | −1,2783 % | −1,5833 % | 84 |
| 2.725 · ROC 6 + actividad de transacciones relativa 20, NEAR Long 1 h, tendencia previa alineada | +1,5448 % | +0,9422 % | 122 | −1,5234 % | −2,3478 % | −3,1178 % | 178 |
| 9.573 · Volumen relativo 20 seguido de ROC 6, Swing diario, Ridge, cinco contratos, ambos lados | +0,7200 % | +0,6379 % | 38 | 0 % | 0 % | 0 % | 0 |

Las tres políticas usan margen aislado 1×. La VWAP obtuvo en el exterior un factor de beneficio de 0,725 y caída máxima de 1,9024 %. La de NEAR obtuvo 0,664 y 2,5751 %. La primera perdió en el primer semestre y ganó en el segundo (−1,5360 % y +0,2577 %). NEAR perdió en ambos (−1,7407 % y −0,6071 %). Las dos tenían retorno bruto negativo. La fricción agrava un resultado ya desfavorable antes de costos.

Ridge se abstuvo en los diez ajustes activo-semestre de 2024. Los diez recibos registran `prefijo insuficiente` y cero ejemplos de entrenamiento admisibles. La segmentación y el calentamiento reinician por hueco, incluido el hueco común de noviembre de 2023 documentado en el [inventario](preflight-asd-06.md). El resultado de cero operaciones no permite estimar el desempeño de la regla exterior. Conforme al protocolo, pierde elegibilidad por muestra y no se reemplaza por otra finalista.

El retorno base medio descriptivo de las tres cuentas exteriores fue −1,2087 %, y el adverso −1,5670 %. Incluyen una cuenta que quedó en efectivo. No representan una cartera negociada ni se agregan como capital conjunto.

## Lectura del interior y de los controles

De 9.261 variantes principales, 1.721 (18,58 %) tuvieron bruto positivo, 980 (10,58 %) neto positivo y 733 (7,91 %) neto positivo bajo ambos escenarios. Pasaron todos los filtros 97 variantes (1,05 %), correspondientes a 42 trayectorias de operaciones distintas y 38 firmas de señales. 846 quedaron sin operaciones. Las tasas cuentan configuraciones dependientes y con distintos niveles de actividad.

| Frecuencia | Variantes | Mediana neta | Neto positivo | Elegibles |
|---|---:|---:|---:|---:|
| 15 min | 1.675 | −7,951 % | 3 | 0 |
| 1 h | 3.155 | −3,758 % | 107 | 6 |
| 4 h | 3.091 | −0,324 % | 502 | 61 |
| 1 día | 1.340 | 0,000 % | 368 | 30 |

La mediana de Day fue −2,865 % y la de Swing −0,543 %. El grupo diario contiene 657 configuraciones sin cierres. Entre los grupos de frecuencia y modalidad, se mezclan reglas y exposición diferentes. Son descripciones de 2023. No acreditan superioridad de una modalidad.

De las 97 elegibles, 82 fueron parejas de indicadores. Flujo simultáneo con percentil de volatilidad aportó 45 variantes correspondientes a siete trayectorias elegibles. ROC y actividad de transacciones simultáneos aportaron 22 variantes correspondientes a cinco trayectorias. El volumen de variantes comparte mecanismos y no equivale a evidencia independiente.

En 690 contrastes interiores de filtro ML frente a su regla sin modelo, la mediana de la diferencia neta fue +0,5453 puntos porcentuales. Hubo 495 mejoras, 150 deterioros y 45 empates a tolerancia de 10⁻¹³ en retorno. Solo seis de las 690 variantes ML superaron filtros. El aumento relativo puede proceder de reducir operaciones perdedoras. Los dos finalistas con ML perdieron elegibilidad exterior. En 2.451 comparaciones de margen y apalancamiento con actividad, 2.309 tuvieron las mismas cantidades y entradas que su base (94,21 %). La exposición máxima fue de 0,2326× del saldo. El control de riesgo y volumen limitaron los nominales. El apalancamiento configurado y la exposición conseguida miden cantidades diferentes.

El menor valor p interior de las variantes principales fue 0,005. Los 8.407 valores p definidos quedaron en 1 tras el ajuste por 10.660 cargos. Las 999 remuestras tienen resolución mínima de 0,001. El umbral Bonferroni a 5 % sería aproximadamente 0,00000469. Este diseño descriptivo carece de resolución para rechazar con ese criterio. La selección registrada fue económica, sin certificación estadística.

## Decisión

Archivar la primaria ASD-06 como exploración dependiente desfavorable. Ninguna estrategia merece promoción. Se conservan los descartes y el estado de CAL-032 y CAL-033. El cierre exterior no justifica elegir retrospectivamente el mejor de los 97, extender el presupuesto de búsqueda ni abrir otras fechas. Una nueva investigación requiere su propio registro y autorización. Antes de otra campaña corresponde demostrar el funcionamiento causal y la cobertura de entrenamiento de candidatos ML sobre circuitos ficticios separados, además de resolver la calibración y la disponibilidad de una muestra genuinamente independiente. Cualquier cambio de ese tipo se evalúa prospectivamente.

El motor y los archivos de la versión entregada permanecen identificados por el commit de implementación `1df7f19b148bfcca9abb353663c8be0ded73aaf7`. Los resultados agregados de esta auditoría forman el registro de cierre. Los dos archivos entregados permanecen privados.
