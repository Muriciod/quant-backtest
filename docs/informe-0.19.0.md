# 0.19.0 · Presupuesto y confiabilidad de L2I-01

**Publicación verificada.** Tras el push de la versión, GitHub y el clon local coincidieron en main en [14b9159b3535118db8f98c44e4246a6e78caf8f9](https://github.com/Muriciod/quant-backtest/commit/14b9159b3535118db8f98c44e4246a6e78caf8f9) antes de registrar esta constancia.

**Decisión del 15/12/2026.** Mantener el piloto técnico. RESEARCH conservó todos los eventos L2 y reprodujo los 180 cortes técnicos del piloto de referencia. Redujo el archivo un 75,62 % con pérdida explícita de granularidad de bookTicker. El reloj local falló las comprobaciones. Queda pendiente el [piloto de 24 horas](../TECHNICAL_GUIDE.md#reloj-de-windows-y-piloto-de-24-horas-pendiente), sujeto además a autorización. No se inició la campaña.

## Auditoría

Se partió de main limpio, verificado contra GitHub en `8bad777769428713b3cd65fb9d0a7ab5ed1cc5f2`. Se revisaron AGENTS, README, ROADMAP, [0.17.0](informe-0.17.0.md), [0.18.0](informe-0.18.0.md) y los dos registros. Pasaron las 453 pruebas previas. Los protocolos siguen intactos.

- [L2I-01](protocolo-0.17.0.md) · SHA-256 `803a5cddf3f27bc63ffc0edaa711919b2a29d5376a448a06c12e98b36fb5b16a`.
- [Calendario](protocolo-0.18.0.md) · SHA-256 `7db8c8903c1d34db619d6e10111179ec8005a1ddd650aad9f5a92a5731ec10fd`.

Solo BTCUSDT y ETHUSDT. Del 01/01/2027 al 01/07/2027 UTC excluido, 181 días. Al menos 90 días comunes completos en los seis meses, incluidos todos los días de semana y las tres partes del mes, con ≥ 82.080 de 86.400 segundos válidos por activo y día. Se mantiene la potencia previa ≥ 80 % y el resto de criterios, ventanas, controles y costos. Los pilotos no cuentan. Sin retornos, etiquetas futuras, operaciones, credenciales ni acceso al período reservado de 2025.

## El mismo tráfico antes y después

Sesión original `73e1081f7d8642289762e3fd71b53500`, 90,025284 s desde el primer registro hasta el último. Se verificaron SHA-256 y recuentos de ambos gzip. Los bytes de JSONL son exactos. Los miembros gzip originales mezclan canales y comparten diccionario. Para atribuir volumen se comprimió cada canal por separado, una vez por símbolo, sumando los dos tamaños. Esas columnas son medidas de recompresión y no suman el archivo mixto.

| Canal | Registros | JSONL bytes | gzip 3 aislado | Zstd 5 aislado |
|---|---:|---:|---:|---:|
| Book Ticker | 273.117 | 61.211.828 | 4.312.504 | 3.119.268 |
| Actualizaciones L2 | 1.730 | 10.000.387 | 2.598.658 | 2.042.227 |
| Aggregate Trades | 9.830 | 2.223.999 | 245.679 | 189.624 |
| Snapshots | 2 | 83.007 | 23.132 | 20.223 |
| Mark Price | 176 | 43.384 | 6.103 | 5.041 |
| Open Interest | 4 | 530 | 308 | 296 |
| Controles, incluidos reloj y métricas | 14 | 3.190 | 1.358 | 1.311 |
| Metadatos separados, dos archivos | 2 | 628 | sin comprimir | sin comprimir |

Book Ticker domina FULL, seguido de los incrementos. En RESEARCH dominan los incrementos. En las réplicas del mismo flujo, con cierre de bloque al cambiar de segundo UTC o alcanzar 256 KiB, los tamaños medidos fueron los siguientes.

| Representación | Datos y metadatos en bytes | Cambio respecto de 0.18.0 |
|---|---:|---:|
| Original gzip | 8.054.688 + 628 = 8.055.316 | referencia |
| Parquet con Zstd 5 | 5.508.555 con pie interno | −31,62 % |
| FULL, JSONL compacto Zstd 5 | 5.125.225 + 742 = 5.125.967 | −36,37 % |
| RESEARCH, mismo formato | 1.963.194 + 742 = 1.963.936 | −75,62 % |

Parquet separó tiempo, canal y columnas tipadas del ticker, con diccionario y JSON binario para otros mensajes variables. Se comprobó igualdad de tablas al releer. Mide un diseño columnar concreto, en memoria y sin manifiesto SHA externo. Una tabla normalizada por nivel requeriría índices de evento, lado y posición para preservar el orden. Para escritura incremental se eligieron marcos Zstandard independientes, con checksum, sin esperar al cierre de una tabla. PyArrow solo se necesita para reproducir la comparación.

FULL conserva el contenido JSON recibido por la aplicación, incluidas claves adicionales, secuencias, decimales de mercado en texto y orden de archivo. Se excluyen bytes de transporte, envoltorio de multiplexación y formato léxico de JSON. El archivo usa tuplas de UTC en µs, diferencia del contador monotónico respecto de UTC, tipo y datos. Dentro de cada lado de un lote L2 se separan cantidades textuales y diferencias enteras de precios en centésimas. Si el formato no es canónico se conserva el lado original. No hay redondeo. Una réplica de 0.18.0 deja nulo el reloj monotónico ausente. La captura nueva lo registra en cada evento retenido.

RESEARCH conserva solo la primera punta nativa por símbolo y segundo UTC con actividad, 178 de 273.117 en la referencia. Se pierden 272.939 mensajes. No permite conciliar cada cambio nativo, reconstruir la última punta nativa del segundo ni investigar su trayectoria intrasegundo. La sesión sigue recibiendo todos los canales y cuenta todos los mensajes. La reducción es de disco. No se garantiza reducción de CPU ni de red.

El protocolo usa el último lote completo L2 recibido hasta cada corte inclusive para las puntas, medio, profundidad y OBI. Para la ejecución eventual exige el primer libro elegible desde 250 o 500 ms, con cantidades de cada nivel. Ninguna de estas operaciones consume bookTicker. Ambos perfiles preservan todos los snapshots y deltas, controles de enlace y pérdidas, recepción, flujo, marca y OI. La financiación indicada por la marca se mantiene separada de la efectiva. Cada cinco minutos se consulta la última jornada pública de `fundingRate`, acotada desde 2026. Se conservan respuestas solapadas. Conciliar por contrato y fundingTime y revisar revisiones y publicaciones tardías. Si falta una tasa aplicable sigue siendo desconocida. La consulta aislada devolvió tres registros por activo. Los pilotos duraron menos que el intervalo de sondeo.

### Equivalencia

El [comparador](../research/benchmark_0190.py) cotejó el hash de la secuencia completa de eventos retenidos tras decodificar, en orden, con la fuente filtrada de manera independiente. Todos los eventos necesarios coinciden. También coincidieron los hashes de todas las filas derivadas en los tres archivos, incluidos huecos, medios, profundidades, cambios, máximos, señal, CVD, volúmenes y OI.

- BTC, 90 cortes · `e337edabd12400f184b127abb1ddc03886508797f8e2252b276f296fc983fc55`.
- ETH, 90 cortes · `e7034845848f628d032dd1e22ac8063c819cc2bfdc0abb524cc11ef026ff6c45`.

La equivalencia corresponde a una misma entrada. Dos sesiones en vivo pueden recibir tráfico distinto. No se evaluó ejecución económica ni se estimó ningún retorno.

## Recursos

MB y GB decimales, mes de 30 días. Proyección lineal de los segmentos y sus metadatos, sin copias, estado local, sistema de archivos ni derivados. La réplica aísla el cambio de formato y muestreo. Los tres pilotos separados incluyen el contador monotónico. Los picos se muestrearon aproximadamente cada segundo con psutil en el proceso de captura, sin panel. CPU como porcentaje de un núcleo lógico, RAM residente en MB.

| Fuente | MB/h | GB/día | GB/mes | GB/90 días | GB/181 días | CPU pico | RAM pico |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.18.0 original | 322,12 | 7,73 | 231,93 | 695,78 | 1.399,30 | 46,6 % | 53,58 |
| Réplica FULL | 204,98 | 4,92 | 147,59 | 442,76 | 890,44 | — | — |
| Réplica RESEARCH | 78,54 | 1,88 | 56,55 | 169,64 | 341,16 | — | — |
| FULL, 60,025480 s | 179,40 | 4,31 | 129,17 | 387,50 | 779,31 | 36,4 % | 54,54 |
| RESEARCH con interrupciones, 60,063672 s | 65,38 | 1,57 | 47,07 | 141,22 | 284,01 | 39,7 % | 55,71 |
| RESEARCH repetido, 60,049209 s | 58,11 | 1,39 | 41,84 | 125,53 | 252,45 | 26,7 % | 52,25 |

Los minutos observados no representan jornadas de alta actividad. Para iniciar un piloto de una hora o más se presupuestan 200.000 bytes/s FULL u 80.000 RESEARCH, márgenes operativos elegidos para estas mediciones. Se comprueban cuota restante y espacio físico tras reserva. No son topes de tráfico. Para 24 h RESEARCH, 6,912 GB de presupuesto, cuota 8 GiB y reserva 4 GiB. Había 45,61 GB libres y el destino estaba vacío. **Hay espacio para ese piloto, insuficiente para la campaña**. Al ritmo de referencia, 181 días requieren unos 341 GB antes de margen y copias. Recalcular con un día completo antes de dimensionar el volumen. El presupuesto conservador de arranque para 181 días consecutivos sería 1.251,07 GB. No se necesita reservarlo para el piloto de un día.

## Reloj y cobertura

El [diagnóstico de Windows](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-tools-and-settings) devolvió servicio W32Time detenido, error 0x80070426. Tres mediciones de time.windows.com mostraron +786,891, +787,908 y +785,831 ms. Son coherentes con un reloj local atrasado. No demuestran por sí solas el origen de la deriva. No se modificó Windows.

Para Binance se estima servidor menos punto medio UTC del GET y se mide el RTT con perf_counter_ns. La medición de 0.18.0 fue +833,8 ms con RTT 448,5 ms. En el último control fueron +878,955, +880,191 y +873,190 ms con RTT 457,807, 463,282 y 447,847 ms. La asimetría, TLS y las colas pueden sesgar el punto medio. No corregir recepciones ni interpretar recepción menos E como latencia de ejecución.

Como precaución operativa se exigen tres mediciones con desfase absoluto ≤ 100 ms, RTT positivo ≤ 500 ms y diferencia entre intervalos UTC y monotónico ≤ 50 ms. Se comprueba cada cinco minutos durante la captura. La marca temporal del derivado caduca a 310 s y falta ante un error. Un salto mayor a 50 ms o una pausa mayor a dos segundos corta el tramo. Un retroceso detiene la sesión. No se rellenan los huecos. Estos controles no cambian los criterios registrados. [Pasos de sincronización](../TECHNICAL_GUIDE.md#reloj-de-windows-y-piloto-de-24-horas-pendiente).

En 0.18.0 BTC tenía 86 cortes con libro. En los 16 sin banda bilateral faltó el lado vendedor. Su borde fijo de 45.018,90 quedó a solo 4,21 pb del medio en el peor corte. El comprador siempre alcanzó al menos 30,20 pb. ETH alcanzó como mínimo 57,98 pb del lado vendedor y 82,12 del comprador. El desplazamiento del medio respecto del alcance inicial explica la diferencia observada sin pérdida de secuencia. Los otros cuatro cortes de BTC y cinco de ETH fueron arranque.

Se mantiene el [enlace de Binance](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly) con hasta 1.000 niveles por lado y renovación a 300 s. Tras tres cortes seguidos con libro y alcance insuficiente, el siguiente delta puede adelantarla si el snapshot tiene al menos 30 s. Se exige nuevo solapamiento y se reinicia la memoria. Esto cuesta cortes y puede empeorar S si se repite. Se verificó sintéticamente. Los pilotos no acreditan una mejora diaria. Nunca se extiende la banda con niveles aislados.

## Pilotos y fallos

Pilotos de 60 s bajo `$HOME/QuantBacktest`, serie `pilot`, cuota de 128 MiB cada uno. Todos terminaron por duración, sin procesos persistentes. Cada par corresponde a BTC y ETH. La columna de cobertura cuenta disponibilidad bilateral a 10 pb, antes de aplicar calidad temporal.

| Directorio y sesión | Bytes de archivo | WebSocket recibidos | Bilateral / 60 | S / 60 | Bytes derivados |
|---|---:|---:|---:|---:|---:|
| Live-0190-FULL · `1d94cbf4cc2340ebac61e2f7276c0409` | 2.991.274 | 124.291 | 56 / 55 | 52 / 51 | 14.840 |
| Live-0190-RESEARCH · `64eb1e8024054d0c8e7f3badaf7109ab` | 1.090.822 | 130.626 | 57 / 46 | 53 / 38 | 13.760 |
| Live-0190-retest-RESEARCH · `6488f061d9a948d0b222836c1a639ab6` | 969.377 | 107.655 | 56 / 55 | 52 / 51 | 14.190 |

En la primera sesión RESEARCH, dos pares de deltas ETH con pu/u válidos compartieron µs UTC. El motor rechazó el segundo y el recopilador recuperó el enlace dos veces. La primera exportación dejó un derivado parcial. Se preservó y se generó otra salida con sufijo `-replay`. El adaptador ahora admite el empate tras validar la secuencia, respetando el orden físico y el corte inclusivo. La lectura corregida confirmó la cadena y mantuvo ambas interrupciones. En la repetición no hubo interrupciones. Cero cortes con reloj apto en los tres pilotos.

Se simularon caída y reconexión WebSocket, pérdida pu/u, nueva ancla, reinicio, pausa, retroceso, salto, agotamiento de cuota, reserva, escritura parcial y cierre abrupto de un proceso hijo tras escribir un bloque. Se preservaron los originales. Se detectaron archivos alterados, segmentos intermedios y contratos faltantes. La sesión nueva puede revisarse de forma independiente. No se agotó físicamente el disco ni se probó una caída real del proveedor o de energía.

## Archivos y reproducción

[Recopilador](../research/live.py) · [Archivo](../research/live_store.py) · [Exportador](../research/live_features.py) · [Pruebas nuevas](../tests/test_live_0190.py).

Cada hora UTC y contrato tiene segmento, identificador de sesión y manifiesto con SHA-256, recuentos, extremos, perfil y hash del segmento anterior. Se preservan los gzip antiguos. Una parada abrupta puede perder el bloque en memoria y dejar `.part`. El verificador rechaza incompletos. No se reparan ni borran automáticamente. Ningún hash local prueba que el proveedor emitió todos los mensajes. Perder una sesión completa sin inventario externo exige revisar el calendario y las copias.

Los derivados externos en `Features-0190` se leen con `zstandard.open(path, "rt", encoding="utf8")`, una fila JSON por segundo, ordenada por símbolo y recepción. `cut_us` y `source_us` están en UTC. `synchronized` indica libro utilizable y `bilateral` alcance a 10 pb. `clock_ok` describe el control horario. Ninguna bandera aislada habilita inferencia. `depth` contiene pares bid/ask a 5, 10 y 25 pb. `obi`, `signal`, `change`, `ratio`, `peaks`, `spread_bp` y `mid` proceden del motor histórico. `buy` y `sell` son volúmenes agresivos en activo base. `cvd` acumula la diferencia desde el inicio del tramo de flujo y reinicia al perder continuidad. `oi` caduca a 90 s. Los faltantes quedan nulos. La exportación usa números de visualización y omite niveles individuales. Conservar siempre los originales.

Para repetir la comparación en el equipo que conserva los dos originales de referencia, desde la raíz del clon con Python 3.11, zstandard 0.26.0 y PyArrow 26.0.1, ejecutar lo siguiente. Cada réplica crea otro directorio fuera de Git y OneDrive.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -e '.[test,benchmark]'
& $py -m research.benchmark_0190
& $py -m pytest
```

Pasaron **475 pruebas**, las 453 originales y 22 nuevas. Se releyeron y compararon las 360 filas exportadas con sus originales. No se publican series ni visores con datos. Próximo paso condicionado a sincronización, presupuesto y autorización expresa para 24 h. Sin ampliar el universo ni tocar 2025.
