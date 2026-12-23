# Reglas de investigación de ASD-06

La biblioteca contiene hipótesis exploratorias editables. Los parámetros iniciales son decisiones de investigación. Para interpretar cualquier evaluación rigen las particiones, el presupuesto y las condiciones de rechazo del [protocolo](protocolo-asd-06.md). VWAP ANASHEI V.2 queda como ficha privada pendiente, fuera de las reglas ejecutables.

## De una idea a una regla

El [esquema v1](../quant_terminal/discovery/lab/strategy.schema.json) declara todos los campos permitidos. `templates.library()` devuelve catorce fichas completas nuevas. `templates.make(nombre_o_id, modalidad, minutos)` adapta una ficha o indica la incompatibilidad. Para JSON externo usá `rules.loads(texto)`, que rechaza claves repetidas y entradas de más de 65.536 caracteres o bytes. `rules.validate(regla)` revisa tipos, rangos, referencias, temporalidades, profundidad y unidades, y devuelve una copia independiente. Las propuestas humanas, locales y de Codex siguen el mismo camino.

Cada lado (`long`, `short`) tiene un gatillo obligatorio (`trigger`). Los otros cuatro bloques admiten `null`. Una entrada requiere gatillo, contexto (`setup`) y confirmación (`confirm`), sin abstención (`abstain`) ni invalidación (`invalidation`). Una invalidación también ordena salir y cancela esperas de esa dirección. Una abstención solo veta la entrada. Las señales opuestas simultáneas se anulan. Una referencia aún no disponible conserva su estado desconocido incluso bajo negación. Una entrada exige una decisión afirmativa.

Ejemplo de bloque de confirmación para 15 min con 240 en la lista `context`

```json
{
  "op": "and",
  "args": [
    {"op": "gt", "left": "close@240", "right": "ema:20@240"},
    {"op": "gt", "left": "relative:20", "right": 1.2}
  ]
}
```

Cada indicador se declara donde se usa, con su período en velas nativas tras `:` cuando corresponde y un contexto superior en minutos tras `@`. Sin sufijo se usa la vela principal. Solo se admiten contextos superiores declarados y divisibles por el paso. Las constantes de comparación toman la unidad del indicador de la izquierda. No se admiten expresiones libres, referencias a otros bloques, ciclos, campos adicionales ni árboles de más de ocho niveles o 96 nodos entre ambos lados.

| Operación | Campos y significado |
|---|---|
| `gt`, `ge`, `lt`, `le`, `eq`, `ne` | `left` es un indicador y `right` una constante o un indicador compatible. |
| `cross_up`, `cross_down` | La diferencia pasa de no positiva a positiva o de no negativa a negativa. Se excluye el reinicio diario o semanal del VWAP. |
| `and`, `or`, `not` | `args` reúne de 2 a 8 condiciones. La negación recibe un único `arg`. |
| `consecutive`, `within` | `arg` se cumple en todas o en alguna de las últimas `bars` velas principales, incluida la actual. |
| `sequence` | `first` se cumplió entre una y `bars` velas antes de `then`. La segunda condición puede volver a cumplirse mientras esté vigente la primera. |
| `retest` | `level` es un precio. El cierre rompe el nivel en dirección `side` y lo congela. Solo cuenta el primer toque posterior, dentro de `bars` velas, si el cierre sostiene la ruptura. Una ruptura nueva reemplaza a la anterior. |
| `window` | Hora de cierre entre `start` incluido y `end` excluido, en formato HH:MM. Se admite cruce de medianoche. `zone` acepta UTC o America/New_York con el horario de verano de cada fecha. |

Los plazos de los operadores van de 1 a 500 velas. `rules.fingerprint` omite identidad, textos, versión, autoría, la rama deshabilitada y la lista de contextos, pues las referencias ya llevan su temporalidad. El stop estructural excluye `atr_mult` de la huella y el objetivo estructural excluye `reward`. Ordena activos y argumentos conmutativos, y unifica constantes enteras equivalentes. La huella identifica reglas normalizadas. La coincidencia efectiva de señales se mide aparte.

## Disponibilidad y cálculo

`rules.signals(regla, frame)` recibe un único activo, índice de aperturas UTC sobre la cuadrícula del paso, operaciones, volumen base, importe negociado, volumen comprador agresivo, número de operaciones y OHLC de marca. Rechaza huecos, duplicados, relojes desde 2025, precios no positivos, rangos incoherentes, ausencias y volúmenes incompatibles. Al comprobar el importe frente al volumen por los extremos se conserva la tolerancia de 0,01 USDT de ASD-05. El coordinador separa los segmentos y aplica calendario, calentamiento y purga. Para varias variantes sobre los mismos datos, pasá un `indicators.Panel(frame, step)` por activo y segmento. Su caché se descarta con el panel.

