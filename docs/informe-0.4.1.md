# Cuánta evidencia aportaron los nuevos históricos

**Decisión de investigación · 0.4.1.** EMA 20/50 y Donchian 20/10 quedan con **evidencia insuficiente**. Se cierra la iteración sobre estas configuraciones. La lista de candidatas para 2025 sigue vacía y la reserva permanece cerrada.

El diagnóstico combina tres problemas. Al quitar las tres mejores ganancias, las dos reglas pierden en la celda mediana de cada cohorte. El histórico adicional permite observar más ciclos, pero los huecos dejan pocas operaciones por tramo. Finalmente, las pruebas sintéticas muestran que el bootstrap puede detectar pocas ventajas reales y a la vez subestimar la incertidumbre en mercados persistentes. El diseño no permite asignar un porcentaje causal a cada explicación.

[Plan previo](protocolo-0.4.1.md) · [Resultados por experimento](../results/regimes-0.4.1/market/experiments.csv) · [Clasificación heredada y final](../results/regimes-0.4.1/summary/decisions.csv) · [Protocolo futuro conservado](protocolo-futuro-2025.md)

## 1. Fuentes, discontinuidades y alcance

Se consultó el primer objeto de cada uno de los ocho prefijos mensuales de Binance Vision, limitado a una entrada por consulta. Agosto de 2017 fue el primer mes disponible en las cuatro frecuencias de ambos pares. Se descargaron **328 ZIP mensuales** de agosto de 2017 a diciembre de 2020 y se reutilizaron 96 de 2021. Cada original se contrastó con el SHA-256 de su archivo CHECKSUM. Se conservaron ambos archivos. [Especificación oficial](https://github.com/binance/binance-public-data#spot) · [Catálogo BTC](https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/) · [Catálogo ETH](https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/)

Las coberturas de la tabla son por activo. Se trabajó con BTC/USDT y ETH/USDT spot, en UTC. Las columnas de barras cuentan solo días completos aceptados.

| Intervalo | Días 2017–20 | Barras 2017–20 | Tramos | Días 2021 | Barras 2021 | Tramos |
|---|---:|---:|---:|---:|---:|---:|
| 15m | 1.206 | 115.776 | 23 | 358 | 34.368 | 8 |
| 1h | 1.206 | 28.944 | 23 | 358 | 8.592 | 8 |
| 4h | 1.216 | 7.296 | 16 | 360 | 2.160 | 6 |
| 1d | 1.233 | 1.233 | 1 | 365 | 365 | 1 |

Se verificaron **397.468 velas en 172 tramos** reconstruidos desde los archivos. En intradía la primera apertura de agosto fue el 17 a las 04:00 UTC y el primer día completo fue el 18. En 1d la primera fecha fue el 17. Los días anteriores dentro del primer mes cuentan como ausencia de cobertura inicial. No se presume que haya existido negociación esos días.

La comparación con la grilla UTC detectó 140 secuencias sin aperturas esperadas, 92 cierres irregulares y 248 aperturas desalineadas. Estas categorías se pueden superponer. Los 480 registros no equivalen a 480 días distintos. En febrero de 2018 hubo aperturas horarias de BTC a los 28 minutos y 14,789 segundos después de la hora, por ejemplo. El catálogo excluye los días defectuosos y conserva los días sanos del mismo ZIP. Se mantiene el rechazo estricto dentro de cada recorte. No se interpoló, desplazó ni reconstruyó ninguna vela.

[Origen y hashes](../results/regimes-0.4.1/catalog/sources.csv) · [Incidencias con timestamps](../results/regimes-0.4.1/catalog/issues.csv) · [Tramos y hashes procesados](../results/regimes-0.4.1/catalog/segments.csv)

## 2. Qué cambió al ampliar el histórico

Solo se ejecutaron EMA y Donchian en 1h y 4h. Se preservaron las [reglas originales](protocolo-0.3.0.md), las órdenes en la apertura posterior, el capital inicial de 10.000 USDT, el nominal de 5.000 y los costos en puntos básicos de entrada/salida/deslizamiento por lado. Se probaron 0/0/0, base 10/12/5 y estrés 25/25/20. Cada segmento arranca en efectivo, con indicadores vacíos y sin posiciones heredadas. Se valúa la posición final al cierre, sin venta forzada.

| Cohorte | Alcance | Segmentos por activo y frecuencia, sumados | Corridas | Negativas |
|---|---|---:|---:|---:|
| pre2021 | Archivo ampliado de agosto de 2017 a diciembre de 2020 | 78 | 468 | 194 |
| new2021 | Datos ya inventariados, sin pruebas anteriores de estas reglas en los registros del proyecto | 28 | 168 | 76 |
| studied | 2022, 25 mar–dic de 2023 y dos semestres de 2024 | 16 | 96 | 45 |
| **Total** | | **122** | **732** | **315** |

Las 96 corridas conocidas reprodujeron las métricas archivadas de 0.4.0 y tienen un identificador de origen. Las 636 nuevas incluyen 270 negativas. Se conservaron los ceros, las pérdidas, las muestras pequeñas y los rechazos. El corte de 2021 separa cohortes aunque haya continuidad física. El extremo exclusivo del 1 de enero de 2025 corresponde al último cierre permitido de 2024. Ninguna señal, etiqueta, simulación ni calibración requiere datos de 2025.

### Resultados de todos los tramos

Medianas base de retorno por tramo. Cada celda tiene igual peso. Los porcentajes de horizontes diferentes no son rentabilidades anuales ni una serie compuesta.

| Regla | 2017–20 | 2021 | Estudiados | Exceso 2017–20 | Exceso 2021 |
|---|---:|---:|---:|---:|---:|
| EMA | +0,33 % | 0,00 % | +3,54 % | −0,72 pp | −1,29 pp |
| Donchian | +1,16 % | 0,00 % | −1,76 % | −1,24 pp | −1,29 pp |

Se calcula primero el exceso por celda sobre compra pasiva en la segunda apertura, con presupuesto del 50 % incluida comisión, y luego la mediana. El benchmark tiene otro perfil de exposición. Hubo 26 celdas base sin cierres. Los segmentos nuevos duran entre 3 y 175 días. El reinicio obligatorio acorta el historial disponible para los indicadores y reduce la exposición efectiva.

### Tramos de al menos 90 días, definidos antes del análisis

El filtro de longitud retiene las seis combinaciones de regla y costo por segmento admisible. La columna de muestra cuenta celdas base con al menos 30 cierres. Sin tres resta las tres mayores ganancias cerradas a cada equity final sin volver a simular las órdenes.

| Regla y muestra | Celdas base | Base | Estrés | Exceso | Sin tres | Muestra suficiente |
|---|---:|---:|---:|---:|---:|---:|
| EMA 2017–20 | 24 | +15,47 % | +9,12 % | +5,41 pp | −6,77 % | 1/24 |
| EMA 2021 | 6 | −0,41 % | −3,72 % | −1,72 pp | −12,00 % | 0/6 |
| EMA estudiados | 16 | +3,54 % | −5,04 % | −5,36 pp | −16,57 % | 8/16 |
| Donchian 2017–20 | 24 | +6,45 % | +4,51 % | +0,30 pp | −12,14 % | 9/24 |
| Donchian 2021 | 6 | +1,38 % | −5,47 % | +0,29 pp | −15,10 % | 2/6 |
| Donchian estudiados | 16 | −1,76 % | −19,58 % | −13,57 pp | −17,03 % | 9/16 |

EMA superó al pasivo en 13 de 24 celdas largas anteriores a 2021 y Donchian en 12. En 2021 ambas lo hicieron en 3 de 6. Agrupando todos los segmentos nuevos largos, la mediana de Donchian fue −4,40 % en 1h y +10,38 % en 4h. EMA obtuvo +7,37 % y +11,29 %. Las fechas elegibles difieren entre frecuencias. La comparación mezcla horizonte, cobertura y condiciones de mercado. La fila de estudiados incluye desarrollo y validación, de ahí que difiera del informe limitado a 2024.

[Comparación completa con retornos sin costos, riesgo y muestras](../results/regimes-0.4.1/summary/comparison.csv)

## 3. Diagnóstico causal de regímenes

Al comenzar el día UTC se toman los 21 cierres diarios completos anteriores de la propia serie. Si faltan, ese día se marca como calentamiento. La estrategia sigue su propio calendario. La etiqueta jamás llega a su interfaz de señales.

- **Dirección.** Variación de 20 días superior al 10 % para alza, inferior a −10 % para baja y lateral en los demás casos.
- **Volatilidad.** Desviación muestral de los 20 retornos simples diarios por √365, alta desde 70 % anualizado y baja por debajo.
- **Persistencia.** Alza prolongada desde el décimo día consecutivo clasificado como alcista. Los primeros nueve conservan su etiqueta original.

Cada eje describe las mismas velas. No sumar ejes entre sí. Se atribuye el cambio diario de equity neto al estado conocido antes de la apertura, incluyendo PnL abierto. La contribución al retorno de la celda es ese PnL dividido por el capital inicial. El archivo de episodios contiene el retorno compuesto de cada tramo continuo desde su propio equity de inicio. Los drawdowns se reinician al cambiar de episodio e incluyen el nivel de equity previo a la primera vela. Una operación completa se imputa al régimen del día de salida para contar cierres y calcular profit factor. El flujo diario puede tener otro signo cuando una operación cruza regímenes.

### Medición en la ampliación anterior a 2021, costos base

Ret. es la contribución mediana sobre las celdas donde aparece el régimen. Sharpe es la mediana de los Sharpe diarios condicionales estimables por celda, tasa cero y factor √365. PF divide la suma de ganancias netas cerradas por la magnitud de las pérdidas. DD es el peor drawdown de un episodio a resolución de vela. Exp. es tiempo en posición ponderado por días. Operaciones y costos se suman. Son diagnósticos de distintas corridas, sin construir una cartera ni tratar BTC y ETH como muestras independientes.

| Regla | Estado | Ret. | Sharpe | PF | DD | Cierres | Exp. | Costos USDT |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| EMA | Alcista | +1,14 % | 0,63 | 6,66 | 18,71 % | 160 | 80,88 % | 2.451 |
| EMA | Bajista | −0,24 % | −1,70 | 0,13 | 13,37 % | 91 | 24,66 % | 1.707 |
| EMA | Lateral | +0,78 % | 1,03 | 0,50 | 8,98 % | 187 | 49,89 % | 2.910 |
| EMA | Vol. alta | +0,39 % | 0,79 | 1,93 | 30,54 % | 259 | 55,38 % | 4.184 |
| EMA | Vol. baja | 0,00 % | 0,35 | 1,44 | 15,46 % | 179 | 55,61 % | 2.885 |
| Donchian | Alcista | +1,72 % | 1,16 | 4,04 | 19,87 % | 264 | 58,02 % | 3.951 |
| Donchian | Bajista | −1,05 % | −3,84 | 0,16 | 17,07 % | 145 | 25,70 % | 2.579 |
| Donchian | Lateral | +0,52 % | 1,46 | 0,52 | 7,07 % | 232 | 38,76 % | 3.776 |
| Donchian | Vol. alta | −0,25 % | −0,50 | 1,56 | 22,29 % | 378 | 42,45 % | 6.017 |
| Donchian | Vol. baja | +0,41 % | 1,95 | 1,29 | 14,87 % | 263 | 43,47 % | 4.289 |

El resultado bajista fue negativo en las tres cohortes para ambas reglas al sumar el PnL de los días clasificados. El efecto de la volatilidad cambió por cohorte. Por ejemplo, el PnL de EMA con alta volatilidad fue positivo antes de 2021 y negativo en 2021 y en las ventanas estudiadas. No se deriva una regla de entrada de estas observaciones.

### Cuánto pesan las alzas prolongadas

Antes de 2021, 636 de 3.432 días-serie clasificados, el 18,5 %, aportaron el **51,4 % del PnL neto clasificado de EMA y el 52,3 % de Donchian**. Se excluye el calentamiento tanto del numerador como del denominador. En 2021 hubo apenas 54 días-serie de alza prolongada, con −453 y −1.049 USDT, respectivamente. En las ventanas ya estudiadas, EMA acumuló +6.169 USDT en alzas prolongadas y −4.356 en los otros días clasificados. Donchian sumó +1.538 y −10.457. Estos importes agregan capitales reiniciados y series correlacionadas.

La fracción de calentamiento fue 29,1 % antes de 2021, 34,3 % en 2021 y 8,3 % en los tramos conocidos. En 2021 Donchian sumó +6.333 USDT durante el calentamiento y −3.858 después. Excluir silenciosamente los días sin etiqueta invertiría la lectura del resultado agregado. Los Sharpe condicionales cortos son muy variables. Se omiten si hay menos de dos retornos o varianza cero, y el PF se omite cuando no hay pérdidas.

[Etiquetas diarias](../results/regimes-0.4.1/market/labels.csv) · [Regímenes por experimento](../results/regimes-0.4.1/market/regimes.csv) · [Episodios](../results/regimes-0.4.1/market/episodes.csv) · [Métricas por cohorte y costo](../results/regimes-0.4.1/summary/by_regime.csv)

## 4. Calibración del Moving Block Bootstrap

Se reutilizaron el muestreo por bloques contiguos no circulares, el truncamiento del último bloque, el centrado condicional de extremos y los contrastes de [0.4.0](informe-0.4.0.md). La calibración usa 500 muestras externas de 182 días por escenario y 999 remuestreos internos por muestra y longitud. Semilla 4101, mismos procesos externos entre longitudes. El diseño reduce el costo de estimar frecuencias repetidas. Las 999 réplicas internas no se suman al tamaño de muestra. Los contrastes históricos mantienen 10.000.

Se controla una media diaria de cero o +0,001 frente a efectivo. La alternativa de +10 pb/día implica Sharpe convencional de 1,9105 con σ diaria de 1 %. Se generan innovaciones gaussianas, AR(1) de varianza marginal constante con coeficiente 0,6 e innovación de 0,8 %, volatilidad de 0,5 % seguida de 1,5 % a mitad de muestra y deriva aleatoria de ±0,5 % con igual probabilidad inicial, 3 % de cambio diario y ruido de 1 %. Este último proceso tiene esperanza incondicional nula aunque cada trayectoria pueda pasar muchas semanas con deriva del mismo signo.

**Cobertura** es la frecuencia con que el intervalo percentil del 95 % contiene la media verdadera. **Falso positivo** mide el rechazo unilateral al 5 % con media cero. **Potencia** mide el rechazo cuando la media es positiva. Son objetivos distintos. Cada tripleta corresponde a bloques de 5, 10 y 20 días, en ese orden.

| Proceso | Cobertura de la media | Falsos positivos | Potencia para +10 pb/día |
|---|---|---|---|
| Independiente | 92,8 / 91,8 / 89,4 % | 6,6 / 7,2 / 10,0 % | 42,8 / 44,2 / 46,4 % |
| AR(1) | 84,2 / 86,6 / 85,0 % | 10,6 / 8,8 / 9,4 % | 27,0 / 23,2 / 23,6 % |
| Volatilidad escalonada | 92,2 / 91,6 / 89,2 % | 4,4 / 4,6 / 4,0 % | Sin alternativa simulada |
| Deriva persistente | 59,0 / 67,2 / 72,4 % | 24,8 / 21,6 / 18,6 % | Sin alternativa simulada |

La cobertura de la media fue idéntica en las alternativas con desplazamiento constante por construcción. Como comprobación complementaria, el intervalo de Sharpe con L=10 cubrió su objetivo positivo en 91,6 % de las muestras independientes y 86,6 % de las AR. No se estimó cobertura de drawdown máximo porque su objetivo depende de la trayectoria y requeriría fijar otro parámetro poblacional. Los intervalos para procesos cambiantes se deben interpretar con especial cautela.

Con 500 repeticiones, el error estándar Monte Carlo de una tasa cercana al 5 % ronda 0,97 puntos porcentuales y puede alcanzar 2,24 puntos cerca de 50 %. La pequeña diferencia de 5,4 % frente a 5 % es compatible con ese ruido. La desviación de 21,6 % frente a 5 % es mucho mayor. Con AR(1) se perdió el 76,8 % de las alternativas positivas a L=10. Una prueba poco potente puede también rechazar de más bajo la nula.

### Comparaciones múltiples bajo nula global

En cada repetición se generaron cinco ventanas independientes con cuatro alternativas correlacionadas dentro de cada ventana mediante factor común de correlación poblacional 0,5. Se remuestrean conjuntamente las cuatro columnas. La primera tasa mide error del máximo de una ventana. Las otras miden la probabilidad de al menos un rechazo falso entre ventanas. El ajuste individual usa la cola del máximo multiplicada por cinco.

| Nula | Bloque | Una ventana | Cinco sin ajustar | Holm | Máximo × 5 |
|---|---:|---:|---:|---:|---:|
| Independiente | 5 | 5,2 % | 21,8 % | 5,4 % | 5,4 % |
| Independiente | 10 | 6,0 % | 24,8 % | 5,4 % | 5,4 % |
| Independiente | 20 | 7,2 % | 29,6 % | 9,4 % | 9,4 % |
| AR(1) | 5 | 12,8 % | 47,8 % | 18,4 % | 18,4 % |
| AR(1) | 10 | 9,5 % | 37,6 % | 12,0 % | 12,0 % |
| AR(1) | 20 | 9,0 % | 36,4 % | 13,4 % | 13,4 % |

Ambos ajustes coinciden en el evento de al menos un rechazo bajo la nula completa porque el primer umbral de Holm es 0,05/5. El control familiar depende de la calibración de los valores p de origen. Con autocorrelación, el ajuste redujo sustancialmente los falsos positivos pero quedó por encima de 5 %. Este ensayo no cubre todas las dependencias entre ventanas reales solapadas, nulas parciales ni universos de cientos de modelos.

[Cobertura y potencia](../results/regimes-0.4.1/synthetic/coverage.csv) · [Error familiar](../results/regimes-0.4.1/synthetic/family.csv)

### Contraste exploratorio sobre los nuevos tramos

Como complemento posterior al plan, se aplicó el contraste de 0.4.0 a las 180 celdas nuevas de al menos 90 días, incluidos los tres costos. Doce rangos distintos, bloque principal de 10 días, semilla 4003 y 10.000 réplicas. Índices compartidos dentro de cada rango, Holm entre los doce máximos y multiplicador doce por celda. Las ventanas de 1h y 4h pueden solaparse sin ser idénticas. La inferencia se mantiene separada del estudio de 0.4.0 y no altera los filtros de aprobación.

Los bloques 5, 10 y 20 produjeron respectivamente 10, 14 y 18 valores p individuales ≤0,05 antes del ajuste. **Cero sobrevivieron a la corrección** en cada diseño. Los mínimos globales ajustados por Holm fueron 0,414, 0,262 y 0,160. Son diagnósticos aproximados, con pocos bloques por ventana y sensibilidad a dependencia y cambios de régimen. No se seleccionó una longitud a partir de estos valores.

[Intervalos y valores p](../results/regimes-0.4.1/summary/intervals.csv) · [Máximos por ventana](../results/regimes-0.4.1/summary/multiple.csv) · [Histogramas](../results/regimes-0.4.1/summary/histograms.jsonl)

## 5. Decisión y siguiente línea de investigación

La [regla de admisión anterior](protocolo-0.4.0.md) sigue siendo necesaria. Ambas candidatas tenían 4 de 8 celdas con al menos 30 cierres frente a las 6 requeridas. Las tres mejores ganancias concentraban 76,2 % en EMA y 66,1 % en Donchian, por encima del 50 %. Ningún par de activo y frecuencia tenía exceso ajustado significativo en ambos semestres. Tampoco se cumplía el criterio original de descarte por medianas simultáneamente no positivas de retorno y exceso equiparado. No se sustituyen esos filtros por los resultados de una cohorte o régimen elegidos después.

**EMA y Donchian quedan con evidencia insuficiente.** Los nuevos períodos confirman sensibilidad a pocas ganancias excepcionales y no resuelven la escasez de observaciones independientes. La calibración limita la fuerza de las conclusiones en ambas direcciones. Mantener 2025 cerrado y archivar estas reglas sin continuar ajustándolas.

Se proponen dos preguntas independientes para un protocolo nuevo, sin implementación en esta versión.

1. **Presión transitoria de liquidez.** ¿Un desequilibrio extremo de volumen agresor seguido de reposición de liquidez anticipa una reversión que exceda spread y comisiones? Exigir datos históricos de operaciones y cotizaciones, fijar horizonte y umbral antes de medir y rechazar la explicación si el efecto desaparece al descontar los costos.
2. **Demanda previsible por calendario.** ¿Los flujos de rebalanceo al cierre mensual UTC generan un diferencial medible frente a días de control con igual día de semana? Predefinir hora, duración, emparejamiento y familia de contrastes. Contar meses independientes disponibles y descartar el diseño si su potencia resulta insuficiente.

## 6. Verificación técnica

Se ejecutaron primero las 130 pruebas de 0.4.0. Pasaron las 144 finales, con 92 % de cobertura del paquete incluyendo ramas. Se validaron cambios de precios futuros, límites temporales, días incompletos, continuidad, reinicios de drawdown, imputación de salidas y costos, propiedades de procesos sintéticos, ajuste conjunto y repetibilidad. Las pruebas de archivos usan respuestas simuladas.

Se reconciliaron los tres ejes de cada una de las 732 trayectorias con sus retornos, días, operaciones y costos. Se reprodujeron sin red los 16 archivos de datos y resultados byte por byte. El archivo de metadatos coincide al normalizar la ruta del catálogo de réplica. Se verificaron los 17 hashes de la publicación 0.4.0. La reserva no se abrió para verificarla. Las comprobaciones se basan en el límite temporal de los lectores, las ventanas ejecutadas y la última etiqueta del 31 de diciembre de 2024.

El directorio oficial es [regimes-0.4.1](../results/regimes-0.4.1/). La calibración completa se publica en `synthetic/`. El directorio de trabajo `calibration/` conserva una pasada anterior sobre medias sin las columnas de Sharpe. La réplica está en `results/check-0.4.1/`. El [manifiesto](../results/regimes-0.4.1/market/metadata.json) registra versiones y hashes de entrada.
