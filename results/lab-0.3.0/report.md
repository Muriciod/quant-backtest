# Laboratorio cuantitativo · 0.3.0

Se registraron 288 experimentos, incluidos 174 con pérdida. Cada ventana arranca en efectivo y con indicadores vacíos. Las fechas finales son exclusivas en UTC.

## Validación interna

Medianas por configuración con el mismo peso por celda. El exceso se calcula primero por celda, en puntos porcentuales frente a la compra pasiva con igual peso invertido medio. La última columna de conteo indica cuántas celdas base alcanzan 30 cierres.

| Estrategia | Base | Estrés | Exceso (pp) | DD máximo | 3 mejores / ganancias | ≥30 cierres | Decisión |
|---|---:|---:|---:|---:|---:|---:|---|
| EMA | 17,32% | 8,89% | 7,88 | 13,33% | 76,16% | 4/8 | Inconclusa |
| Donchian | 7,85% | -3,13% | 1,56 | 11,41% | 66,10% | 4/8 | Inconclusa |
| Bollinger | -3,69% | -22,10% | -8,79 | 13,04% | 28,08% | 4/8 | Descarte provisional |
| RSI | -4,61% | -9,37% | -5,98 | 11,26% | 61,34% | 1/8 | Descarte provisional |
| MACD | -7,16% | -34,34% | -16,81 | 17,67% | 33,31% | 8/8 | Descarte provisional |
| Momentum | -8,60% | -28,49% | -17,18 | 19,01% | 53,56% | 8/8 | Descarte provisional |

El descarte exige medianas no positivas de retorno base y exceso. La revisión exige 75 % de celdas con muestra suficiente, exceso y estrés positivos, drawdown ≤25 %, concentración ≤50 % y medianas positivas en cada activo, frecuencia y fuera del alza sostenida. Los demás casos quedan inconclusos. Son filtros exploratorios.

## Operaciones y sensibilidad en validación

Los conteos de ventaja y pérdidas usan las mismas combinaciones de activo, temporalidad y ventana. La concentración alta significa que las tres mejores operaciones aportaron más de la mitad de las ganancias positivas realizadas.

| Estrategia | Supera B&H equivalente en base | Pierde en estrés | Concentración alta en base | Mediana de cierres en base |
|---|---:|---:|---:|---:|
| EMA | 7/8 | 2/8 | 8/8 | 20 |
| Donchian | 4/8 | 4/8 | 5/8 | 37 |
| Bollinger | 1/8 | 8/8 | 1/8 | 52 |
| RSI | 2/8 | 7/8 | 5/8 | 19 |
| MACD | 2/8 | 6/8 | 2/8 | 102.5 |
| Momentum | 4/8 | 6/8 | 4/8 | 129 |

En la matriz completa hubo 25383 rechazos en 38 experimentos. El nominal fijo puede superar el efectivo tras sufrir pérdidas. Las señales posteriores pueden volver a intentarlo. Esto limita la exposición y afecta la comparación entre costos. El registro de órdenes incluye cada motivo.

## Riesgo y comparaciones pasivas

Medianas de validación base. El peso mide la fracción invertida del equity. El tiempo mide la fracción de velas con posición. El efectivo tiene rendimiento y drawdown cero.

| Estrategia | Peso | Tiempo | B&H equivalente | DD equivalente | B&H pleno | DD pleno | Costos USDT |
|---|---:|---:|---:|---:|---:|---:|---:|
| EMA | 25,64% | 51,92% | 9,31% | 8,17% | 47,82% | 29,02% | 327.71 |
| Donchian | 21,15% | 41,93% | 7,78% | 6,74% | 47,82% | 29,02% | 597.80 |
| Bollinger | 13,29% | 26,58% | 4,69% | 3,99% | 47,82% | 29,02% | 831.96 |
| RSI | 8,37% | 16,17% | 2,78% | 2,52% | 47,82% | 29,02% | 302.24 |
| MACD | 25,26% | 48,53% | 9,09% | 7,83% | 47,82% | 29,02% | 1647.39 |
| Momentum | 29,22% | 53,57% | 10,78% | 8,94% | 47,82% | 29,02% | 2068.91 |

## Activo · retorno mediano base

| Estrategia | BTC/USDT | ETH/USDT |
|---|---:|---:|
| EMA | 9,55% | 3,54% |
| Donchian | 2,05% | -3,94% |
| Bollinger | -7,46% | -16,41% |
| RSI | -5,94% | -5,04% |
| MACD | -19,12% | -9,73% |
| Momentum | -24,70% | -19,93% |

## Temporalidad · retorno mediano base

