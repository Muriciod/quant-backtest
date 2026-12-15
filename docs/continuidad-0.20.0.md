# Continuidad y cobertura · 0.20.0

## Primera captura breve

Sesión técnica `3630ff25507c43a78f1603c885d32750`, Binance USDⓈ-M, perfil RESEARCH. Duró 60,029743 s de reloj monotónico. Los 60 cortes previstos por contrato comienzan el 15/12/2026 a las 16:06:59 UTC. La prueba originó una conexión pública y una de mercado por contrato, sin reconexiones, resincronizaciones posteriores ni saltos de ID aggTrade observados. Se probó la recuperación con una desconexión simulada y un nuevo enlace en la suite.

| Canal | BTC recibido / retenido | ETH recibido / retenido |
| --- | ---: | ---: |
| bookTicker | 70.861 / 59 | 52.451 / 59 |
| Deltas L2 | 571 / 571 | 570 / 570 |
| aggTrade | 3.156 / 3.156 | 1.512 / 1.512 |
| Mark Price | 58 / 58 | 58 / 58 |
| Snapshots REST | 1 / 1 | 1 / 1 |
| Open interest REST | 1 / 1 | 1 / 1 |
| Financiación efectiva REST | 0 / 0 | 0 / 0 |

La sesión duró menos que el intervalo de financiación. RESEARCH retiene una punta nativa por segundo y contrato con actividad. El archivo preservó todos los deltas y snapshots recibidos. Se confirmaron los dos cierres, la cadena U/u/pu, el orden de ambos relojes, los recuentos, dos manifiestos y sus hashes. Los dos replays canónicos y la réplica en otro directorio coincidieron.

| Cortes y spread | BTCUSDT | ETHUSDT |
| --- | ---: | ---: |
| Bilateral 5 pb / 60 | 56 | 56 |
| Bilateral 10 pb / 60 | 56 | 56 |
| Bilateral 25 pb / 60 | 33 | 56 |
| Cinco OBI consecutivos / 60 | 52 | 52 |
| Aprobados por reloj / 60 | 0 | 0 |
| Válidos / inválidos / ausentes | 0 / 60 / 0 | 0 / 60 / 0 |
| Spread mediano / p95, pb sobre cortes con libro | 0,02220 / 0,02221 | 0,07222 / 0,07227 |

El hueco inicial de libro duró cuatro cortes por activo. El hueco de validez temporal cubrió todos los cortes. Los 56 cortes bilaterales a 10 pb equivalen al 93,33 % de este minuto y la validez combinada fue 0 %. La regla registrada exige ≥95 % de segundos válidos en cada día UTC completo y activo.

El pico del proceso fue 38,1 % de un núcleo y 49,79 MiB de RAM residente. Se archivaron 1.148.520 bytes en la hora UTC 16:00, equivalentes a 65,69 MiB/h y 1,54 GiB/día por proyección lineal del minuto. Los picos de tasa promedio por bloque fueron 1.380 y 1.114 bookTicker/s y 68,9 y 36,3 aggTrade/s en BTC y ETH, respectivamente. Los promedios de bloques de alrededor de diez segundos pueden ocultar ráfagas más cortas.

![Cobertura bilateral, segundos válidos, CPU, RAM y archivo](disponibilidad-recursos-0.20.0.svg)

| Contrato | SHA-256 del segmento | SHA-256 de cortes |
| --- | --- | --- |
| BTCUSDT | `8ffec76df6a0c458d4a070d4860c2139be7e0d54cef4397301091c170bc6bf5b` | `0a01a79f82c7c9ce31427a35eea6ba41dbf8520cb6ca4bc35b652d8323644ae8` |
| ETHUSDT | `ebf8d5ed3cbbe01c882e50a3aac266eab7405a56955089a1a692d6180355ca7b` | `2d2ab0520445508268ed5aa13ba9d9fe41d73f65d7ba9992e4ef891a05ada58e` |

Originales en `$HOME/QuantBacktest/Market-Data-0200/brief/pilot`. El informe y el inventario completo se conservan bajo `audits/<sesión>-replica` en la misma base externa, con hashes de los metadatos. El conjunto publicado se limita a métricas, un gráfico agregado y hashes.

## Segunda captura breve tras sincronizar

Sesión `a0b027d90e8047e7bf6b116c39035ae6`, 60,083952 s, primer corte a las 16:19:14 UTC. Cero errores de secuencia, reconexiones, finales faltantes o huecos de aggTrade. BTC renovó su snapshot una vez por pérdida de alcance y retomó la cadena con el nuevo enlace. Los huecos de libro fueron de 10 y 1 s en BTC y cuatro al inicio de ETH.

| Canal o medida | BTCUSDT | ETHUSDT |
| --- | ---: | ---: |
| bookTicker recibidos / retenidos | 86.507 / 59 | 67.546 / 59 |
| Deltas L2 recibidos y retenidos | 571 | 572 |
| aggTrade recibidos y retenidos | 3.614 | 2.261 |
| Mark Price recibidos y retenidos | 59 | 59 |
| Snapshots / open interest / respuestas de financiación | 2 / 1 / 0 | 1 / 1 / 0 |
| Bilateral 5 / 10 / 25 pb | 48 / 40 / 21 | 56 / 56 / 56 |
| Reloj apto | 58 / 60 | 58 / 60 |
| Válidos / inválidos / ausentes | 32 / 28 / 0 | 52 / 8 / 0 |
| Spread mediano / p95, pb | 0,02217 / 0,02221 | 0,07202 / 0,07213 |
| Máximo por bloque · bookTicker/s | 1.863 | 1.505 |
| Máximo por bloque · aggTrade/s | 106,0 | 59,3 |

CPU pico 33,3 % de un núcleo, RAM residente pico 55,16 MiB y 1.387.901 bytes archivados en la hora UTC 16:00, equivalentes a 79,31 MiB/h por proyección lineal. Las dos reconstrucciones coincidieron. El preflight aprobó el reloj y la integridad de esta sesión. El alcance a 10 pb de BTC y los cortes de arranque y resincronización merecen atención durante el día completo. El criterio diario registrado se mantiene en 82.080 segundos válidos por contrato.

![Disponibilidad y recursos después de sincronizar](disponibilidad-recursos-postsync-0.20.0.svg)

| Contrato | SHA-256 del segmento | SHA-256 de cortes |
| --- | --- | --- |
| BTCUSDT | `fb049bc2940a30f3b92412c6d86e552dbf166f07e71a35dba3818d3199fd6c94` | `7a064d7e2b269107035cd542ed024a4f15c5f78054e063bf854a8c2dca2405da` |
| ETHUSDT | `f5e9b4e8e049a03edafa53a1f12204864580b7277a379ce49164cdb776149e16` | `8666d329aa8ee28ebbec82df6d8b71d752040a4f8f7125dc964c75b8e2c5ff28` |
