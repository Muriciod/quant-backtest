# OI-01 · Factibilidad estadística y económica

**Decisión B por falta de potencia.** Pasaron disponibilidad y frecuencia. Se cerró el preflight sin formar etiquetas de retorno, estimar PnL, contrastar eficacia o analizar ganadores.

[Informe científico](informe-0.22.0.md) · [Protocolo congelado](protocolo-0.22.0.md) · [Recuentos mensuales](../results/oi-0.22.0/counts.csv) · [Detalle de candidatos](../results/oi-0.22.0/events_summary.csv)

## Auditoría del panel

El calendario de inferencia potencial se limita a 2024. El [inventario diario](../results/oi-0.22.0/inventory.csv) cruza cada contrato y fecha con el catálogo de 0.13.0. La [cobertura anual](../results/oi-0.22.0/coverage.csv) mide disponibilidad por campo y las [exclusiones horarias](../results/oi-0.22.0/exclusions_summary.csv) permiten rastrear qué cambió. Una entrada en el inventario es un día de un contrato, no un día independiente de mercado.

- **OHLCV y marca.** Las 17.544 horas de cada contrato proceden del panel verificado de 0.13.0. Se exigió la grilla exacta UTC y actividad positiva. La marca de referencia es el cierre de la hora completada. El primer corte de 2023 carece de una marca anterior, lo que afecta también al primer cambio. No se tomó información de spot.
- **Flujo.** Una lectura local de `research.carry_data_0130.futures` con `extra_rates()` confirmó las 17.544 horas con compras agresoras positivas e inferiores al volumen base por contrato. Las ventas se obtienen por diferencia. No se descargaron operaciones individuales ni se usó este flujo para definir eventos.
- **Funding.** Cada contrato tiene 1.095 registros en 2023 con 910 marcas de pago ausentes y 1.098 en 2024 con marca. Se verificaron los slots de ocho horas y el desfase menor a un minuto. El preflight no aplica los pagos a posiciones.
- **OI.** Se comprobaron SHA-256, tamaño, ETag, cabecera, símbolo y reloj. Se ordenaron las filas por slot sin rellenar. Para admitir un cambio se requieren las 13 observaciones de cinco minutos de la hora, sin nulos, ceros ni duplicados, precios implícitos compatibles en los extremos y variación absoluta de cantidad inferior o igual al volumen base más 10⁻⁶. El archivo ausente de NEAR del 18/12/2023 se conserva como 288 faltantes. El error de precio se redondea a nueve decimales de pb para respetar el límite inclusivo.
- **Unidades.** El valor monetario dividido por cantidad se mide en USDT por unidad equivalente de subyacente. Por ejemplo, a las 00:00 UTC del 03/02/2024 el archivo de BTC muestra 74.292,543 unidades y 3.208.108.021,0803 USDT, que implican 43.182,10 USDT/BTC. Se verifica la escala en todo el panel. No se presupone un multiplicador contractual universal. El numerador monetario tiene un efecto precio que no debe entrar en la señal.

### Integridad observada

Entre los cinco contratos se esperaban 1.052.640 cortes de cinco minutos. Hubo 1.051.643 filas, 997 faltantes, 523 filas inválidas por cantidad o valor y 1.051.120 utilizables. De los 3.654 archivos listados, 1.515 estaban desordenados. No hubo cambios de cabecera, duplicados ni registros fuera de grilla. La concentración de inválidos en BTC entre el 10 y el 15 de julio de 2024 redujo también las horas posteriores con 648 antecedentes.

En 2024 la mediana del error absoluto de precio implícito fue cero a la precisión informada en los cinco activos. El 5 de marzo a las 20:00 UTC fallaron NEAR, AVAX y LINK por 209,69, 326,44 y 130,47 pb respectivamente. Se excluyeron también los cambios que usaban esos instantes como inicio. ETH tuvo 12 incumplimientos del límite de volumen entre el 22 y el 23 de junio. No se interpretaron como liquidaciones.

| Activo | Cambios válidos de 8.784 en 2024 | Cobertura | Error de escala P99, pb | Mediana del corte P10 de precio, pb | Mediana del corte P5 de OI, pb |
|---|---:|---:|---:|---:|---:|
| BTC | 8.649 | 98,46 % | 2,10 | −50,87 | −97,58 |
| ETH | 8.716 | 99,23 % | 2,49 | −61,97 | −98,90 |
| NEAR | 8.761 | 99,74 % | 4,51 | −121,72 | −99,62 |
| AVAX | 8.762 | 99,75 % | 3,93 | −98,72 | −109,15 |
| LINK | 8.758 | 99,70 % | 4,67 | −87,38 | −110,30 |

## Construcción y comparación

Cada hora t usa el movimiento de la última vela completa y el cambio de cantidad entre t−1 h y t. Las colas se determinan con las 720 horas anteriores a t. Se exigen al menos 648 cambios válidos de cantidad en esa ventana fija. Las horas sin medición no desplazan el inicio de la ventana. La caída debe estar en el decil inferior, la contracción en el 5 % inferior y ambas deben ser negativas. Los cortes son específicos del activo y del instante. La volatilidad de comparación es la RMS sobre 24 horas, incluida la última hora completa.

