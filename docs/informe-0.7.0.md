# Systematic Trading Lab · informe técnico y cuantitativo 0.7.0

**Ninguna de las tres reglas justifica pasar a confirmación.** Las 18 cuentas perdieron dinero. La única combinación con PnL bruto positivo en el escenario base fue el retroceso al VWAP en ETH. Ganó 145,74 USDT antes de costos y pagó 8.403,20 USDT en comisiones y deslizamiento. El capital inicial de cada cuenta fue de 10.000 USDT.

[Protocolo previo](protocolo-0.7.0.md) · [Registro con hashes](../results/systematic-lab-0.7.0/registration.json) · [Resumen BTC](../results/systematic-lab-0.7.0/BTC-summary.csv) · [Resumen ETH](../results/systematic-lab-0.7.0/ETH-summary.csv) · [Necesidades de datos](datos-0.7.0.md)

## Hito A · Auditoría y motor

Antes de editar se revisaron AGENTS, README, ROADMAP y los informes de 0.2.0 a 0.6.0, incluida la auditoría del bloqueo de saldo de 0.4.0. Pasaron las 172 pruebas originales. Se conservaron los archivos, descartes, criterios y registros históricos. Esta carpeta de trabajo carece de metadatos Git. La trazabilidad se apoya en SHA-256 y en la copia del protocolo que se escribe antes de simular.

Se reutilizaron el lector de volumen cotizado de 0.5.0, el bucle de eventos, Portfolio, ExecutionCosts, el límite de efectivo con comisión, las métricas de equity y las etiquetas de 0.4.1. Se agregó una instrucción opcional de entrada protegida. El stop se fija al cierre de señal y el tamaño se calcula al conocer la apertura siguiente, con riesgo de 0,25 % del saldo, pérdida prevista con costos y efectivo disponible. El valor efectivo de 1R puede ser menor por el límite de caja. Un gap puede causar una pérdida mayor. Las órdenes simples conservan su tratamiento anterior.

Las barras de 1H y 4H se forman con bloques terminados de 15m. La ruta de 5m se probó con datos sintéticos. Cada pivote necesita dos horas completas a la derecha de su extremo. Una ruptura se confirma por cierre, la primera fija dirección y una contraria la cambia. Un barrido exige perforación y recuperación. Los VWAP diario y semanal usan volumen cotizado y base negociados. Las bandas describen la dispersión de medias de vela. El [protocolo](protocolo-0.7.0.md) contiene fórmulas, calendario y reglas para datos sin volumen cotizado.

Antes de iniciar B pasaron 185 pruebas. Incluyeron conciliación de caja, riesgo monetario, gaps, doble toque, vencimiento, límites de marcos, estabilidad al truncar la serie y reinicios de VWAP. Por ejemplo, con 10.000, apertura 100, stop 95 y sin costos se compran 5 unidades. Si la vela llega a 95 y 110, se pierden 25 y se registra ambigüedad. Si en cambio la siguiente apertura salta a 90 con la posición abierta, se pierden 50. Ambos resultados figuran en pruebas sintéticas.

## Hito B · Muestra y reglas

Se eligió antes de correr el último tramo continuo común del catálogo auditado para evitar empalmes y reinicios de capital. Del 25 de marzo de 2023 al 31 de diciembre de 2024 inclusive son 648 días UTC y 62.208 velas por activo. Son datos conocidos por estudios previos. La fecha 2025-01-01 en los nombres es el extremo exclusivo. No se usaron velas de 2025.

- **A · VWAP Trend Pullback** compra una recuperación del VWAP diario con dos cierres 4H consecutivos crecientes.
- **B · Liquidity Sweep Reversal** compra cuando la vela perfora y recupera un mínimo 1H ya confirmado antes de abrir esa vela.
- **C · Structure and VWAP Reclaim** compra una recuperación del VWAP diario cuando la última hora cerrada cambió la estructura a alcista.

Cada regla opera por separado. Compra en la apertura siguiente, stop en el mínimo de señal, objetivo al doble de la distancia y salida tras cuatro horas como máximo o a las 23:45 UTC. En cada doble toque de orden desconocido se aplicó el stop. No hubo aperturas invalidadas, gaps de salida ni posiciones nocturnas en la muestra. El objetivo es un disparador de mercado. La simulación no concede prioridad de cola a una orden limitada.

## Rentabilidad histórica

La referencia del proyecto carga 10 pb al entrar, 12 al salir y 5 de deslizamiento por lado. El R/R realizado compara ganancia media y magnitud de pérdida media en R. PF compara las sumas monetarias de ganancias y pérdidas. Los costos incluyen ambas comisiones y el deslizamiento, ya descontados en el neto.

