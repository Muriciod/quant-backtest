# ASD-02 · Resultado reproducible de 0.28.0

**Abstención total. Cero candidatos.** Las 48 puntuaciones interiores fueron negativas. Se mantuvo efectivo en los tres cortes. Se evaluaron las tres decisiones de no operar junto con los comparadores. Hubo 7.776 operaciones base interiores de reglas en competencia. No hubo ninguna del procedimiento en los exteriores.

## Orden verificable

| Hito | Git verificado en main | Evidencia |
| --- | --- | --- |
| Base | [9a9b24f](https://github.com/Muriciod/quant-backtest/commit/9a9b24f130b1e5e674ad1b2a9f3890c71ea6c1c3) | 974 pruebas |
| Registro | [9fd253d](https://github.com/Muriciod/quant-backtest/commit/9fd253dc90b4cbe6c2b545e3304e0b81b6c6e6b9) | [Protocolo](../../docs/protocolo-asd-02.md) y [receta](../../quant_terminal/discovery/futures/recipe.json) |
| Dictamen sintético | [bbdec25](https://github.com/Muriciod/quant-backtest/commit/bbdec25676ccf55f46c043946d93de66fe361a10) | [96 trayectorias](calibration.json). Integridad aprobada, calibración inconclusa |
| Preflight y código de ejecución | [af2f87a](https://github.com/Muriciod/quant-backtest/commit/af2f87acc762aa16178669a691a0bf8f15219868) | [Veredicto](preflight.json), [360 combinaciones de mes y serie](coverage.csv), [manifiesto](manifest.json) |
| Piloto y réplica | [Resumen agregado](summary.json) | 51 de 51 huellas coincidentes, cálculos conciliados |

Los nombres de los campos y su interpretación se definen en el protocolo. Los saldos, `net_usdt`, `gross_usdt`, `fees`, `spread`, `slippage`, `funding`, `expectancy` y los promedios por cierre se expresan en USDT. `net`, `costs`, `gross`, `reference`, `passive`, `excess` y `adverse` son fracciones del capital inicial. Las curvas públicas se muestrean al cierre diario UTC desde el saldo inicial de cada ventana, con hora Unix en segundos, equity y caída respecto del máximo observado. Los máximos de caída de las métricas incorporan controles intradiarios. Las bandas condicionales corresponden a medias diarias, no al retorno completo.

| Período exterior UTC de 2022 | Ene–abr | May–ago | Sep–dic |
| --- | ---: | ---: | ---: |
| Mejor puntuación interior en pb | −122,30 | −30,07 | −192,44 |
| Descartes por puntuación de 16 | 16 | 16 | 16 |
| También por riesgo base o adverso | 16 | 10 | 14 |
| También por cierres insuficientes | 0 | 2 | 0 |
| También por días insuficientes | 0 | 2 | 0 |
| Operaciones interiores base | 3.649 | 2.458 | 1.669 |
| Operaciones exteriores del procedimiento | 0 | 0 | 0 |
| Saldo virtual final USDT | 10.000 | 10.000 | 10.000 |
| Referencia primaria, neto USDT | +601,23 | +144,33 | −812,16 |
| Pasiva, neto USDT | −483,29 | −309,50 | −88,06 |
| Exceso base del procedimiento USDT | −601,23 | −144,33 | +812,16 |

Los motivos se superponen. La diferencia media de +22,20 USDT frente a la referencia procede de no operar. No acredita una predicción acertada. Sin posición, las comisiones, el impacto y los pagos fueron cero. El costo soportable por vuelta, el acierto y la expectativa por operación no aplican. Los escenarios adverso, gratuito y de demora adicional quedaron también en cero. El perfil ilustrativo de fondeo quedó pendiente tres veces, con cero días de ejecución y 800 USDT por alcanzar.

En los interiores, la variante sin divergencia contrato–marca produjo en promedio −139,81 USDT por tramo y la que la incorpora −207,73. Se promediaron 48 tramos por grupo con cuenta reiniciada. El error cuadrático medio fue de 48.120,06 y 48.120,00 pb² respectivamente. Los tramos se solapan entre configuraciones. No se eligió un grupo a posteriori.

## Integridad y reproducción

Cada ejecución comprendió 48 pares configuración–corte, 96 ajustes interiores, 515.520 pronósticos y 240 simulaciones de cuenta únicas por función y período, incluidos los controles y sensibilidades. Se cuentan por separado los escenarios, incluso si su resultado coincide. El registro conservó 51 despachos sin reintentos. La primera fecha de ejecución del primer exterior coincide a resolución del sistema con el reloj de su elección. Las transacciones de elección, despacho y cierre fueron 50/51/52, 95/96/97 y 143/144/145 en la primaria. Fueron 50/51/52, 95/96/97 y 142/143/145 en la réplica.

La firma SHA-256 de la configuración y las versiones de las dependencias figuran en [summary.json](summary.json). La huella global es `8ea8c155ecba9e4c832cde91a3c0ff5646e4cda6e3bd6dd724e56353642bc536`. Se obtiene aplicando `quant_terminal.discovery.config.digest` al mapa de las 51 huellas de resultados, con JSON canónico. También se contrastaron reloj, cinco identidades de mercado, versiones, manifiesto y firma de configuración. La [conciliación independiente](../../research/audit_futures_0280.py) verifica las órdenes a partir del diario y no ajusta modelos.

Para consultar, abrí Discovery Lab y elegí **Futuros perpetuos → Ver investigación ASD-02**. Para reproducir se necesitan los originales locales y el manifiesto exacto en la carpeta de datos de ASD-02. La acción explícita **Reproducir estudio registrado** conserva el diario previo y compara la nueva ejecución con la huella publicada. No cambia el universo, las fechas, la grilla ni la semilla. No hace falta repetir para ver el informe. Una reproducción de la misma historia no aporta evidencia independiente.

Los diarios SQLite, las copias y respuestas originales, los informes privados y las preferencias no forman parte del repositorio. Los ejemplos de [summary.json](summary.json) son los primeros casos previstos en el registro. Los dos con operaciones corresponden a la primera regla interior del primer corte. El primero en efectivo es exterior.
