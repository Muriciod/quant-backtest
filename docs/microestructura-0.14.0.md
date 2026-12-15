# 0.14.0 · Requisitos de microestructura cripto

**Se recomienda empezar por auditar** operaciones individuales, agregados e interés abierto de los cinco perpetuos USDT. Medir el spread solo donde haya puntas sincronizadas. Posponer cualquier mapa de órdenes hasta contar con L2 secuencial. Esta entrega se limita al inventario y los requisitos.

## Qué está publicado

Conteo propio de los [60 listados originales](../market-data/raw/carry-0130/inventory/) de Binance USDⓈ-M para 2023 y 2024. Se verificó que los listados estuvieran completos y cada ZIP tuviera archivo de checksum asociado. Cada celda cuenta días publicados de 731. [Detalle por año, URL y bytes](../results/carry-0.13.0/catalog.csv). El conteo de archivos no certifica su contenido, los IDs o la continuidad intradía.

| Serie diaria | BTC | ETH | NEAR | AVAX | LINK | Tamaño ZIP conjunto |
|---|---:|---:|---:|---:|---:|---:|
| `trades` |731|731|731|731|731|57,31 GB|
| `aggTrades` |731|731|731|731|731|28,83 GB|
| `metrics` |731|731|730|731|731|44,77 MB|
| `bookTicker` |320|320|320|320|320|122,46 GB|
| `bookDepth` |728|729|727|728|728|1,60 GB|
| `liquidationSnapshot` |0|0|0|0|0|sin archivos|

Se usaron unidades decimales. `bookTicker` cubre los 320 días del 16 may 2023 al 30 mar 2024. Quedan 411 días fuera de ese tramo. Falta `metrics` de NEAR el 18 dic 2023. En `bookDepth` faltan el 8 y 9 feb 2023 para todos, el 13 jul para LINK, el 13 nov para NEAR y el 18 abr 2024 para BTC, NEAR y AVAX. Cero en el prefijo estándar de liquidaciones solo indica ausencia en ese catálogo.

## Qué puede construirse y a qué costo

| Necesidad | Fuente y alcance | Requisito de calidad |
|---|---|---|
| Operaciones y agregados | [Binance Public Data](https://github.com/binance/binance-public-data) publica precio, cantidad, identificador, tiempo y lado maker. `aggTrades` agrupa ejecuciones. | Validar checksum, reloj, IDs, duplicados, empates y huecos. Contrastar volúmenes y conteos. No sumar las dos fuentes. |
| Footprint, CVD y VWAP | Derivar de operaciones por nivel de precio y ventana. El comprador maker implica un vendedor agresor. | Versionar tick, unidad, sesión, signo y reinicio de acumulados. Conservar secuencia individual cuando importe. Son ejecuciones realizadas. |
| Open interest | `metrics` y [estadísticas oficiales](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics). | Auditar frecuencia, publicación, unidad y valor cotizado. Evitar interpolación predictiva. El total abierto no identifica dirección individual. |
| Spread | Puntas de `bookTicker`. Fuera del tramo, proveedor de BBO histórico o captura propia. | Emparejar último bid y ask válidos y conocidos antes del evento. Medir antigüedad y excluir puntas cruzadas o desactualizadas. |
| Libro L2 y actualizaciones | La [profundidad agregada](https://www.binance.com/en-KZ/support/faq/detail/afd1ccded7ca41108b281c927fefa3a0) resume bandas alrededor del precio medio. Para niveles se necesita una instantánea y deltas ordenados por precio y lado. | Seguir la [secuencia de Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly), verificar continuidad de `U/u/pu`, cantidades absolutas y reinicio ante huecos. Conservar hora del evento y de recepción. |
| Cancelaciones | L2 permite observar una reducción neta de tamaño. | Una reducción puede incorporar transacciones y cancelaciones. Para identificar órdenes y prioridad exactas se necesitaría información por orden, fuera del alcance de este inventario. |
| Heatmap del libro | Integrar profundidad observada por precio y tiempo solo donde sea válida la cadena L2. | Marcar cortes, cobertura y límites de profundidad. OHLCV, huellas de ejecución y volúmenes por banda no permiten recuperar las órdenes pasivas. |
| Liquidaciones y heatmaps | Evaluar un archivo externo de eventos forzosos o una captura futura del [flujo de liquidaciones](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/Liquidation-Order-Streams). | Verificar agregación y eventos omitidos. Separar cierres observados de mapas estimados de niveles futuros. Faltan posiciones privadas, precios de entrada, apalancamiento y garantías. |

El catálogo público se consulta sin tarifa de licencia de descarga observada. Descargar todos los conjuntos no vacíos implicaría unos **210 GB comprimidos** más almacenamiento, descompresión, cómputo y verificaciones. Conviene ensayar fechas comunes pequeñas, contrastar las dos representaciones de transacciones y presupuestar la de menor costo que conserve el detalle requerido.

Para L2 histórico, [Tardis documenta datos incrementales de Binance Futures y muestras](https://docs.tardis.dev/historical-data-details/binance-futures). Solicitar cotización y confirmar derechos de uso, disponibilidad por símbolo y fecha, granularidad, snapshots de reinicio y pérdidas de mensajes antes de contratar. Sin una cotización verificable queda indeterminado el costo de la cobertura completa. La captura propia futura requiere conexión persistente, reloj sincronizado, disco, vigilancia y recuperación. No recupera el pasado.

Antes de formular una señal, fijar el mercado y la unidad de tiempo, latencia, reglas de ejecución y costo, calendario independiente, manejo de huecos y criterio de descarte. Mantener 2025 cerrado. No se implementó un colector, estrategia de microestructura, heatmap ni conexión a cuentas.
