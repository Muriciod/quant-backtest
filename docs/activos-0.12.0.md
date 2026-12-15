# BTC, ETH, NEAR, AVAX y LINK · Perpetuos USDT

**NEAR fue el único de los cinco excluido por liquidez después del calentamiento.** Quedó fuera 30 días. BTC, ETH y LINK ya cumplían las condiciones cuando el universo alcanzó 20 contratos el 14 de julio de 2020. AVAX se incorporó al ranking el 13 de octubre y NEAR el 4 de noviembre del mismo año.

[Estudio CSM-01](informe-0.12.0.md) · [Ficha anual en CSV](../results/momentum-0.12.0/priority.csv) · [Historial de contratos](../results/momentum-0.12.0/contracts.csv) · [Aportes económicos](../results/momentum-0.12.0/attribution.csv)

## Qué fecha se verificó

Los horarios son UTC. La primera vela de un minuto con operaciones puede diferir de la fecha del anuncio, de la apertura pública o del primer cargo de funding. La fecha de elegibilidad se calcula sobre los datos que ya habían cerrado. La columna final exige además 20 elegibles simultáneos.

| Perpetuo | Primera vela de 1 min | Primer registro de funding | Primera elegibilidad | Primer ranking |
|---|---|---|---|---|
| BTCUSDT | 08 sep 2019 17:57 | 10 sep 2019 08:00 | 28 sep 2019 | 14 jul 2020 |
| ETHUSDT | 27 nov 2019 07:45 | 27 nov 2019 08:00 | 17 dic 2019 | 14 jul 2020 |
| NEARUSDT | 15 oct 2020 08:00 | 14 oct 2020 16:00 | 4 nov 2020 | 4 nov 2020 |
| AVAXUSDT | 23 sep 2020 07:00 | 22 sep 2020 16:00 | 13 oct 2020 | 13 oct 2020 |
| LINKUSDT | 17 ene 2020 08:00 | 17 ene 2020 08:00 | 6 feb 2020 | 14 jul 2020 |

En los cinco casos hay una fila con volumen y transacciones por cada fecha UTC desde la primera observación hasta el 31 de diciembre de 2024, sin baja observada ni reparaciones de volumen. La vela de alta puede cubrir solo parte del día. Los registros de funding anteriores a la negociación no dan acceso al ranking. Los [originales de un minuto y su manifiesto](../market-data/raw/um-0120/vision/) permiten comprobar la primera observación.

## Liquidez y cobertura

Volúmenes diarios en **millones de USDT negociados** durante toda la historia de cada símbolo. P10 es el percentil 10. El filtro usa la mediana móvil de los 20 días cerrados anteriores, con al menos 10 millones, y el último día con al menos 5 millones. Los estadísticos de toda la historia se calculan después de la selección.

| Activo | Días negociados | P10 | Mediana | Registros de funding | Elegible | En ranking |
|---|---:|---:|---:|---:|---:|---:|
| BTC | 1.942 | 1.488,4 | 11.070,6 | 5.819 | 1.921 | 1.626 |
| ETH | 1.862 | 360,3 | 5.497,5 | 5.585 | 1.841 | 1.626 |
| NEAR | 1.539 | 24,4 | 146,2 | 4.618 | 1.488 | 1.488 |
| AVAX | 1.561 | 51,2 | 246,1 | 4.684 | 1.540 | 1.540 |
| LINK | 1.811 | 96,4 | 264,3 | 5.432 | 1.790 | 1.626 |

Cada serie necesita 20 cierres. Las dos últimas velas del archivo ya no pueden originar una **nueva** decisión al día siguiente con otras 24 h disponibles. Las fechas con menos de 20 elegibles cuentan en elegibilidad, pero no generan grupos. Las posiciones solo se calculan para los extremos del [ranking común](../results/momentum-0.12.0/ranking.csv.gz).

## Cinco fichas individuales

Los rendimientos de las fichas son **cambios del precio del contrato** en las 24 h posteriores, en puntos básicos, antes de costos. El retorno del grupo inferior conserva el signo del subyacente. En la cartera se toma el lado corto. Comparar días de un mismo activo mezcla períodos y condiciones de mercado diferentes. La prueba de la hipótesis compara los dos grupos **el mismo día**.

### BTC