El control es otra caída del mismo activo en los 90 días anteriores, sin contracción extraordinaria, en la misma franja de seis horas UTC y con los mismos signos de tendencia propia previa y del contexto semanal de BTC. Las razones admisibles son hasta 1,5 en caída y volatilidad y hasta 2 en liquidez. La distancia mínima favorece el control más reciente en caso de empate. Se reserva incluso el evento sin control para filtrar solapamientos. No se reutiliza un control y su salida debe ser anterior a la observación del evento.

Una comprobación separada reconstruye ambos percentiles con ventanas de NumPy y vuelve a elegir cada control con distancias vectorizadas. El [balance](../results/oi-0.22.0/balance_summary.csv) muestra medias de las características observables en pares. Las bandas no aseguran comparabilidad perfecta ni eliminan confusión no observada.

### Del evento al par en 2024

| Activo | Horas elegibles | Caídas | Contracciones | Ambas | Superpuestas | Sin control | Pares |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC | 8.000 | 810 | 401 | 149 | 25 | 65 | 59 |
| ETH | 8.707 | 899 | 434 | 176 | 38 | 69 | 69 |
| NEAR | 8.752 | 885 | 430 | 134 | 24 | 46 | 64 |
| AVAX | 8.753 | 870 | 460 | 146 | 30 | 44 | 72 |
| LINK | 8.749 | 905 | 442 | 142 | 30 | 46 | 66 |
| Total | 42.961 | 4.369 | 2.167 | 747 | 147 | 270 | 330 |

Se conservaron los 747 candidatos en la traza, incluso los que no pueden compararse. La demora adicional de 60 minutos mantiene calendario completo para los 747 y para los 330 pares. Los horarios de entrada son referencias de calendario, sin precios de ejecución. Las caídas medias de los eventos emparejados superaron en magnitud las de sus controles entre 6,53 y 11,24 pb según el contrato.

Los 330 pares ocupan 286 horas distintas, 36 con varios activos simultáneos. Hay 233 grupos en 194 días de los 12 meses. En 75 grupos coincidieron varios activos y el máximo fue cinco. Los cinco días con más anclas suman 11 grupos (4,72 %). La concentración de ganancias o pérdidas no es medible sin abrir retornos. Enero aportó 12 pares y octubre 41. Los controles previos se limitan al año de evaluación, por lo que enero arranca sin historia comparable.

## Inferencia permitida en preflight

Los shocks emparejados se agrupan desde el primer t no cubierto hasta justo antes de t+8 h, sin encadenar por proximidad. El primer t es el ancla. Cada grupo pesa lo mismo. La referencia independiente ya agrupa contratos. En dependencia se descuenta concentración diaria y semanal en anclas y controles. Los grupos próximos a una frontera pueden seguir correlacionados.

Se estiman únicamente intervalos de **frecuencia**, remuestreando en conjunto los cinco activos con bloques móviles de siete días UTC, 10.000 réplicas, semilla 2200, último bloque truncado. Las tasas dividen los recuentos por horas-contrato elegibles de cada réplica. Los emparejamientos permanecen fijos. El [registro diario](../results/oi-0.22.0/daily_summary.csv) conserva las fechas sin eventos. El reclamo económico registrado es una intersección que exige neto y exceso simultáneamente. No se selecciona entre monedas, períodos u horizontes.

La potencia se proyecta con la escala contemporánea de cada evento y control, multiplicando las varianzas horarias por ocho. La cota conjunta es el máximo entre cero y la suma de potencias marginales menos uno. Una cota cero no significa probabilidad nula de detectar ambos efectos. La normalidad, la raíz del tiempo y las fracciones de dependencia son supuestos previos, no inferencias a partir de resultados futuros.

| Frecuencia | Estimación | IC descriptivo 90 % |
|---|---:|---:|
| Caída | 10,17 % | [9,35 %, 11,13 %] |
| Contracción | 5,04 % | [4,56 %, 5,59 %] |
| Ambas | 1,74 % | [1,54 %, 1,95 %] |
| Con control | 0,77 % | [0,70 %, 0,87 %] |

| Escenario | n efectivo neto / exceso | Potencia neto | Potencia exceso | Cota conjunta | Mínimo común al 80 % |
|---|---:|---:|---:|---:|---:|
| Independencia de grupos | 233 / 233 | 29,10 % | 19,62 % | 0 % | 65,47 pb |
| Dependencia temporal | 216,48 / 212,39 | 27,76 % | 18,64 % | 0 % | 68,42 pb |

La dispersión proyectada es 278,94 pb para neto y 386,68 pb para exceso. Incluso suponiendo independencia entre grupos, la potencia conjunta no puede superar la menor marginal de 19,62 %. La parada no depende de lo conservadora que sea la cota inferior.

## Escenarios económicos registrados

Con nominal constante y financiación neutra, la referencia base suma 10 pb de comisión y 2 pb de slippage con spread. El adverso suma 10 y 7 pb. Para conservar 20 pb netos se necesitarían aproximadamente 32 o 37 pb brutos respectivamente. Son referencias de diseño. La comisión de salida depende del precio, el funding del momento efectivo y de la marca. Una diferencia positiva frente al control no basta para acreditar rentabilidad.
