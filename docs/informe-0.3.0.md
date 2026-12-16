# Quant Backtest 0.3.0 · Informe técnico y estadístico

**Ninguna de las seis configuraciones superó el filtro previo de revisión.** EMA 20/50 produjo la señal exploratoria más favorable frente al control de riesgo comparable. El tamaño de muestra y la concentración de ganancias impiden atribuirle robustez. Donchian también quedó inconclusa. Bollinger, RSI, MACD y Momentum cumplieron la condición de descarte provisional en las configuraciones ensayadas.

## Diseño y trazabilidad

La auditoría de 0.2.0 confirmó 69 pruebas en verde, la ejecución al abrir la siguiente vela y el rechazo de discontinuidades. Por eso las seis estrategias usan la misma interfaz por cierre. La única regla nueva del motor es una comprobación temporal común previa a entregar la primera vela. El laboratorio valida el plan antes de solicitar datos, trabaja con la caché local verificada y calcula los controles después de las señales. Los controles se registran con cada experimento.

La matriz completa consta de seis estrategias, dos activos, dos frecuencias, cuatro períodos y tres escenarios de costos. Se ejecutó una configuración por hipótesis. El importe inicial fue 10.000 USDT y el nominal por entrada de estrategia 5.000 USDT. Cada experimento reinició efectivo, indicadores y órdenes. Las posiciones abiertas al final se marcaron al último cierre. [Protocolo previo](protocolo-0.3.0.md) · [Plan ejecutado](../results/lab-0.3.0/plan.toml)

| Etapa | Fechas UTC, fin exclusivo | Velas 1h / 4h por activo | Correlación BTC y ETH |
| --- | --- | ---: | ---: |
| Desarrollo | 01/01/2022 a 01/01/2023 | 8.760 / 2.190 | 0,894 |
| Desarrollo | 25/03/2023 a 01/01/2024 | 6.768 / 1.692 | 0,782 |
| Validación interna | 01/01/2024 a 01/07/2024 | 4.368 / 1.092 | 0,793 |
| Validación interna | 01/07/2024 a 01/01/2025 | 4.416 / 1.104 | 0,800 |

La correlación es la de Pearson entre retornos simples de cierres diarios UTC obtenidos de las velas de 1h, omitiendo el primer día de cada ventana. Los activos comparten buena parte de sus fluctuaciones. Las frecuencias observan los mismos precios y los escenarios cambian supuestos sobre cada trayectoria. Los 288 experimentos sirven para comparar sensibilidad. El número de observaciones independientes es mucho menor. Todo 2025 quedó reservado. Parte de 2023 y 2024 ya se había observado en 0.2.0.

## Resultados históricos

Las tablas muestran medianas por métrica de las ocho combinaciones de validación interna por estrategia y escenario. Cada celda es una corrida semestral. El exceso se calcula contra la referencia equivalente dentro de cada celda antes de tomar la mediana. Restar dos medianas por separado puede dar otro valor.

| Estrategia | Cero costos | Base | Estrés | Exceso base, pp | Supera al control | ≥30 cierres |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EMA 20/50 | 18,80 % | 17,32 % | 8,89 % | +7,88 | 7/8 | 4/8 |
| Donchian | 11,03 % | 7,85 % | −3,13 % | +1,56 | 4/8 | 4/8 |
| Bollinger | 2,35 % | −3,69 % | −22,10 % | −8,79 | 1/8 | 4/8 |
| RSI | −2,39 % | −4,61 % | −9,37 % | −5,98 | 2/8 | 1/8 |
| MACD | 10,91 % | −7,16 % | −34,34 % | −16,81 | 2/8 | 8/8 |
| Momentum | 12,21 % | −8,60 % | −28,49 % | −17,18 | 4/8 | 8/8 |

| Estrategia | Sharpe | Sortino | Profit Factor | DD máximo | Calmar | Expectancy USDT | Costos USDT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EMA | 1,73 | 2,51 | 1,89 | 13,33 % | 2,51 | 65,80 | 327,71 |
| Donchian | 0,98 | 1,45 | 1,46 | 11,41 % | 1,60 | 33,11 | 597,80 |
| Bollinger | −0,40 | −0,53 | 0,79 | 13,04 % | −0,57 | −8,95 | 831,96 |
| RSI | −0,43 | −0,56 | 0,73 | 11,26 % | −0,75 | −24,91 | 302,24 |
| MACD | −0,62 | −0,91 | 0,85 | 17,67 % | −0,79 | −8,20 | 1.647,39 |
| Momentum | −0,73 | −1,09 | 0,97 | 19,01 % | −0,16 | 2,84 | 2.068,91 |