La [apertura pública anunciada por Binance](https://www.binance.com/en/support/announcement/detail/360033314152) fue el 13 de septiembre de 2019 a las 04:00 tras la beta. Binance también [sitúa el inicio de operaciones en el 9 de septiembre](https://www.binance.com/en/blog/all/421499824684900979). La [serie de un minuto](../market-data/raw/um-0120/vision/BTCUSDT-first.json) empieza el día 8 a las 17:57. En cualquiera de esas fechas faltaban meses para alcanzar 20 contratos.

BTC ocupó en promedio el percentil 58,4. En sus **406 días fuertes** rindió +27,66 pb de media y en sus **145 días débiles** +0,13 pb. En 2022, los días fuertes promediaron −44,81 pb. Su volumen fue el mayor de los cinco y la participación máxima estimada de un ajuste fue 0,00394 pb del volumen previo. El diagnóstico de mercado usa el perpetuo de BTC, mientras que la compra pasiva usa BTC al contado.

### ETH

Binance [comunicó el inicio de la negociación el 28 de noviembre de 2019](https://www.binance.com/en/blog/all/407077773202501632) y [confirmó el alta el día 29](https://www.binance.com/en/support/announcement/detail/360036964392). La [primera vela disponible](../market-data/raw/um-0120/vision/ETHUSDT-first.json) se remonta al día 27. El mínimo de volumen, de unos 22.656 USDT al comienzo del historial, no impidió superar el filtro una vez reunidos 20 cierres.

El percentil medio fue 58,8. En **344 días fuertes** promedió +52,95 pb, frente a −3,24 pb en **111 días débiles**. En 2023 y 2024 las medias del grupo superior fueron negativas. La correlación diaria con BTC fue 0,797 en las 1.626 fechas comunes. El máximo ajuste representó 0,01495 pb del volumen previo.

### NEAR

El [aviso de lanzamiento](https://www.binance.com/en/support/announcement/detail/73d6baa32ff84af182f7997f7edcad81) indicaba el 15 de octubre de 2020 a las 07:00. La [consulta acotada entre las 07:00 y las 07:59 UTC](https://fapi.binance.com/fapi/v1/klines?symbol=NEARUSDT&interval=1m&startTime=1602745200000&endTime=1602748799999&limit=1) no devolvió velas. La [primera vela con actividad](../market-data/raw/um-0120/vision/NEARUSDT-first.json) corresponde a las 08:00. El funding ya presentaba registros el día anterior.

La mediana diaria fue de apenas 11,29 millones de USDT en 2020. Hubo **27 exclusiones por la mediana móvil y 3 por el último día**, con 25 rechazos en 2020 y 5 en 2021. El percentil medio fue 51,0. En **330 días fuertes** promedió +11,88 pb y en **277 débiles** −2,57 pb. El ajuste máximo, 0,70244 pb del volumen previo, fue el mayor de los cinco.

### AVAX

La [apertura anunciada](https://www.binance.com/en/support/announcement/detail/14040912781f429da8863a97ba1e4e3a) coincide con la [primera vela](../market-data/raw/um-0120/vision/AVAXUSDT-first.json) del 23 de septiembre de 2020 a las 07:00. El primer registro de funding es anterior a esa apertura. La mediana diaria de 2020 fue de 19,14 millones de USDT y el mínimo de toda la historia fue de 12,43 millones.

Su percentil medio fue 51,7. En **298 días fuertes** promedió +84,57 pb, frente a +1,75 pb en **255 días débiles**. La media fuerte pasó de +311,20 pb en 2021 a −103,34 pb en 2022 y fue de −121,48 pb en 2024. El cambio máximo estimado representó 0,27470 pb del volumen previo.

### LINK

La [hora anunciada por Binance](https://www.binance.com/en-IN/support/announcement/detail/360038885371) y la [primera vela disponible](../market-data/raw/um-0120/vision/LINKUSDT-first.json) coinciden el 17 de enero de 2020 a las 08:00. El volumen diario mínimo de 4,52 millones pertenece al calentamiento. Desde que reunió 20 cierres, LINK no tuvo exclusiones por liquidez.

El percentil medio fue 54,0. En **305 días fuertes** promedió −26,00 pb y en **181 días débiles** +57,13 pb. El ajuste máximo representó 0,04664 pb del volumen previo. La diferencia de medias entre ambos grupos tiene signo adverso. El tamaño de cada posición varía con el universo de ese día, de modo que esas medias no permiten reconstruir por sí solas su aporte.

## Aporte a la cartera hipotética

Importes totalizados en USDT sobre el presupuesto diario fijo de la estrategia completa. Incluyen la entrada, los cambios netos y la salida aunque el contrato ya no esté en un extremo. El funding lleva signo y combina cargos con marca y estimaciones. Los últimos dos números de cada fila son los cargos estimados y los cargos totales aplicados cuando había exposición. Los montos se redondean al presentar.

| Activo | Precio | Comisión y deslizamiento | Funding | Neto | Estimados / total |
|---|---:|---:|---:|---:|---:|
| BTC | +243,45 | 25,28 | −2,91 | **+215,25** | 1.164 / 1.653 |
| ETH | +495,35 | 20,66 | −36,14 | **+438,56** | 993 / 1.365 |
| NEAR | −52,46 | 28,26 | −11,45 | **−92,17** | 1.320 / 1.821 |
| AVAX | +315,94 | 24,51 | +1,36 | **+292,80** | 1.191 / 1.659 |
| LINK | +36,42 | 31,72 | +1,68 | **+6,38** | 1.116 / 1.458 |

El [registro por símbolo y fecha](../results/momentum-0.12.0/contributions.csv.gz) permite conciliar estas cifras filtrando `strategy=momentum`. Cada ficha describe un componente de la misma cartera y no mide el rendimiento de una estrategia independiente. El volumen diario tampoco informa qué profundidad había en la apertura. No se ajustaron pesos, desempates ni límites para estos activos.
