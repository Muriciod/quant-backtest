# 0.17.0 · Liquidez histórica de Binance USDⓈ-M

**Publicación verificada.** Se creó el commit de versión [217a924865d7cd306f82fe91fb4c6ee12b48ccff](https://github.com/Muriciod/quant-backtest/commit/217a924865d7cd306f82fe91fb4c6ee12b48ccff), se hizo push a main y se comprobó que GitHub apuntaba al mismo hash antes de añadir esta constancia.

**Decisión científica · piloto técnico, sin evaluación predictiva.** Se reconstruyeron los primeros diez minutos del 1 de junio de 2024 UTC para BTCUSDT y ETHUSDT. Hubo una sola fecha común parcial, un sábado y primero de mes. No se cumple el mínimo de 90 días comunes completos del [protocolo L2I-01](protocolo-0.17.0.md). No se calcularon retornos, ventajas, significación ni P&L. No hay conclusión a favor o en contra del desequilibrio. OFA-01 y FPR-01 permanecen archivadas. Todo 2025 sigue reservado.

[Reproducir el panel](../TECHNICAL_GUIDE.md#reproducir-l2i-01) · [Inventario con SHA-256](../results/l2-0.17.0/inventory.csv) · [Calidad por contrato](../results/l2-0.17.0/quality.json) · [Motor](../src/quant_backtest/l2.py) · [Lector y visor](../research/pilot_0170.py)

## Auditoría y registro

Se revisaron AGENTS, README, ROADMAP y los informes anteriores, en particular la distinción de flujo y libro de 0.14.0, la selección de sesiones de 0.15.0 y la evaluación económica de 0.16.0. El repositorio estaba limpio y sincronizado en main, `84916a4aeca10d7c24e4dfd678acc11fb0a7ba5e`. Pasaron las 404 pruebas originales. Antes de consultar las muestras se publicó y verificó [el protocolo](https://github.com/Muriciod/quant-backtest/commit/2dbd84ae84ddaa0da87213134d4f748fb33b327d), SHA-256 `803a5cddf3f27bc63ffc0edaa711919b2a29d5376a448a06c12e98b36fb5b16a`. La fecha queda fuera de noviembre de 2023 a enero de 2024. No constituye una reserva independiente del resto del proyecto.

## Acceso, procedencia y costo

[Tardis para Binance Futures](https://docs.tardis.dev/historical-data-details/binance-futures) documenta históricos desde el 17 de noviembre de 2019, con acceso sin clave al primer día de cada mes. Se verificaron los cuatro tipos en los cinco símbolos con solicitudes HTTP de rango y respuestas 206. Los inicios son los de cada instrumento en el [catálogo de Tardis](https://api.tardis.dev/v1/exchanges/binance-futures). No prueban continuidad de cada canal. El interés abierto aparece desde el 13 de mayo de 2020.

Tamaños diarios comprimidos en **MB decimales** según Content-Range del 1 de junio de 2024. La última columna indica cuánto se conservó.

| Perpetuo | Desde UTC | L2 | Trades | Quotes | Ticker | Muestra |
|---|---|---:|---:|---:|---:|---|
| BTCUSDT | 2019-11-17 | 250,92 | 8,48 | 14,06 | 1,73 | 5,31 MB |
| ETHUSDT | 2019-11-27 | 308,85 | 16,55 | 16,70 | 1,84 | 5,31 MB |
| NEARUSDT | 2020-10-16 | 33,84 | 2,44 | 5,15 | 1,27 | Solo tamaño |
| AVAXUSDT | 2020-09-23 | 43,10 | 2,22 | 5,51 | 1,17 | Solo tamaño |
| LINKUSDT | 2020-01-17 | 59,15 | 4,01 | 6,93 | 1,40 | Solo tamaño |

Las tres consultas adicionales por instrumento y la de L2 se limitaron a un byte por archivo en NEAR, AVAX y LINK después de comprobar los prefijos de BTC y ETH. Añadir los tres supondría 166,18 MB diarios en esta fecha. Un piloto corto es viable por tamaño, queda por verificar la integridad de sus libros. No se descargaron jornadas completas, no se contrató ningún servicio y no se usaron credenciales.

Los [CSV normalizados](https://docs.tardis.dev/downloadable-csv-files/data-types) vienen en gzip, con coma, punto decimal, UTC en microsegundos, identificadores de mercado y símbolo y dos relojes. Se preservó el [orden de captura](https://docs.tardis.dev/downloadable-csv-files/overview).

- `incremental_book_L2` informa snapshot, lado, precio y cantidad absoluta pendiente por nivel. La profundidad inicial de referencia es de hasta [1.000 niveles por lado](https://docs.tardis.dev/faq/order-books). Los incrementos posteriores pueden contener precios más lejanos.
- `trades` aporta ID, lado agresor, precio y cantidad de cada ejecución. Se verificaron IDs consecutivos y valores positivos. El footprint acumula compras y ventas por precio y segundo. El CVD suma sus diferencias desde medianoche. No alimentan el mapa.
- `quotes` proporciona precios y cantidades de las mejores puntas derivados del L2. La reconciliación comprueba la implementación y no constituye una segunda fuente independiente ni equivale al canal nativo bookTicker.
- `derivative_ticker` incluye financiación, interés abierto, último precio, índice y marca. Se revisaron estructura, relojes y recuento. Hay campos opcionales vacíos. No se incorporaron a la señal.

Según las [condiciones de uso, apartados 9.1 a 9.4](https://docs.tardis.dev/legal/terms-of-service), se restringe la redistribución incluso de las muestras. El uso aquí es investigación interna. Se mantienen los prefijos, sus recibos HTTP, las capturas y el visor de un segundo en una carpeta local fuera del repositorio y de OneDrive. Solo se publican código sin series, procedencia, hashes y recuentos agregados de la ventana de diez minutos.

## Reconstrucción y calidad

Se comprobaron hashes antes de leer. Los archivos son prefijos binarios deliberados, sin tráiler ni CRC final verificable. Se exige una fila completa posterior al corte para cerrar el último lote. Si falta, se rechaza el prefijo. No se imputan datos al resto del día. Una revisión del proveedor puede cambiar los bytes incluso si las observaciones son iguales.

El motor procesa lotes por recepción común en el orden físico. Aplica el lote entero antes de comprobar las puntas. Reemplaza tamaños por precio con Decimal y elimina ceros, incluso si el nivel no existía. No usa el reloj del exchange para adelantar eventos. Cada corte incluye solo recepciones hasta ese instante. Un snapshot sustituye ambos lados y reinicia las memorias. Se ignoran incrementos sin estado inicial. Ante hueco mayor a dos segundos, lado vacío o cruce se exige otro snapshot. Un formato inválido, cantidad negativa, retroceso de recepción o descuadre de puntas detiene la auditoría. El umbral temporal es una precaución, no prueba de pérdida. Los CSV no exponen U, u y pu para repetir el control de secuencia del proveedor. El reloj de exchange puede incluir sustitución del proveedor si el original faltaba. La diferencia de los relojes no mide la latencia de una orden del investigador.

| Control en diez minutos | BTC | ETH |
|---|---:|---:|
| Filas de L2 | 515.391 | 495.462 |
| Lotes, incluido un snapshot por activo | 11.344 | 11.271 |
| Puntas conciliadas en precio y tamaño | 8.452 / 8.452 | 8.819 / 8.819 |
| Operaciones individuales | 14.100 | 18.181 |
| Filas de derivative_ticker | 886 | 896 |
| Cruces, lados vacíos, pausas > 2 s | 0 | 0 |
| Cortes con puntas válidas | 599 / 600 | 599 / 600 |
| Cortes fuera del intervalo inicial conservador | 19 | 0 |
| Cobertura bilateral a 5 / 10 / 25 pb | 443 / 245 / 0 | 599 / 599 / 289 |
| Cortes con S de cinco segundos | 225 | 595 |
| Cortes con máximo persistente bid / ask | 12 / 83 | 14 / 220 |

El primer segundo carece de snapshot en ambos activos. Se conserva el hueco. Cada cambio de mejor precio o cantidad tiene su quote al mismo instante local y se contrastaron todos los quotes. No aparecieron tamaños negativos ni discrepancias. La muestra no contiene reconexiones reales, cubiertas con pruebas sintéticas.

El snapshot normalizado trae incluso ceros y precios dispersos. Para evitar inferir cobertura hasta el precio más lejano se toma como borde fijo por lado el milésimo precio distinto del snapshot ordenado desde la mejor punta hacia fuera, incluidos ceros, o el último si hay menos. Es una aproximación conservadora, sin garantía de completitud interna. No se amplía con incrementos aislados. Si alguna punta sale de ese intervalo, solo se conservan puntas, medio y spread. En los demás cortes una banda incompleta queda sin cifra del lado afectado. Un cero medido se distingue de un faltante.

## Lectura del panel

El mapa agrupa cantidad pendiente en celdas de 2 USDT para BTC y 0,10 USDT para ETH, desde el borde inferior inclusivo. La vista recorta celdas por intersección con la ventana elegida. Las métricas usan precios exactos sin agrupar. La intensidad se ajusta al máximo visible, por lo que cambiar de ventana cambia la escala. La selección histórica puede mostrar datos posteriores al cursor, sin que intervengan en la señal.

Dentro de 10 pb del medio, OBI = (B − A)/(B + A) y razón = B/A. No se divide por cero. El cambio de profundidad es la diferencia frente al corte anterior en la banda móvil, que también cambia al desplazarse el medio. S promedia cinco OBI consecutivos válidos. El máximo de cada lado desempata por cercanía. Su distancia y el spread se expresan en pb del medio. La racha cuenta segundos consecutivos al mismo precio como máximo. Cinco o más reciben un rombo. Los recuentos son observaciones solapadas. No hay información L3 sobre identidad, prioridad, tamaño oculto ni permanencia de una misma orden. La retirada no demuestra spoofing.

## Recursos y verificación

- Había 42,37 GiB libres. Ocho prefijos sumaron 10.616.832 bytes en 23,35 s de transferencia y equivalen a 134.009.958 bytes al descomprimirlos íntegramente hasta el corte binario. El lector procesa en flujo hasta el testigo. El HTML ocupa 4.252.302 bytes.
- Una jornada de los cuatro canales para BTC y ETH costaría 619,12 MB comprimidos en esta fecha. Doce jornadas comparables ocuparían 7,43 GB y 90 ocuparían 55,72 GB antes de salidas y réplicas. Son extrapolaciones de almacenamiento, sujetas a actividad y época. Noventa jornadas excederían el espacio disponible.
- Dos corridas secuenciales con Python 3.11.8 tardaron 15,47 y 14,21 s, incluidos hashes, validación de los cuatro canales y HTML. Entre 65.300 y 71.100 filas L2/s equivalentes. Pico residente de 72,49 y 71,32 MB, medido con PeakWorkingSet64 del intérprete. El visor retiene los cortes en memoria. No extrapolar ese pico a días completos.
- Se verificaron byte a byte HTML y JSON. Un recálculo separado con precios en centavos y cantidades en milésimas confirmó puntas, bandas y celdas, además del CVD con Decimal. Se probó el HTML local en Edge con ambos contratos, navegación, cambio de ventana, zoom de profundidad, hueco inicial y ancho móvil. Pasaron **429 pruebas**, 404 previas y 25 nuevas, sin dependencias adicionales de ejecución.

## Recomendación para 0.18.0

Buscar primero disponibilidad de sesiones anteriores a 2025 con semanas contiguas, distintos días dentro del mes, secuencias originales y snapshots suficientes. Dimensionar almacenamiento externo y probar la tasa de cobertura bilateral sin cambiar los 10 pb. El calendario gratuito sesga la muestra hacia cambios de mes y posibles rebalanceos. Hay selección de supervivientes, dependencia entre segundos, ventanas solapadas y shocks comunes a BTC y ETH. Añadir contratos no genera fechas independientes.

Exigir el preflight de cobertura y potencia antes de formar etiquetas. Si se habilitara, conservar horizonte, controles y remuestreo conjunto registrados. Solo si hay evidencia preliminar corresponderá evaluar comisiones, spread observado, latencia, deslizamiento, financiación, consumo de niveles e impacto incierto. Tocar un precio no garantiza ejecución. Sin esos requisitos, mantener la hipótesis abierta sin estrategia ni ajuste retrospectivo.