| Regla | Trades | R neta media | Acierto | R/R realizado | PF | Retorno | Costos USDT |
|---|---:|---:|---:|---:|---:|---:|---:|
| A BTC | 1.362 | −0,599 | 19,82 % | 0,53 | 0,102 | −87,02 % | 8.371,47 |
| A ETH | 1.287 | −0,542 | 23,85 % | 0,56 | 0,141 | −82,57 % | 8.403,20 |
| B BTC | 905 | −0,563 | 22,10 % | 0,54 | 0,143 | −72,11 % | 6.992,04 |
| B ETH | 908 | −0,555 | 20,81 % | 0,63 | 0,156 | −71,69 % | 6.741,83 |
| C BTC | 22 | −0,547 | 18,18 % | 0,75 | 0,166 | −2,97 % | 257,83 |
| C ETH | 35 | −0,515 | 25,71 % | 0,61 | 0,207 | −4,41 % | 423,74 |

**Por qué un objetivo de 2 a 1 terminó pagando tan poco.** Una operación necesita aproximadamente 32 pb de subida para cubrir la fricción base. En A BTC, la distancia mediana hasta el objetivo fue de 43,54 pb. De 357 objetivos alcanzados, 120 cerraron con pérdida neta. En las seis cuentas fueron 361 de 1.166, un 31,0 %. Un objetivo cercano puede quedar por debajo del costo incluso cuando el precio va en la dirección prevista.

Sobre los 4.519 trades base, cada uno con el mismo peso, la media bruta fue −0,010 R y la fricción media 0,556 R, para −0,566 R netos. El bruto usa las cantidades y el denominador de riesgo de la cuenta base. Es una descomposición contable. Una simulación con otras tasas recalcula tanto el tamaño como la trayectoria de capital. Las seis cuentas son independientes en el simulador pero pueden compartir señales de mercado. La media conjunta no mide una cartera.

### Sensibilidad registrada

Expectancy neta en R por operación. El escenario reducido usa 2/2/1 pb y el estrés 25/25/20 pb en el mismo orden. Ambos son hipotéticos. Se mantuvieron fechas, stops y objetivos idénticos.

| Regla | Reducido | Base | Estrés |
|---|---:|---:|---:|
| A BTC | −0,278 | −0,599 | −0,786 |
| A ETH | −0,196 | −0,542 | −0,753 |
| B BTC | −0,263 | −0,563 | −0,757 |
| B ETH | −0,260 | −0,555 | −0,749 |
| C BTC | −0,306 | −0,547 | −0,720 |
| C ETH | −0,238 | −0,515 | −0,714 |

## Riesgo y viabilidad de fondeo

Una sola posición por cuenta, riesgo inicial simultáneo máximo observado de 0,25 %. Las columnas de días cuentan sobre 648 días, incluidos los inactivos. El límite diario compara la peor valuación con el saldo al inicio UTC. El drawdown compara con el máximo histórico de equity. Se cuentan días en incumplimiento, incluidos días consecutivos bajo el mismo máximo. Los umbrales son ilustrativos y la cuenta sigue operando.

| Regla | DD máx. | Pérdida diaria máx. | Días ≥1 % diario | Días ≥5 % DD | Racha de pérdidas | Trades/día | Minutos medios¹ | Top 3² |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A BTC | 87,02 % | 1,62 % | 27 | 635 | 32 | 2,10 | 76 | 8,1 % |
| A ETH | 82,58 % | 1,72 % | 20 | 631 | 43 | 1,99 | 72 | 5,7 % |
| B BTC | 72,11 % | 1,49 % | 15 | 627 | 22 | 1,40 | 82 | 6,6 % |
| B ETH | 71,69 % | 1,88 % | 7 | 624 | 29 | 1,40 | 81 | 6,7 % |
| C BTC | 2,99 % | 0,25 % | 0 | 0 | 11 | 0,034 | 125 | 86,9 % |
| C ETH | 4,54 % | 0,50 % | 0 | 0 | 12 | 0,054 | 87 | 46,4 % |

¹ Cota superior de duración media. Las salidas intravela se cuentan hasta el final de la vela. La exposición basada en posiciones al cierre subestima el tiempo real porque 1.141 trades abrieron y cerraron en la misma vela. Los mínimos de equity intravela tampoco se observan. [Diario BTC](../results/systematic-lab-0.7.0/BTC-daily.csv) · [Diario ETH](../results/systematic-lab-0.7.0/ETH-daily.csv).

² Participación de las tres mayores ganancias en el total de PnL positivo. La baja frecuencia de C reduce su pérdida acumulada y limita la evidencia. En BTC solo ganó cuatro veces. Evitar los dos umbrales durante esta muestra no acredita viabilidad para una empresa de fondeo. Faltan reglas contractuales, precios de valoración, liquidez, calendario de reinicio y riesgo conjunto.

