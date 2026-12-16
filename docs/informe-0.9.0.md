# Entry Quality & Exit Management · informe 0.9.0

**Decisión · Archivar Higher-Timeframe Trend Continuation (D).** A dos horas las entradas base rindieron menos que los controles históricos equivalentes en BTC y ETH. Con las mismas 528 entradas, salir al invalidarse la estructura sumó apenas 0,0025 R por operación y proteger el beneficio restó 0,0026 R. La expectativa original era −0,139 R. Los resultados favorecen la explicación de baja calidad predictiva de estas entradas, aunque el diseño observacional y las dos salidas probadas no permiten atribuir porcentajes de la pérdida a cada causa.

[Protocolo registrado](protocolo-0.9.0.md) · [Auditoría de entradas](../results/entry-exit-0.9.0/entry_summary.csv) · [Comparación de salidas](../results/entry-exit-0.9.0/comparison.csv)

## Calidad de entrada

Se conciliaron las 1.569 ejecuciones y los 2.144 rechazos intentados en las seis cuentas D de 0.8.0. Las ejecuciones repetidas entre escenarios se cuentan en su cuenta correspondiente. Hay 3.713 intentos y 18.565 filas de horizonte. Cuatro intentos carecían de las ocho horas completas antes del corte, dos ejecutados y dos rechazados. Hubo 3.409 pares en total, 1.441 ejecutados y 1.968 rechazados. Los 300 intentos con ventana completa sin control quedan visibles en el CSV.

Un control comienza en una apertura previa del mismo activo, en el mismo intervalo de 15 minutos del día UTC, con la misma dirección 4H y estructura 1H. Se busca en los 90 días previos, con razón de volatilidad de 0,8 a 1,25 y excluyendo señales D. Se utiliza el más cercano en volatilidad y se consume una vez por cohorte. La volatilidad usa los 16 retornos anteriores a la apertura. En el estudio de entrada se mantiene siempre el horizonte completo, aunque la operación simulada haya salido antes o el horizonte cruce la medianoche. Se usan precios de apertura y del último cierre del intervalo.

### Retornos brutos emparejados con costos base

Promedio en puntos básicos. BTC tiene 222 pares de 242 entradas (91,7 %) y ETH, 267 de 286 (93,4 %). Se usa el mismo par en los cinco horizontes. La diferencia es entrada menos control.

| Horizonte | BTC entrada | BTC control | BTC diferencia | ETH entrada | ETH control | ETH diferencia |
|---|---:|---:|---:|---:|---:|---:|
| 30 min | +2,27 | +0,93 | +1,34 | +1,61 | +0,65 | +0,96 |
| 1 h | +2,98 | +1,35 | +1,63 | −5,45 | +5,45 | −10,91 |
| 2 h | +4,02 | +9,55 | **−5,53** | −8,35 | +8,50 | **−16,85** |
| 4 h | −1,45 | +13,23 | −14,67 | +0,60 | +5,60 | −5,00 |
| 8 h | −5,15 | +19,97 | −25,12 | +9,96 | +11,12 | −1,16 |

A los 30 minutos las diferencias fueron positivas y pequeñas. Los retornos netos medios de esas entradas fueron −29,69 pb en BTC y −30,35 pb en ETH al simular compra y venta a mercado. A dos horas fueron −27,94 pb y −40,28 pb. A ocho horas, ambos activos también tuvieron retorno medio neto negativo. El retorno bruto sin emparejar a dos horas fue +6,90 pb en BTC y −7,12 pb en ETH.

El resultado primario falló en ambos activos. Tampoco se cumplió el criterio de horizontes vecinos. En los cuatro semestres, la diferencia a 2h agrupada por operación fue −0,65, −2,47, −24,05 y −9,46 pb. El primer semestre empieza el 25 de marzo de 2023. Los rechazos base tuvieron diferencias de −7,09 pb en BTC y +4,71 pb en ETH a dos horas. La auditoría de rechazos es descriptiva y no cambia el criterio registrado para las ejecuciones. En estrés, la submuestra de BTC sí superó su control a dos horas (+10,10 pb) y ETH quedó por debajo (−40,68 pb). Las cuentas seleccionan eventos distintos a medida que cambia el costo.

## Calidad de salida con las mismas entradas

Se conservó cada señal ejecutada, su apertura, cantidad, stop, objetivo, R y efectivo original. Para el drawdown de este modo se suman las curvas a tamaños congelados sobre 10.000 USDT. En la cuenta completa, cada política modifica el saldo disponible y la posibilidad de tomar una señal posterior. En ambas se mantiene la ejecución del stop al precio de apertura en caso de gap y la prioridad conservadora ante doble toque.

| Base · entradas fijas | Original neta | Estructura neta | Δ estructura | Protección neta | Δ protección |
|---|---:|---:|---:|---:|---:|
| BTC · 242 | −0,1776 R | −0,1851 R | −0,0074 R | −0,1775 R | +0,0001 R |
| ETH · 286 | −0,1061 R | −0,0952 R | +0,0109 R | −0,1110 R | −0,0048 R |
| Conjunto · 528 | −0,1389 R | −0,1364 R | +0,0025 R | −0,1415 R | −0,0026 R |

Structure Invalidation Exit cerró 60 operaciones base en la apertura posterior al primer cierre observado con estructura 1H bajista. Mejoró el PnL en 36 y lo empeoró en 24. Con costos reducidos la mejora conjunta fue +0,0024 R, y bajo estrés +0,0106 R. La dirección del cambio difiere entre BTC y ETH.

