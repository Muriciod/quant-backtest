# Calidad temporal · 0.20.0

**Diagnóstico del 15/12/2026.** Windows Time empezó detenido en modo manual. Con autorización, se inició W32Time y se ejecutó `w32tm /resync /rediscover` con elevación. Windows informó sincronización correcta a las 13:05:48 local (UTC−03), origen `time.windows.com,0x9`, estrato 5 y sondeo de 1.024 s. Los eventos 35 y 37 corroboraron el origen y la recepción NTP. El desfase persistió durante esta primera intervención.

| Referencia · 3 muestras por intervalo | Desfase antes, ms | Desfase después, ms | RTT después, ms |
| --- | ---: | ---: | ---: |
| `time.windows.com` | +824,55 a +831,59 | +834,58 a +839,38 | 166,34 a 176,18 |
| `time.cloudflare.com` | +819,33 a +822,10 | +829,57 a +830,46 | 12,16 a 13,08 |
| Binance USDⓈ-M `/fapi/v1/time` | +918,54 a +938,21 | +900,79 a +962,59 | 421,42 a 568,00 |

Las muestras posteriores corresponden al preflight integrado de las 16:10 UTC. Las referencias NTP concuerdan en que el reloj del equipo seguía atrasado. Tres minutos después, el estado detallado de W32Time mostraba un desfase de fase de 828,81 ms y estado en espera. La configuración observada tiene `MaxAllowedPhaseOffset=1` s. Microsoft documenta una corrección gradual bajo el umbral, compatible con la persistencia observada. [Microsoft Learn](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-tools-and-settings#configure-a-computer-clock-reset).

| Muestra de Binance a las 16:10 UTC | Desfase, ms | RTT, ms | Intervalo UTC menos monotónico, µs |
| --- | ---: | ---: | ---: |
| 1 | +962,593 | 567,996 | −242 |
| 2 | +900,787 | 421,416 | −286 |
| 3 | +914,655 | 463,576 | −175 |
| Durante la captura breve | +941,381 | 557,158 | −630 |

La repetición de las 16:16 UTC registró +929,608, +926,714 y +919,539 ms, con RTT de 473,100, 461,511 y 453,783 ms. En esa repetición las tres solicitudes aprobaron RTT y concordancia de intervalos. El desfase falló en las tres y mantuvo cerrado el preflight.

Se usan tres muestras con desfase absoluto ≤100 ms, RTT positivo ≤500 ms y discrepancia entre intervalos UTC y monotónico ≤50 ms. Cada cinco minutos el recopilador renueva la comprobación. El reloj del derivado caduca a 310 s. Los saltos >50 ms o pausas >2 s cortan el tramo y un retroceso detiene la sesión. [Criterios 0.19.0](informe-0.19.0.md#reloj-y-cobertura).

El desfase de Binance es la hora del servidor menos el punto medio UTC de un GET HTTPS. El RTT usa el contador monotónico e incluye la solicitud completa. TLS, colas y asimetría pueden mover la estimación. Entre registros retenidos, la máxima diferencia entre intervalos UTC y monotónico fue 1.478 µs en BTC y 1.469 µs en ETH. El contador observado usa `QueryPerformanceCounter`, con resolución declarada de 100 ns. La comprobación de un minuto verifica el orden y detecta saltos en esa ventana. Todos los timestamps de recepción quedaron tal como se registraron. [API pública de Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Check-Server-Time).

## Corrección temporal autorizada

Con autorización adicional se bajó temporalmente `MaxAllowedPhaseOffset` de 1 s a 0 para que W32Time aplicara la corrección desde su fuente NTP. Se restauró y verificó el valor original de 1 s. Windows informó inicialmente estrato 0 tras recargar la configuración. Una resincronización normal posterior devolvió estrato 5, indicador de salto 0, error 0 y fase de +4,13 ms a las 16:18:51 UTC. El preflight verifica indicador y estrato además del origen y las referencias.

| Referencia tras el ajuste | Desfase, ms | RTT, ms |
| --- | ---: | ---: |
| `time.windows.com` | +2,54 a +12,59 | 175,07 a 197,99 |
| `time.cloudflare.com` | −3,77 a −2,90 | 13,12 a 14,02 |
| Binance USDⓈ-M | +73,80 a +92,45 | 445,40 a 488,46 |

Los tres GET de Binance de las 16:18 UTC aprobaron. Su máxima discrepancia entre intervalos fue 164 µs.

El preflight integrado de las 16:20 UTC aprobó. Binance devolvió +94,708, +76,598 y +89,065 ms, con RTT de 489,441, 444,759 y 474,502 ms, y máxima discrepancia de 885 µs. Las referencias NTP quedaron entre −1,66 y +5,90 ms. La captura breve posterior a la corrección registró +73,204 ms frente a Binance, 432,942 ms de RTT y 58 de 60 cortes con reloj apto por activo. Los dos cortes iniciales precedieron al primer control aceptado.

## Comprobación del arranque autorizado

A las 16:24 UTC, Windows Time siguió sincronizado y ambas referencias NTP quedaron entre +2,02 y +13,06 ms. Pasaron almacenamiento, suspensión, destino e integridad de la prueba breve. La primera solicitud a Binance superó los dos límites y el proceso terminó antes de crear una sesión.

| Solicitud | Desfase, ms | RTT, ms | Intervalo UTC menos monotónico, µs | Resultado |
| --- | ---: | ---: | ---: | --- |
| 1 | +116,625 | 523,830 | −241 | Fuera de tolerancia |
| 2 | +78,569 | 438,017 | −450 | Apta |
| 3 | +70,523 | 425,355 | −808 | Apta |

El desfase observado de NTP y la divergencia entre los intervalos UTC y monotónico siguieron dentro de tolerancia. El GET de Binance mide la ruta HTTPS completa y su estimación por punto medio depende de la simetría de esa ruta. La coincidencia del mayor RTT y el mayor desfase es compatible con esa limitación. La regla sigue exigiendo las tres muestras aptas. Se preservó el log de arranque fuera de Git, SHA-256 `d1bc886b2ae7ef689ac711c7a152579dc175cabdfbca7f2b42386894f60378fe`.
