# Informe técnico · Quant Backtest 0.2.0

## Datos obtenidos y calidad

Descargué los **480 ZIP mensuales** de Binance Vision Spot y validé los 480 SHA-256 oficiales. Cubren BTC/USDT y ETH/USDT en 15m, 1h, 4h y 1d, desde enero de 2021 hasta diciembre de 2025. Los ZIP y sus archivos `.CHECKSUM` se conservan en `market-data/raw/binance-spot`. El catálogo procesado guarda 58 tramos de referencia verificables a partir de los originales. [Binance Vision, formato spot y checksums](https://github.com/binance/binance-public-data#spot)

| Intervalo | Velas válidas por activo | Días excluidos por activo |
| --- | ---: | ---: |
| 15m | 174.528 | 8 |
| 1h | 43.632 | 8 |
| 4h | 10.926 | 5 |
| 1d | 1.826 | 0 |

La inspección encontró **58 incidencias** entre ambos activos, contando cada hueco de aperturas como una incidencia y cada cierre irregular como otra. En 15m y 1h quedaron fuera los días UTC 2021-02-11, 2021-03-06, 2021-04-20, 2021-04-25, 2021-08-13, 2021-09-29, 2021-12-24 y 2023-03-24. En 4h quedaron fuera 2021-02-11, 2021-04-20, 2021-04-25, 2021-08-13 y 2021-09-29. Se publicaron rangos completos que omiten esos días por tratarse de ventanas a medianoche UTC. El motor sigue rechazando un rango que incluye huecos o cierres irregulares. Los archivos originales contienen las filas excluidas y conservan sus hashes oficiales.

Por ejemplo, la vela BTC/USDT de 1h que abre el 2021-02-11 a las 03:00 UTC declara cierre a las 03:40:54.773 UTC. El cierre esperado era 03:59:59.999 UTC y también falta la apertura de las 04:00 UTC. El [registro de anomalías](../results/historical-0.2.0/archive_anomalies.csv) conserva archivo y timestamps exactos. El [inventario](../results/historical-0.2.0/inventory.csv) registra cada tramo, sus velas y su hash.

## Primeros backtests reales

La ventana común seleccionada por continuidad es **[2023-03-25, 2025-01-01) UTC**, con 15.552 velas de 1h o 3.888 velas de 4h por activo. Todo 2025 se verificó y quedó reservado para un protocolo posterior fuera de muestra. Las corridas partieron de 10.000 USDT y un nominal de 5.000 USDT por entrada. Los parámetros de ambas estrategias fueron fijos.

Los escenarios en puntos básicos fueron `0/0/0` para cero costos, `10/12/5` para base y `25/25/20` para estrés, en orden comisión de entrada, comisión de salida y slippage por ejecución. Son supuestos de simulación. El retorno del activo mide desde la primera apertura hasta el último cierre con exposición total al precio. Los retornos de estrategia se calculan sobre todo el capital y descuentan los costos del escenario. En Buy and Hold, la única posición termina valuada al último cierre.

| Activo | Intervalo | Estrategia | Sin costos | Base | Estrés | Subyacente |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| BTC/USDT | 1h | Buy and Hold | +119,79 % | +119,66 % | +119,33 % | +240,84 % |
| BTC/USDT | 1h | EMA 20/50 | +43,05 % | +19,38 % | −23,47 % | +240,84 % |
| BTC/USDT | 4h | Buy and Hold | +119,63 % | +119,50 % | +119,17 % | +240,84 % |
| BTC/USDT | 4h | EMA 20/50 | +53,61 % | +47,90 % | +37,54 % | +240,84 % |
| ETH/USDT | 1h | Buy and Hold | +45,02 % | +44,92 % | +44,71 % | +90,78 % |
| ETH/USDT | 1h | EMA 20/50 | +50,97 % | +27,51 % | −14,93 % | +90,78 % |
| ETH/USDT | 4h | Buy and Hold | +45,04 % | +44,94 % | +44,72 % | +90,78 % |
| ETH/USDT | 4h | EMA 20/50 | +26,13 % | +20,47 % | +10,24 % | +90,78 % |

EMA 20/50 cerró 147 operaciones en BTC 1h, 146 en ETH 1h y 35 en cada caso de 4h. En el escenario base, el drawdown máximo de EMA fue 19,93 % y 14,75 % para BTC, y 13,38 % y 18,64 % para ETH, en 1h y 4h respectivamente. La [matriz de 24 corridas](../results/historical-0.2.0/backtests.csv) incluye PnL, costos, drawdown, exposición y los hashes de los insumos.

## Reconciliación independiente

La ventana de comprobación fue **[2024-06-01, 2024-06-03) UTC** para los dos activos en 1h y 4h. Cada escenario usa tres órdenes de calendario fijo, una venta realizada y una posición abierta al final. El cálculo independiente lee el OHLCV y los CSV exportados. Usa `Fraction` de Python para calcular los flujos de efectivo y marcar las posiciones con aritmética racional exacta, separado de las funciones contables de Quant Backtest.

Se compararon los tiempos, precios y cantidades de 12 ejecuciones. También se compararon cada comisión, slippage, PnL bruto y neto, efectivo, equity, drawdown y valor de la posición abierta. Sobre 120 velas en total, la diferencia máxima de los campos del libro comparados fue **7,23 × 10⁻³⁰** en su unidad correspondiente. La diferencia máxima en drawdown fue **7,82 × 10⁻¹⁹** como fracción. [Resumen de reconciliación](../results/historical-0.2.0/reconciliation.csv)

## Pruebas y reproducción

La auditoría inicial ejecutó las 55 pruebas de 0.1.0. La suite de 0.2.0 pasó 69 pruebas en Python 3.11.8, con 90 % de cobertura combinada de sentencias y ramas. Las pruebas de red usan respuestas simuladas. Cubren caché incremental, reintentos, respaldo diario, duplicados, huecos, cambio de unidad, cierre incompleto, corrupción de ZIP y CSV, determinismo del catálogo y backtests desde un manifiesto. Al repetir las 24 corridas con los TOML publicados, los 192 archivos generados coincidieron byte a byte.

Para reproducir el informe, ejecutá `python research/run_020.py --output results/historical-0.2.0-replay` con el entorno del proyecto. Cada TOML en `results/historical-0.2.0/configs/` también se puede correr individualmente con `quant-backtest backtest`. La [guía de instalación y CLI](../TECHNICAL_GUIDE.md) incluye los comandos completos.

## Límites y trabajo pendiente

- Las corridas de referencia usan los tramos intradiarios completos. Simular todo el intervalo 2021–2025 en una sola corrida requeriría definir cómo representar la falta de datos y cómo afecta órdenes, indicadores y marcas contables.
- La alimentación se limita a archivos publicados por Binance Vision y a días UTC completos. Una corrección posterior del proveedor se puede inspeccionar en un catálogo separado. Los resultados corresponden a los ZIP identificados en los manifiestos locales.
- La ejecución modelada usa slippage fijo, efectivo en USDT y una posición spot. La comparación valida contabilidad y sensibilidad a costos bajo esos supuestos. El trabajo estadístico fuera de muestra queda para la versión siguiente.