Profit Protection requirió un cierre con ganancia potencial neta de al menos 1 R. En base el stop subió en 38 operaciones fijas, pero solo tres terminaron por el stop nuevo. En ETH el 4/03/2024, la salida protegió +0,346 R a las 18:00 UTC y el original llegó a +1,419 R por objetivo a las 18:45 UTC. Ese costo de oportunidad se observa solo a posteriori. La mejora en BTC base se concentró en una salida de +0,026 R respecto del original. En costos reducidos hubo 44 salidas de protección y el cambio conjunto fue −0,0011 R. En estrés ningún stop de protección llegó a ejecutarse.

Las curvas a 8h completan 527 de las 528 entradas base fijas. MFE y MAE medias en ventana fija son 112,55 y 115,74 pb para BTC, y 130,87 y 132,02 pb para ETH. Se mantienen iguales entre políticas porque miden la ventana de precio posterior a la misma entrada. Son métricas de recorrido, con independencia de la duración efectivamente negociada. Para el recorrido hasta el fill, el CSV también incluye MFE y MAE en R con la convención conservadora de 0.8.0. Un extremo de vela a 8h puede ocurrir después de la salida y jamás interviene en el gestor.

[Pares individuales](../results/entry-exit-0.9.0/paired.csv) · [Cambios de stop](../results/entry-exit-0.9.0/stop_updates.csv)

## Rentabilidad neta con cuentas completas

Base, 648 días por cuenta. R/R es el cociente entre ganancia media y pérdida media absoluta en R. El Profit Factor usa PnL monetario. Los minutos son cotas superiores cuando se sale intravela. La frecuencia de salida por la política excluye stop y objetivo originales y vencimiento.

| Cuenta | Trades | Bruta R | Costo R | Neta R | Acierto | R/R | PF | DD máx. | Minutos | Salida por política | Retorno |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC original | 242 | −0,020 | 0,158 | −0,178 | 34,7 % | 0,87 | 0,46 | 10,22 % | 388 | 0 % | −10,22 % |
| BTC estructura | 242 | −0,027 | 0,158 | −0,185 | 33,9 % | 0,86 | 0,43 | 10,62 % | 377 | 10,7 % | −10,62 % |
| BTC protección | 242 | −0,020 | 0,158 | −0,178 | 34,7 % | 0,87 | 0,46 | 10,21 % | 387 | 0,4 % | −10,21 % |
| ETH original | 286 | +0,047 | 0,153 | −0,106 | 38,8 % | 1,07 | 0,68 | 8,56 % | 385 | 0 % | −7,35 % |
| ETH estructura | 286 | +0,058 | 0,153 | −0,095 | 38,1 % | 1,14 | 0,70 | 7,85 % | 368 | 11,9 % | −6,62 % |
| ETH protección | 287 | +0,042 | 0,153 | −0,111 | 38,7 % | 1,05 | 0,66 | 8,88 % | 385 | 0,7 % | −7,67 % |

La salida por estructura sí redujo pérdida y drawdown de ETH base. Empeoró ambas magnitudes en BTC. La fricción apenas varió entre políticas. En las salidas de protección aparecieron 12 operaciones adicionales en las cuentas completas frente a las fijas. Fueron una en ETH base, ocho en BTC con costos reducidos y tres en ETH con costos reducidos. En BTC reducido, por ejemplo, la mejora de +0,0066 R en entradas fijas se redujo a +0,0037 R con disponibilidad y dimensionamiento reales de la simulación.

### Sensibilidad y estabilidad

| Cuenta completa | Original reducida | Estructura reducida | Protección reducida | Original estrés | Estructura estrés | Protección estrés |
|---|---:|---:|---:|---:|---:|---:|
| BTC | −0,1156 R | −0,1212 R | −0,1119 R | −0,1007 R | −0,1008 R | −0,1007 R |
| ETH | −0,0325 R | −0,0221 R | −0,0447 R | −0,2292 R | −0,2099 R | −0,2292 R |

Todas las cuentas cerraron con pérdida. Las 24 celdas base de activo, política y semestre tuvieron expectativa negativa. En los otros escenarios solo ETH reducido en el segundo semestre de 2024 tuvo expectativa positiva, con las tres políticas. Los beneficios se concentran en el mismo período y el mismo activo. La [tabla semestral](../results/entry-exit-0.9.0/periods.csv) contiene frecuencia, costos, duración, excursiones, drawdown y resultados de todas las celdas.

La evaluación es exploratoria. Los controles equilibran tres características y pueden diferir en otras condiciones de mercado. Los horizontes se superponen, los activos comparten shocks y la muestra ya se usó en 0.8.0. La conclusión se limita a esta definición de D. Se conserva el gestor de salidas para investigación, se archiva la regla y **2025 permanece íntegramente reservado**.

## Verificación y reproducción

Se ejecutaron las 206 pruebas originales y el verificador de 0.8.0 antes de modificar el motor. Se añadieron nueve pruebas de causalidad, gestión, contabilidad y reproducibilidad. La corrida reconcilia todas las compras, ventas y métricas por operación D con esa publicación. Con gestión original, la cuenta de tamaños fijos y la completa coinciden también vela a vela dentro de 10⁻²⁰ USDT. El verificador independiente controla retornos por horizonte, tendencia, estructura y volatilidad de los controles, excursiones a 8h, PnL monetario, entradas idénticas del modo fijo y 657 movimientos de stop usando el cierre anterior a su activación. Revisó 9.426 registros de operaciones en ambos modos. Las dos corridas produjeron los mismos 11 archivos byte por byte.

[Registro y huellas](../results/entry-exit-0.9.0/registration.json) · [Órdenes](../results/entry-exit-0.9.0/orders.csv) · [Operaciones](../results/entry-exit-0.9.0/trades.csv) · [Decisión registrada](../results/entry-exit-0.9.0/entry_decision.json) · [Comandos](../TECHNICAL_GUIDE.md).
