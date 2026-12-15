# CML-01 · Factibilidad económica a una hora

**C · Económicamente desfavorable.** El neto base estimado fue −14,32 pb por evento. Su límite superior unilateral del 95 % fue −11,27 pb. El criterio de [CML-01](protocolo-0.21.0.md) descarta esta exposición bajo los costos registrados.

## Qué se mide

Cada reloj de 2024 pesa igual. Cada destino recibe un cuarto del peso. El ejercicio sigue el signo del movimiento horario de BTC y se compara con el signo del pronóstico de control sin el retorno de BTC. La exposición que se evalúa económicamente es la continuación registrada. La regresión ampliada solo mide información predictiva adicional. Las ventanas son ejercicios hipotéticos aislados, sin cartera, apalancamiento, compensación ni órdenes.

El cierre t−1 ms permite formar las variables. La apertura t y la siguiente apertura t+1 h se toman como referencias ideales. Las velas no prueban que un agente pueda conocer el cierre y ejecutar inmediatamente a ese precio. Los pagos usan la tasa y marca publicadas en (t,t+1 h], con cantidad constante. Un funding positivo es un costo para el largo. Se calcula en Decimal con precisión 34, redondeo al par y conversión posterior a coma flotante para estadística.

## Del bruto al exceso

Medias en pb por nominal inicial. Comisión y slippage figuran como deducciones positivas. El funding es un flujo firmado. Los costos son supuestos heredados de [FPR-01](protocolo-0.16.0.md). La comisión son 5 pb en cada apertura sobre el nominal de esa pata. La fricción de ejecución combina spread y deslizamiento de ida y vuelta de 1 + 1 pb en base y 3 + 4 pb en adverso.

| Exposición | Bruto | Comisión | Slippage con spread | Funding | Neto | Exceso sobre control |
|---|---:|---:|---:|---:|---:|---:|
| BTC base | −2,2795 | 10,0012 | 2 | −0,0414 | −14,3221 | −3,4476 |
| Control base | +1,1498 | 10,0012 | 2 | −0,0231 | −10,8745 | — |
| BTC adverso | −2,2795 | 10,0012 | 7 | −0,0414 | −19,3221 | −3,4476 |
| Control adverso | +1,1498 | 10,0012 | 7 | −0,0231 | −15,8745 | — |

El sobrecosto adverso de 5 pb afecta a ambas exposiciones por igual. Por eso el exceso no cambia. Manteniendo los cargos medios observados, el equilibrio base exige +12,04 pb brutos y la meta neta exige +22,04 pb. La distancia a la meta fue 24,32 pb. Estos cálculos son identidades contables del escenario, sin estimación de tarifas históricas individuales, cola, profundidad ni impacto.

| Media por evento | Estimación | IC bootstrap del 90 % |
|---|---:|---:|
| Bruto | −2,28 | [−5,87, +0,77] |
| Neto base | −14,32 | [−17,91, −11,27] |
| Neto adverso | −19,32 | [−22,91, −16,27] |
| Exceso en ambos escenarios | −3,45 | [−9,57, +1,74] |

El neto base es negativo con los costos supuestos. La incertidumbre del diferencial permite que BTC rinda algo mejor o peor que el control. Ninguno de los dos alcanza el equilibrio con las comisiones y fricciones registradas.

## Estabilidad y extremos

| Destino | Bruto anual medio por evento | Neto S1 | Neto S2 | Neto base 2024 | Adverso 2024 | Exceso base 2024 |
|---|---:|---:|---:|---:|---:|---:|
| ETH | −1,23 | −11,96 | −14,52 | −13,27 | −18,27 | −1,29 |
| NEAR | −5,04 | −14,22 | −19,82 | −17,09 | −22,09 | −10,87 |
| AVAX | −1,12 | −10,91 | −15,32 | −13,16 | −18,16 | −0,13 |
| LINK | −1,72 | −11,55 | −15,89 | −13,77 | −18,77 | −1,51 |
| Panel | −2,28 | −12,16 | −16,39 | −14,32 | −19,32 | −3,45 |

En el primer semestre hubo 1.096 eventos y en el segundo 1.147. El exceso pasó de +0,41 a −7,14 pb. Los 23 eventos más extremos por bruto absoluto del panel tuvieron un bruto medio de +172,65 pb. Al retirarlos según el diagnóstico previo, el neto base bajó a −16,14 pb. Esos eventos amortiguaron la pérdida. No se excluyeron del resultado principal.

[Informe científico](informe-0.21.0.md) · [Resultados por activo y semestre](../results/leadlag-0.21.0/evaluation_summary.csv) · [Intervalos y concentración](../results/leadlag-0.21.0/decision.json)