| Estrategia | 1h | 4h |
|---|---:|---:|
| EMA | 2,26% | 10,83% |
| Donchian | -11,26% | 7,60% |
| Bollinger | -15,62% | -2,20% |
| RSI | -8,26% | -3,42% |
| MACD | -23,94% | 4,85% |
| Momentum | -42,79% | -2,27% |

## Inicio UTC · retorno mediano base

| Estrategia | 2022-01-01 | 2023-03-25 | 2024-01-01 | 2024-07-01 |
|---|---:|---:|---:|---:|
| EMA | -21,82% | -0,52% | 17,55% | 13,65% |
| Donchian | -22,02% | -7,43% | 4,75% | 7,85% |
| Bollinger | -50,98% | -5,71% | -2,20% | -8,85% |
| RSI | -22,76% | 0,60% | 1,48% | -9,37% |
| MACD | -43,72% | -9,63% | -7,16% | -3,93% |
| Momentum | -39,48% | -31,26% | -3,75% | -8,60% |

## Alza sostenida · retorno mediano base

| Estrategia | No | Sí |
|---|---:|---:|
| EMA | -11,06% | 17,02% |
| Donchian | -17,57% | 3,69% |
| Bollinger | -46,00% | -1,96% |
| RSI | -18,46% | 0,04% |
| MACD | -34,28% | -7,16% |
| Momentum | -32,22% | -18,12% |

## Períodos y sensibilidad

| Fase | Inicio UTC | Fin UTC | Activo | Intervalo | Retorno activo | Alza sostenida |
|---|---|---|---|---|---:|---|
| Desarrollo | 2022-01-01 | 2023-01-01 | BTC/USDT | 1h | -64,21% | No |
| Desarrollo | 2022-01-01 | 2023-01-01 | BTC/USDT | 4h | -64,21% | No |
| Desarrollo | 2022-01-01 | 2023-01-01 | ETH/USDT | 1h | -67,46% | No |
| Desarrollo | 2022-01-01 | 2023-01-01 | ETH/USDT | 4h | -67,46% | No |
| Desarrollo | 2023-03-25 | 2024-01-01 | BTC/USDT | 1h | 54,01% | Sí |
| Desarrollo | 2023-03-25 | 2024-01-01 | BTC/USDT | 4h | 54,01% | Sí |
| Desarrollo | 2023-03-25 | 2024-01-01 | ETH/USDT | 1h | 30,42% | Sí |
| Desarrollo | 2023-03-25 | 2024-01-01 | ETH/USDT | 4h | 30,42% | Sí |
| Validación | 2024-01-01 | 2024-07-01 | BTC/USDT | 1h | 48,45% | Sí |
| Validación | 2024-01-01 | 2024-07-01 | BTC/USDT | 4h | 48,45% | Sí |
| Validación | 2024-01-01 | 2024-07-01 | ETH/USDT | 1h | 50,67% | Sí |
| Validación | 2024-01-01 | 2024-07-01 | ETH/USDT | 4h | 50,67% | Sí |
| Validación | 2024-07-01 | 2025-01-01 | BTC/USDT | 1h | 49,07% | Sí |
| Validación | 2024-07-01 | 2025-01-01 | BTC/USDT | 4h | 49,07% | Sí |
| Validación | 2024-07-01 | 2025-01-01 | ETH/USDT | 1h | -2,92% | No |
| Validación | 2024-07-01 | 2025-01-01 | ETH/USDT | 4h | -2,92% | No |

Los desgloses por activo, temporalidad, inicio y régimen incluyen las dos fases. Se identifica alza sostenida con subida de al menos 20 % y dos tercios de meses positivos en la ventana, incluidos meses parciales. La etiqueta se calcula a posteriori.

## Alcance estadístico

La exposición equivalente se estima a posteriori y solo sirve como comparación descriptiva. La concentración ignora posiciones abiertas y se omite cuando faltan operaciones ganadoras. Los costos son escenarios hipotéticos. El drawdown se mide al cierre. Las ventanas tienen duraciones distintas y las medianas de retornos simples no constituyen una curva acumulada.

Los activos, las temporalidades y los escenarios comparten información. Los conteos de celdas no son réplicas independientes. Los resultados previos ya cubren parte del historial. La selección entre varias hipótesis y la escasez de regímenes limitan la inferencia. El año 2025 queda reservado. La validación interna no demuestra una ventaja estadística ni rentabilidad futura.

[Equity](equity.svg) · [Drawdown](drawdown.svg) · [Tabla completa](comparison.csv) · [Resultados y controles](results.json) · [Órdenes](orders.csv) · [Parámetros](plan.toml)