Las velas superiores se agrupan en UTC exclusivamente con bloques completos desde la apertura de cada intervalo. Un cierre horario de las 11:00 aparece por primera vez al cerrar la vela de 15 min abierta a las 10:45. El valor puede usarse hasta el siguiente cierre superior. Una ventana de diez velas en un árbol de 15 min cuenta 150 minutos aunque consulte datos horarios.

Se reutilizan la EMA y la [estructura confirmada de ASD-05](../quant_terminal/discovery/multi/features.py). Los períodos editables son enteros de 2 a 250 velas. Los nombres y unidades están disponibles en `indicators.UNITS` y los períodos sugeridos en `indicators.PERIODS`.

| Familias | Convención |
|---|---|
| `ema`, `sma`, `slope`, `macd`, `histogram` | EMA recursiva desde el primer cierre, publicada al completar el período. Pendiente de SMA como cambio fraccionario de una vela. MACD de EMA12 menos EMA26, histograma respecto de EMA9 del MACD. |
| `roc`, `rsi`, `adx` | Cambio fraccionario de precio. RSI de sumas móviles simples entre 0 y 100, neutro en 50 sin variación. ADX de movimientos direccionales y rango verdadero con suavizado exponencial de factor 1/n desde la primera observación. |
| `atr`, `std`, `lower`, `upper`, `width`, `vol_pct` | ATR simple, primer rango igual a máximo menos mínimo. Desviación poblacional de cierres. Bandas de SMA más y menos dos desviaciones y ancho dividido por SMA. Rango percentil móvil de ATR14 sobre cierre, con empates promediados. |
| `vwap_day`, `vwap_week`, `vwap_anchor`, `vwap_z` | Importe acumulado dividido por volumen base acumulado desde medianoche UTC, lunes UTC o última ruptura estructural, incluida la vela del evento. La sesión debe observarse desde el comienzo. Desviación del cierre al VWAP diario en unidades de desviación de cierres. |
| `volume`, `buy`, `quote`, `count`, `relative`, `count_relative` | Volumen base, fracción comprada expresada en unidades base, importe y operaciones observados. Importe o recuento actual dividido por la media de las n velas anteriores. |
| `obv`, `delta`, `cvd`, `flow` | OBV acumulado según variación del cierre. Delta de dos veces el volumen comprador agresivo menos el volumen total. CVD acumulado desde el inicio del segmento. Flujo relativo igual a delta sobre volumen. |
| `support`, `resistance`, `hh`, `hl`, `lh`, `ll` | Últimos pivotes estrictos con dos velas a cada lado, publicados al completar las dos derechas. Cambios del último extremo confirmado. `support_gap` y `resistance_gap` miden distancias absolutas desde mínimo y máximo en ATR14. |
| `donchian_high`, `donchian_low`, `opening_high`, `opening_low` | Extremos de las n velas previas o del rango inicial completo de 09:30 a 10:00 de Nueva York, todos los días. |
| `bos`, `choch`, `sweep`, `equal_high`, `equal_low` | Cruce al cierre del pivote anterior, ruptura opuesta a la última, incursión más allá del pivote y recuperación, o pivotes a no más de 5 pb. Las comparaciones entre extremos quedan sin determinar hasta el segundo pivote confirmado del mismo tipo. `premium` y `discount` sitúan el cierre respecto del punto medio entre pivotes ordenados. |
| `failed_low`, `failed_high` | La ruptura congela el soporte o la resistencia anterior durante las n velas siguientes. El primer cierre de regreso dentro del rango indica +1 para soporte o −1 para resistencia. Si los n+1 cierres siguen estrictamente fuera, el evento de signo opuesto invalida en el vencimiento. Una ruptura del mismo lado durante la espera no reemplaza el nivel. |
| `fvg`, `block`, `fvg_retest`, `block_retest` | Brecha entre extremos de tres velas de al menos 5 pb con cuerpo intermedio a favor. Para el bloque, ruptura con cuerpo de al menos un ATR14 tras vela contraria, cuyo rango completo define la zona. Primer retorno hasta seis velas después, sin atravesar el extremo opuesto y con cierre favorable fuera de la zona. |

Los eventos firmados usan +1 para avance, −1 para descenso y 0 sin evento. Los indicadores booleanos usan 1 y 0. Las zonas son interpretaciones mecánicas de las velas. No acreditan órdenes pendientes, identidad ni intención de los participantes. Footprint, profundidad, OI, funding y marca quedan fuera de los predictores. Marca y funding pertenecen a la contabilidad.

