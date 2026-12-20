# ASD-03 · Inventario de desarrollo y elegibilidad

**Apto para el diseño registrado de 1 h y 4 h, solo exploración A/B.** El 20 de diciembre de 2026 a las 09:38:59 UTC, después de verificar el [registro](https://github.com/Muriciod/quant-backtest/commit/904f348797bddf26bc9f17c79f080faabae65c44) y el [dictamen sintético](https://github.com/Muriciod/quant-backtest/commit/7a5360e303b9247816e7a7ae462aa4b85309a0dd) en GitHub, se abrió exclusivamente la lista cerrada de entradas de USDⓈ-M. Las cinco series abarcan el comienzo de 2021 hasta el final de 2022 en UTC. Son fechas estudiadas y símbolos supervivientes. Sin cálculo histórico de retornos, etiquetas, predicciones, señales, posiciones ni ajustes. Primaria y réplica pendientes del titular.

## Evidencia que controla la habilitación

- [Matriz de cobertura](../results/discovery-0.29.0/coverage.csv) por contrato, frecuencia, reloj UTC y disponibilidad de variables.
- [Manifiesto ASD-03](../results/discovery-0.29.0/manifest.json) con las 360 identidades en orden y el SHA-256 de cada registro de procedencia canónico. Se refiere por hash al [manifiesto de originales](../results/discovery-0.28.0/manifest.json), que conserva URLs y hashes de archivos, CHECKSUM y páginas REST. SHA-256 del padre `fdcaab24d16363ce8f20de4addc6c29253af55d64653afcb2edc5fd634700d56`.
- [Acta sin etiquetas](../results/discovery-0.29.0/preflight.json) y [habilitación congelada](../results/discovery-0.29.0/eligibility.json) del calendario y las dos frecuencias. Esta última vincula el protocolo, la calibración, la matriz y el manifiesto, con SHA-256 propio `a72d9e53780dd91baa5c8b4540d19a18a46d0aaa5b0d38b5f6a3da873a10c966`. Solo se fija en el producto una vez verificado el commit remoto del inventario.
- El [lector de consulta](../quant_terminal/discovery/adaptive/inputs.py) y el [inventario](../research/preflight_0290.py) reutilizan la validación horaria. La interfaz comprueba los archivos antes de iniciar. El investigador vuelve a verificar al iniciar o reanudar y consume en memoria las mismas observaciones verificadas. Si falla un solo mes, símbolo, marca horaria, pago o hash no se habilita una campaña reducida. No hay búsqueda en otros directorios ni descarga automática.

| Contrato | Pares 1 h contrato y marca | Pares 4 h completos | Pagos | Pagos sin marca propia | Pagos desplazados del comienzo del intervalo |
|---|---:|---:|---:|---:|---:|
| BTCUSDT | 17.520 | 4.380 | 2.190 | 2.190 | 1.456 |
| ETHUSDT | 17.520 | 4.380 | 2.190 | 2.190 | 1.456 |
| NEARUSDT | 17.520 | 4.380 | 2.190 | 2.190 | 1.456 |
| AVAXUSDT | 17.520 | 4.380 | 2.190 | 2.190 | 1.456 |
| LINKUSDT | 17.520 | 4.380 | 2.190 | 2.190 | 1.456 |

Las 87.600 horas tienen precios negociados y marcas horarias. Se verificaron alineación, límites OHLC, actividad, volumen comprador, calendario de ocho horas y el VWAP de 12 y 24 velas. Por instrumento hubo 17.509 y 17.497 observaciones disponibles en 1 h, 4.369 y 4.357 en 4 h, respectivamente. Los bloques de 4 h son agregaciones de cuatro velas consecutivas UTC completas. No se interpoló ni se estudió la rentabilidad de ninguna variante.

**Limitación de financiación.** Los 10.950 pagos carecen de marca incluida en el registro de pago. Hay 7.280 con instante posterior al comienzo de su intervalo y dentro del primer minuto permitido. Se conserva cada instante. El protocolo emplea la apertura de la vela horaria de marca para estimar el flujo, informa cuántos devengos se aproximaron y la sensibilidad a ±10 pb, a cantidad fija. La aproximación no supone conocer una cotización exacta a la hora de cada pago. El pago se aplica a posiciones abiertas en ese instante según la convención (entrada, salida].

## Alcance, procedencia y consumo

El desglose de 5 × 24 × 3 meses-tipo verificados incluye 346 ZIP con sus 346 comprobantes y 134 páginas REST. Algunas series de financiación se contrastan por ambos medios. Se verificaron 8.863.862 bytes de ZIP y respuestas, sin contar los comprobantes. En esta versión no se compraron datos, no se descargó mercado ni se duplicaron originales. Los cuatro archivos del inventario suman 59.355 bytes. La comprobación local tomó 7,625 s de pared, de ellos 7,015 s hasta terminar de leer y convertir, 3,875 s CPU y 205.488.128 bytes de pico residente observado. La verificación Git y el arranque del intérprete son previos al cronómetro de lectura. Las adquisiciones antiguas y sus gastos de red pertenecen a ASD-02.

Los [archivos públicos de Binance](https://github.com/binance/binance-public-data) y la [documentación de USDⓈ-M](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data) definen las fuentes. Para 15 y 5 minutos existe un [preparador opcional](../research/optional_0290.py) fuera del investigador. Solo acepta un símbolo de receta sin el sufijo USDT, un tipo entre `klines` y `markPriceKlines`, un intervalo y dos meses explícitos entre 2021-01 y 2022-12 inclusive. Por ejemplo, desde el repositorio con Python, previa decisión de preparar esos datos y con conexión, se puede solicitar un único mes mediante

```powershell
.venv/Scripts/python.exe -m research.optional_0290 --asset BTC --kind klines --interval 15m --start 2021-01 --end 2021-01
```

No se ejecutó esa descarga en la entrega. El preparador exige el comprobante oficial, limita cada solicitud a un mes, bloquea redirecciones y archivos extra, registra SHA-256 y muestra progreso. Mantiene originales y un registro de consumo en `%USERPROFILE%\QuantBacktest\ASD-03\optional`, fuera del repositorio y OneDrive. Acumula hasta 2 GiB de transferencia, con cargo conservador ante error, hasta 6 GiB de caché adicional y una reserva libre de 8 GiB. No modifica la elegibilidad. Sin puntas ejecutables, profundidad y hora de recepción comprobables, 15 y 5 minutos quedan en factibilidad. Un minuto, ticks y libro de órdenes quedan fuera. La simulación 1 h y 4 h también supone ejecución, costos y demora. No acredita scalping ni la posibilidad de operar en condiciones reales.
