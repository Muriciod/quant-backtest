# 0.18.0 · Captura pública de Binance USDⓈ-M

**Publicación verificada.** Tras el push a main, GitHub y el repositorio local coincidieron en el [commit de versión 744f62ffcc35058d682ed955a0058f682e6a9880](https://github.com/Muriciod/quant-backtest/commit/744f62ffcc35058d682ed955a0058f682e6a9880) antes de añadir esta constancia.

**Decisión científica.** L2I-01 continúa en piloto técnico. Los archivos son útiles para auditar la ingesta y reconstruir secuencias. El reloj local presenta desfase y la cobertura bilateral resulta insuficiente para iniciar una evaluación. El 15 de diciembre de 2026 queda fuera de la ventana prospectiva. No se calcularon retornos, correlaciones futuras, P&L ni eficacia. Todo 2025 sigue reservado. Sin órdenes, credenciales, aprendizaje automático ni suscripciones contratadas.

[Inicio y control](../TECHNICAL_GUIDE.md#piloto-breve-y-control) · [Código](../research/live.py) · [Sincronización](../research/live_book.py) · [Almacenamiento](../research/live_store.py) · [Pruebas](../tests/test_live.py)

## Auditoría y registro previo

Se partió de main limpio y sincronizado en `ea2460cefc6690fbd11fd7a3606b77958311d5f0`. Se revisaron AGENTS, README, ROADMAP, el [informe 0.17.0](informe-0.17.0.md) y el [protocolo original](protocolo-0.17.0.md). Pasaron las 429 pruebas de partida. El [registro prospectivo](https://github.com/Muriciod/quant-backtest/commit/6f5c57c60eda1e94cc205aab4fc214db92bba0bc) se publicó y verificó antes de las conexiones. BTC y ETH son la muestra fija para enero a junio de 2027 UTC. El mínimo sigue siendo de 90 días comunes completos en seis meses, 95 % de segundos válidos por activo y día y potencia previa del 80 %. Ningún piloto cuenta para ese mínimo.

## Alternativas históricas

Consulta documental del 15 de diciembre de 2026. La cobertura anunciada depende del contrato y del canal. Se requiere comprobar continuidad con los archivos y sus licencias antes de incorporar un proveedor. No se descargaron series para esta comparación.

| Fuente | L2, secuencia y snapshots | Flujo, puntas y liquidaciones | Formato, almacenamiento y costo |
|---|---|---|---|
| [Binance Public Data](https://github.com/binance/binance-public-data) y [archivo USDⓈ-M](https://data.binance.vision/?prefix=data/futures/um/daily/) | bookDepth por bandas no permite repetir los deltas por precio ni U/u/pu. No se verificó una fuente gratuita continua del libro completo. | Trades y aggTrades. bookTicker requiere verificar fechas, como en [0.15.0](informe-0.15.0.md). Sin garantía de liquidaciones completas. | ZIP diarios o mensuales, CSV y checksums gratuitos. Descargar por instrumento y canal. Los resúmenes ahorran espacio perdiendo granularidad. |
| [Tardis](https://docs.tardis.dev/historical-data-details/binance-futures) | Mercado desde 17/11/2019 según instrumento. En formato nativo, depth y depthSnapshot REST hasta 1.000 niveles por lado, validación de solapamiento y pu/u. Los CSV normalizados no conservan la cadena original. | Trades, bookTicker nativo y forceOrder desde enero de 2020. Desde abril de 2021 Binance solo difunde la última liquidación por símbolo en cada ventana de un segundo según el proveedor. | Replay nativo o CSV gzip. En la medición de 0.17.0, cuatro CSV de BTC y ETH sumaban 619,12 MB/día el 01/06/2024. Primer día del mes gratuito, [suscripción variable](https://docs.tardis.dev/faq/billing-and-subscriptions) para continuidad. |
| [Crypto Lake](https://crypto-lake.com/data/) | book_delta_v2 y snapshots profundos por minuto, además de libro rápido de 20 niveles. Confirmar fechas y equivalencia de sus IDs con U/u/pu. | Trades, nivel 1 derivado, liquidaciones limitadas por el origen, OI y financiación. | Parquet comprimido por día, símbolo y mercado en S3. Plan individual de pago con límite flexible de 300 GB de descarga al mes. Tarifa vigente sin verificar. |
| [L2WS](https://data.l2ws.com/) | BTC, ETH y SOL USDⓈ-M, diffs cada 100 ms, continuidad por pu y anclas REST cada 300 s. Verificar días grabados y campos exportables. | Trades, puntas reconstruibles, sin confirmar bookTicker nativo. Liquidaciones premium desde el 14/11/2026. | SQL alojado y API. Starter USD 49/mes con 30 días y 10 GB de API al mes. Pro USD 149/mes con histórico grabado y 100 GB/mes. No asumir descarga masiva libre. |

La fuente más adecuada para auditar secuencias previas sería el replay nativo de Tardis sujeto a licencia y validación por fecha. Los primeros de mes gratuitos no resuelven el sesgo de calendario. Las cuotas de transferencia de terceros y el volumen en disco de la captura local miden cosas diferentes.

## Captura y cobertura

Dos [conexiones WebSocket oficiales](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect) por contrato, solo lectura. En `/public`, depth@100ms y bookTicker. En `/market`, aggTrade y markPrice@1s. Se conservan los campos de cada mensaje, incluidos E y T con su significado propio, IDs de operaciones y precios y cantidades en texto. En markPrice, p es la marca, r la tasa indicada y T el próximo instante de financiación. No se infieren pagos efectivos. aggTrade agrupa ejecuciones y no identifica cada fill. El footprint usa cantidad base por precio y lado agresor. CVD reinicia al perder continuidad. No se captura forceOrder en esta versión.

Se aplica el [procedimiento oficial de profundidad](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly). Tras recibir profundidad comienza el búfer de hasta 500 lotes y se consulta `/fapi/v1/depth?limit=1000` por símbolo. Se descartan u inferiores al snapshot, se exige U ≤ lastUpdateId ≤ u y después pu igual al u anterior. Un duplicado consecutivo idéntico se conserva en bruto y se omite en el estado. Una contradicción invalida el tramo. El motor Decimal de 0.17.0 admite un único lote retenido junto al snapshot, antes del primer corte. Se mantiene el alcance conservador de ese snapshot. Un lado medido con cantidad cero difiere de un lado desconocido. Faltan OBI y S si no se puede medir la banda de 10 pb. Cada renovación de cinco minutos descarta la memoria y exige otro enlace. La espera y los primeros cuatro cortes sin historia para S cuentan contra la cobertura.

Se sondea `/fapi/v1/openInterest` aproximadamente cada minuto. La marca de OI del panel caduca a los 90 s. `/fapi/v1/time` estima el desfase cada cinco minutos con el punto medio local de la consulta. Un GET por segundo como máximo en el proceso, espera común ante 429/418 con Retry-After en segundos y reconexión exponencial de 1 a 60 s por canal. Las conexiones pueden caducar a las 24 h. Ausencia de profundidad por más de dos segundos o de marca por cinco provoca reconexión del canal. No se garantiza detectar pérdidas aisladas de canales sin secuencia consecutiva. Los mensajes de red se datan al procesar su recepción en Python, no en la tarjeta de red. Carga, colas y reloj influyen en el desfase.

## Pilotos reales y reproducción

El primer ensayo de 30 s obtuvo 69.518 mensajes WebSocket y dos snapshots enlazados. Sirvió para detectar diferencias negativas entre relojes. Su primera versión contó también el tiempo de cierre. Se corrigió el corte al cancelar la recepción y se añadió la medición del reloj para el piloto principal. Se conservaron las dos sesiones en `$HOME/QuantBacktest/Live-0180/pilot` sin empalmarlas.

**Piloto principal** del 15/12/2026 de 15:06:55,893 a 15:08:25,919 UTC según el reloj local, 90,025 s. Cuota de 128 MiB. Sesión `73e1081f7d8642289762e3fd71b53500`.

| Métrica | BTCUSDT | ETHUSDT |
|---|---:|---:|
| Mensajes WebSocket | 150.706 | 134.147 |
| Mensajes por segundo | 1.674,04 | 1.490,10 |
| Deltas L2 / snapshots / bookTicker | 866 / 1 / 143.383 | 864 / 1 / 129.734 |
| aggTrade / marca con tasa / OI | 6.369 / 88 / 2 | 3.461 / 88 / 2 |
| Cortes con libro / 90 | 86 | 85 |
| Sin libro durante arranque | 4 | 5 |
| Cobertura bilateral 5 / 10 / 25 pb | 85 / 70 / 5 | 85 / 85 / 85 |
| Cobertura bilateral 10 pb sobre 90 | 77,78 % | 94,44 % |
| S de cinco segundos disponible | 54 | 81 |
| Interrupciones / resincronizaciones / duplicados L2 | 0 / 0 / 0 | 0 / 0 / 0 |
| Recepción menos E, media en ms | −522,509 | −516,684 |
| Bytes gzip | 4.172.929 | 3.881.759 |

Todos los mensajes WebSocket del piloto principal tuvieron diferencia negativa. La consulta horaria situó al servidor unos 833,8 ms por delante del reloj local con ida y vuelta de 448,5 ms. No se ajustaron timestamps ni el reloj de Windows. Antes de la campaña hay que sincronizar y volver a auditar. Estos resultados no permiten aislar la latencia de transporte.

Los archivos y sus metadatos sumaron 8.055.316 bytes. Pico residente muestreado del proceso de 53,58 MB y CPU máxima muestreada de 46,6 % de un núcleo lógico. Sin incluir navegador ni servidor del panel. Con esa actividad, unos 7,73 GB/día, 1,40 TB para 181 días y unas 6 h 40 min con 2 GiB vacíos. Había unos 44,5 GB disponibles en C al inicio. No se amplió a cinco activos ni se inició la campaña. La muestra es corta y el tráfico puede crecer significativamente.

SHA-256 de los segmentos comprimidos del piloto principal

- BTC `68bc8cf117ce4e4168cc4a3186dcff345cb0fdd05329c732e99e85839cc04c16`
- ETH `2b19835153cbf2d8b5464404d8f3f63eac226cce8789e47736c7f40ccebfa476`

Segunda comprobación independiente por lectura de gzip del piloto principal. Se comprobó la cadena pu/u de cada par de deltas, la continuidad de IDs aggTrade, bid inferior a ask en cada bookTicker y presencia de precios de marca positivos, tasa y próximo instante. Sin fallos. En el navegador se comprobaron cambio BTC/ETH, actualización, OI, cobertura incompleta, OBI, spread, footprint y CVD.

Tras observar la pérdida de alcance se agregó renovación técnica del snapshot cada 300 s, sin cambiar la banda ni la hipótesis. Se probó por separado durante 24,068 s con intervalo acelerado de 10 s solo en esa ejecución. Hubo 56.097 mensajes, una renovación y dos enlaces correctos por activo. Sin errores al repetir las secuencias. No se ensayaron 24 horas, caídas reales de Binance ni agotamiento físico del disco.

## Archivos y controles

Cada sesión crea archivos nuevos `AAAA-MM-DD/SIMBOLO/HH-uuid.jsonl.gz` por hora de recepción UTC y un `.meta` con extremos en µs, recuentos y SHA-256. Gzip concatena bloques cada segundo aproximadamente o al reunir 256 KiB sin comprimir. Se conserva el contenido JSON, no los bytes del transporte. `start` conserva el último estado anterior, `interruption` los incidentes, `refresh` el cambio planificado, `synced` el primer enlace y `end` el cierre. Tratar como desconocido desde el último dato fiable hasta el nuevo enlace, incluido el intervalo entre ejecuciones. Las métricas periódicas y el estado local aportan contadores y recursos. El archivo de estado es reemplazable y no forma parte del archivo histórico.

La cuota controla los segmentos y reserva sus metadatos. El estado y los archivos auxiliares requieren margen adicional. Al parar por capacidad se sellan los bloques completos y puede faltar el último bloque o el evento de cierre. Un corte brusco puede dejar `.part` y perder datos aún en memoria. Conservarlos y revisar antes del análisis. Un checksum local detecta alteraciones accidentales, sin certificar completitud del proveedor. La comprobación de calidad acumula los contadores de cierre por símbolo. No sustituye al futuro control del calendario, la alineación de tramos y la potencia.

```powershell
.\.venv\Scripts\python.exe -m research.live quality
.\.venv\Scripts\python.exe -m research.live quality --base "$HOME/QuantBacktest/Live-0180-refresh"
.\.venv\Scripts\python.exe -m pytest
```

Las dos verificaciones leyeron 354.405 y 56.119 registros incluidos controles, con cero errores de secuencia y cero tramos sin cierre. Pasaron **453 pruebas**, las 429 originales y 24 nuevas. Incluyen desconexión y retorno, invalidación inmediata durante un cierre lento, huecos, duplicados, snapshots erróneos, renovación, pausa local, disco y cuota, rotación, reinicio, cierre, exclusión de procesos simultáneos, verificación de archivos y servidor local. Solo se publican código, documentación y cifras agregadas.