El régimen se publica separado de las condiciones. A cada apertura se asignan los últimos 21 cierres diarios completos anteriores al día UTC. La variación de extremo a extremo define `up` por encima de +10 %, `down` por debajo de −10 %, `flat` entre −5 % y +5 % inclusive, y `transition` en el resto. La desviación muestral de los 20 cambios fraccionarios, multiplicada por la raíz de 365, determina `high` desde 70 %, `low` por debajo de 35 % o `normal`. Sin historial suficiente ambos ejes indican `unknown`. El coordinador compara con y sin filtro.

## Biblioteca inicial

Salvo Swing Trend Following, las fichas parten de 15 min y 4 h de permanencia máxima. Todas admiten ambos lados en los cinco contratos, riesgo de 10 pb, dos velas de espera tras el cierre y abstención si el volumen es cero. Por defecto usan stop de 1,5 ATR14 y objetivo de 2R. La clave `entry` vale `next_open` y corresponde al intento en i+2, primera apertura estrictamente posterior al cierre de i. El motor de cuenta aplica esas políticas, salidas parciales, vencimiento e invalidaciones.

| Plantilla | Decisiones iniciales |
|---|---|
| VWAP Trend Pullback | Tendencia EMA20 de 4 h, retroceso a EMA8 horaria en seis velas, cruce del VWAP diario con RSI14 favorable respecto de 50 o importe relativo superior a 1,2. |
| Liquidity Sweep Reversal | Tras el barrido, ruptura favorable en hasta seis velas con cuerpo a favor. Stop estructural. |
| ICT Silver Bullet | Tras barrido, brecha favorable dentro de seis velas y cuerpo a favor. El cierre de confirmación cae en 03–04, 10–11 o 14–15 de Nueva York. Es una interpretación mecánica. |
| Order Block + Market Structure | Primer retorno confirmado al bloque vigente, máximo seis velas, y cuerpo favorable. |
| Opening Range Breakout | Cruce del rango inicial entre 10 y 16 de Nueva York con importe relativo superior a 1,2. Para exigir retesteo sustituí el gatillo por `retest` con el extremo, lado y plazo elegidos. |
| VWAP Mean Reversion | ADX14 menor que 25, desvío superior a una desviación y recuperación de RSI14 en cuatro velas, umbrales 35 y 65. Salida al alcanzar el VWAP. |
| Donchian + ATR | Superar el canal de 20 velas con percentil de volatilidad de 50 velas desde 30. Stop móvil y salida por EMA20. |
| Swing Trend Following | EMA20 diaria, mínimo ascendente o máximo descendente de 4 h en las últimas 24 velas, recuperación de EMA8 horaria en hasta seis velas y RSI14 favorable. Máximo 72 h, mitad a 1R, traslado al punto de equilibrio y stop móvil. |
| Compression Breakout | En las últimas cinco velas, ancho relativo inferior a 3 % y percentil menor que 30. Cruce de banda con percentil desde 30 e importe relativo superior a 1,2. |
| Multi-Timeframe Momentum | ROC6 superior favorable, ROC6 inferior persistente tres velas e histograma alineado. Cerrar si se pierde el impulso inferior. |
| Failed Breakout | Recuperar el nivel original con cuerpo favorable en hasta cuatro velas tras la ruptura contraria. Invalidar tras cinco cierres fuera de ese nivel, incluido el de ruptura. |
| Flow + Activity | Flujo favorable superior a 12 % en magnitud, importe relativo superior a 1,2 y recuento relativo superior a uno. |
| Support and Resistance Reaction | Extremo a no más de 0,35 ATR14 del pivote, cuerpo y cierre a favor, stop y objetivo estructurales. |
| Trend Continuation After Consolidation | EMA8 y EMA21 alineadas, pendiente SMA20 favorable, ancho menor que 4 % con percentil inferior a 30 y ruptura del canal de 10 velas dentro de seis velas. |

Escalping admite 1, 5 y 15 min hasta 30 min. Su ejecución es aproximada y requiere granularidad suficiente. Día admite 15 min, 1 h y 4 h hasta 24 h. Swing admite 1 h, 4 h y 1 día entre uno y siete días, sin cierre diario forzado. Al adaptar una plantilla se proponen 30 min, 4 h o 72 h respectivamente. Los contextos se toman de los intervalos superiores siguientes. Silver Bullet y Opening Range requieren 15 min o menos. Swing Trend Following exige Swing de 1 h. VWAP Trend Pullback, VWAP Mean Reversion y Multi-Timeframe Momentum no admiten paso diario. Position Trading queda pendiente.