## Regímenes y evidencia estadística

R media neta de base por tendencia al inicio del día, usando los 21 cierres diarios anteriores. Entre paréntesis figura el número de operaciones. El calentamiento se conserva en los totales y en [BTC por régimen](../results/systematic-lab-0.7.0/BTC-regimes.csv) y [ETH por régimen](../results/systematic-lab-0.7.0/ETH-regimes.csv).

| Regla | Alcista | Lateral | Bajista |
|---|---:|---:|---:|
| A BTC | −0,609 (339) | −0,609 (873) | −0,423 (97) |
| A ETH | −0,489 (296) | −0,572 (788) | −0,482 (155) |
| B BTC | −0,576 (239) | −0,576 (569) | −0,388 (70) |
| B ETH | −0,572 (220) | −0,581 (544) | −0,400 (110) |
| C BTC | sin trades | −0,556 (19) | −0,341 (2) |
| C ETH | −0,576 (6) | −0,515 (21) | −0,293 (6) |

Ningún régimen observado con operaciones dio una media positiva. Los cruces próximos entre sí, los movimientos comunes de BTC y ETH y la repetición de fechas entre escenarios impiden tratar los 13.557 registros como ensayos independientes. Estos resultados describen el comportamiento económico en una muestra conocida. No se estimó potencia específica ni se realizó una prueba confirmatoria. Tampoco se concluye que cualquier regla de VWAP o estructura carezca de ventaja.

**Decisión** · Archivar estas configuraciones sin recalibrar. Una hipótesis nueva debería justificar de antemano qué recorrido bruto busca capturar y por qué puede cubrir los costos. Antes de confirmar se exigirán datos independientes, parámetros congelados, preflight favorable, potencia y criterios registrados. Los umbrales anteriores permanecen intactos y 2025 continúa cerrado.

## Inspección de operaciones

Se muestra el primer caso cronológico de cada tipo en referencia base. Se excluyen las ambiguas de la selección de perdedoras ordinarias. Hubo 74 ambiguas, ninguna en C. Las líneas de estructura cambian al confirmar niveles. S marca la vela de señal, E la compra y X la venta.

| Serie | Ganadora | Perdedora | Ambigua y recuento |
|---|---|---|---|
| BTC-A | [Ver ganadora](../results/systematic-lab-0.7.0/BTC-A-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/BTC-A-perdedora.svg) | [Ver primera de 16](../results/systematic-lab-0.7.0/BTC-A-ambigua.svg) |
| ETH-A | [Ver ganadora](../results/systematic-lab-0.7.0/ETH-A-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/ETH-A-perdedora.svg) | [Ver primera de 14](../results/systematic-lab-0.7.0/ETH-A-ambigua.svg) |
| BTC-B | [Ver ganadora](../results/systematic-lab-0.7.0/BTC-B-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/BTC-B-perdedora.svg) | [Ver primera de 20](../results/systematic-lab-0.7.0/BTC-B-ambigua.svg) |
| ETH-B | [Ver ganadora](../results/systematic-lab-0.7.0/ETH-B-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/ETH-B-perdedora.svg) | [Ver primera de 24](../results/systematic-lab-0.7.0/ETH-B-ambigua.svg) |
| BTC-C | [Ver ganadora](../results/systematic-lab-0.7.0/BTC-C-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/BTC-C-perdedora.svg) | 0 casos |
| ETH-C | [Ver ganadora](../results/systematic-lab-0.7.0/ETH-C-ganadora.svg) | [Ver perdedora](../results/systematic-lab-0.7.0/ETH-C-perdedora.svg) | 0 casos |

![Barrido con ambos niveles alcanzados en la misma vela](../results/systematic-lab-0.7.0/BTC-B-ambigua.svg)

## Verificación

Pasaron las 192 pruebas finales. El [verificador](../research/verify_070.py) reconstruyó los candidatos por agregación independiente, contrastó entradas y rangos vela por vela y concilió cantidades, precios, R, PnL y saldos finales de las 18 cuentas. Usa punto flotante como control separado con tolerancia de 10⁻⁷ USDT en saldo. El motor usa Decimal de 34 dígitos. Los 28 archivos de [publicación](../results/systematic-lab-0.7.0/) y [réplica](../results/systematic-replica-0.7.0/) coinciden byte a byte. La primera ejecución en `results/systematic-0.7.0/` conserva las mismas tablas y una versión previa de la presentación gráfica y la validación de estructura. [Instrucciones de reproducción](../TECHNICAL_GUIDE.md).