Los ratios anualizados conservan la convención de 365 días. La expectancy incluye solo ciclos cerrados. La rentabilidad también recoge posiciones abiertas. Los 288 experimentos están disponibles, con 174 pérdidas y 114 ganancias. Hubo 92 corridas con menos de 30 operaciones cerradas, incluidas 19 de las 48 celdas base de validación. [CSV comparativo](../results/lab-0.3.0/comparison.csv) · [JSON consolidado](../results/lab-0.3.0/results.json)

## Exposición y riesgo

En la validación base, Buy and Hold pleno tuvo una mediana de retorno de 47,82 % y de drawdown máximo de 29,02 %. El efectivo tuvo 0 % en ambos. EMA mantuvo posición durante el 51,92 % del tiempo y su peso medio invertido fue 25,64 %, en medianas. El pasivo con peso equivalente rindió 9,31 % y tuvo 8,17 % de drawdown mediano. EMA rindió más y también sufrió caídas superiores a ese pasivo.

La referencia equiparada ajusta la compra una sola vez usando la exposición observada a posteriori. La diferencia máxima entre pesos medios fue inferior a 10⁻¹³. Persisten diferencias de riesgo por la secuencia de entradas y salidas. La exposición plena entra en la segunda apertura, incluyendo costos de compra. El efectivo se mantiene en moneda cotizada sin interés. [Comparación de equity](../results/lab-0.3.0/equity.svg) · [Comparación de drawdown](../results/lab-0.3.0/drawdown.svg)

## Qué limita la evidencia

- **Concentración y muestra.** En EMA, las tres mejores ganancias aportaron una mediana de 76,16 % de las ganancias positivas realizadas. En todas las celdas base de validación superaron el 50 %. Las cuatro de 4h cerraron entre 8 y 10 operaciones cada una. El exceso positivo de EMA aparece en siete celdas con mercados y períodos compartidos.
- **Dependencia del régimen.** En el escenario base, EMA tuvo una mediana de −21,82 % en 2022 y −0,52 % en el tramo de 2023. En los semestres de 2024 llegó a 17,55 % y 13,65 %. Reuniendo las cuatro ventanas, su mediana fue 17,02 % bajo alza sostenida y −11,06 % en las demás. En validación, las dos únicas celdas fuera del alza sostenida corresponden a ETH en el segundo semestre. La capacidad de distinguir efecto de activo y de régimen es limitada.
- **Activo y frecuencia.** En validación base, las medianas de EMA fueron 17,32 % en BTC y 13,87 % en ETH. Donchian obtuvo 8,80 % y 3,80 % respectivamente, pero su mediana pasó de −1,76 % en 1h a 11,19 % en 4h. El contraste de frecuencia también cambia la duración económica de cada ventana de indicadores.
- **Costos y saldo.** Con estrés, EMA perdió en dos celdas y Donchian en cuatro. MACD y Momentum pasaron de medianas positivas sin costos a negativas bajo costos base. Se registraron 25.383 rechazos por saldo insuficiente en 38 corridas. En validación ocurrieron únicamente bajo estrés, con 182 rechazos en MACD y 4.415 en Momentum. El nominal fijo impidió nuevas compras una vez agotado el saldo necesario. Una señal persistente pudo originar múltiples intentos. El efecto de los costos incluye el cambio en la trayectoria de exposición. [Auditoría de órdenes](../results/lab-0.3.0/orders.csv)
- **Alcance de la selección.** El descarte corresponde a la combinación de reglas y parámetros probada. Es especialmente provisional para RSI, con una sola celda de validación que alcanzó el umbral de cierres. Comparar varias hipótesis sobre mercados correlacionados permite detectar fragilidad, pero los umbrales exploratorios no prueban significación. [Criterios y fuentes](protocolo-0.3.0.md)

## Verificación

Pasaron las 69 pruebas originales y 30 nuevas, con 92 % de cobertura combinada de sentencias y ramas en el paquete. Se comprobaron calentamientos, cruces, indicadores, causalidad al cambiar velas futuras, cortes temporales, detección de planes inválidos, preservación de resultados parciales, controles y determinismo. Se verificó la conciliación de PnL bruto, costos y PnL neto, así como de realizado y no realizado en las 288 corridas.

La repetición desde el plan archivado produjo los mismos identificadores, registros de experimentos, órdenes, tablas, JSON y gráficos byte a byte. Los datos corresponden a 16 recortes verificados de Binance Vision. La reproducción depende de los originales locales, del código y de las versiones consignadas. [Instrucciones de reproducción](../TECHNICAL_GUIDE.md) · [Informe generado por el laboratorio](../results/lab-0.3.0/report.md)
