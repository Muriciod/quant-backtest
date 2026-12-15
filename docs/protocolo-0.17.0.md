# L2I-01 · Desequilibrio persistente de liquidez

Registro previo al preflight de 0.17.0. Única hipótesis direccional. Una mayor profundidad compradora relativa persistente anticipa una subida del punto medio. No reabrir OFA-01 ni FPR-01. Excluir 2025 por completo.

## Piloto y condición de parada

Binance USDⓈ-M, BTCUSDT y ETHUSDT. Primeros diez minutos UTC del 1 de junio de 2024, fuera del trimestre de FPR-01. Obtener prefijos acotados de CSV gzip de Tardis sin clave. Admitir menor cobertura, informar cortes, no reemplazar la fecha. Examinar disponibilidad y costo de NEARUSDT, AVAXUSDT y LINKUSDT después del piloto. No ampliar la descarga para obtener significación.

Antes de calcular cualquier retorno exigir al menos 90 días UTC completos comunes distribuidos en ≥ 6 meses, con ≥ 95 % de segundos válidos en cada activo y día, y representación de todos los días de semana y de las tres partes del mes (1–10, 11–20 y resto). Requerir además un registro del calendario y potencia ≥ 80 % por simulación previa con dependencia para el efecto económico objetivo de 2 pb netos. Sin ello **solo piloto técnico**, sin etiquetas futuras, correlaciones con retornos, simulación económica ni decisión de eficacia. Los primeros de mes gratuitos por sí solos nunca habilitan esa fase.

## Medición congelada

- En cada segundo UTC cerrado usar el último lote completo por recepción local hasta el corte inclusive, en orden de archivo. No anticipar usando el reloj del exchange. Descartar tramos sin snapshot, con libro vacío, bloqueado o cruzado. Más de 2 s sin actualización invalida la continuidad hasta nuevo snapshot. Reiniciar toda memoria al cambiar de tramo. No interpolar.
- m = (mejor bid + mejor ask) / 2. B y A son sumas de cantidad base pendiente a distancia ≤ 10 pb de m por lado. OBI = (B − A)/(B + A). Si el denominador es cero o la banda rebasa el alcance conocido del snapshot, falta la medida. **S** es la media simple de OBI de los cinco segundos consecutivos hasta t inclusive. Única señal, sin filtro de magnitud.
- Descriptivos sin selección de parámetros. Profundidades a 5, 10 y 25 pb, cambio a un segundo de B y A, B/A si A > 0, spread en pb de m. Concentración por lado = nivel de mayor cantidad dentro de 10 pb, desempate por cercanía a m. Distancia absoluta en pb y racha de segundos consecutivos como máximo del mismo lado al mismo precio. Resaltar desde cinco observaciones. No identifica órdenes individuales.
- En una futura muestra habilitada, cortes cada minuto UTC, horizonte fijo 60 s dentro del mismo día y tramo. Y = 10 000 × (m[t+60]/m[t] − 1). Medida primaria = media de S × Y dividida por media de |S| por activo, promedio equiponderado entre activos. Comparar contra cero y contra OBI instantáneo con idéntica normalización sobre cortes comunes. Sin exposición, sin estimación. Sin invertir el signo.
- Incertidumbre por bloques móviles de siete días contiguos, sin atravesar huecos, índices conjuntos BTC/ETH, 10 000 réplicas, semilla 1701. Exigir límites percentiles inferiores unilaterales del 95 % positivos para la medida y su diferencia con ambos controles, y efecto positivo en cada activo. Sin bloques suficientes o potencia, resultado inconcluso.

## Economía condicional

Solo ante evidencia preliminar, tamaño teórico de 1 000 USDT × |S|, dirección por signo. Valorar ambas patas al primer libro válido recibido desde 250 ms después del corte respectivo y dentro del segundo siguiente, con spread efectivo al consumir el lado contrario, VWAP de niveles visibles para el tamaño, 5 pb de comisión y 1 pb de deslizamiento adicional por pata. Incluir financiación efectiva cuando corresponda. Estrés a 500 ms y 2 pb adicionales de deslizamiento por pata en lugar de 1. No imputar fills por contacto, ni extrapolar más allá de la profundidad. Informar faltantes y no aprobar si hay ejecuciones sin valorar, financiación desconocida o impacto material sin acotar. Exigir neto base ≥ 2 pb y límite inferior positivo en base y estrés por activo. Solo habilitaría validación independiente.

Las fechas gratuitas pueden concentrar rebalanceos y efectos de calendario. La elección de contratos supervivientes, autocorrelación, shocks comunes y falta de secuencias nativas limitan toda extrapolación. No ajustar ventanas, activos ni costos según resultados.
