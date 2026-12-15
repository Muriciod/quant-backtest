# Calibración estadística · 0.23.0

**La prudencia del filtro depende del proceso.** Con el calendario y la estructura de varianzas previstos, los intervalos normales dieron aproximadamente el error marginal buscado. Si predomina la persistencia, incluso los bloques semanales pueden producir demasiadas aprobaciones. Una cota prudente de potencia conjunta no compensa errores en la varianza de las medias.

[Diseño congelado](protocolo-0.23.0.md) · [Parámetros y entorno](../results/research-audit-0.23.0/calibration/design.json) · [Resultados y bandas](../results/research-audit-0.23.0/calibration/calibration_summary.csv) · [Motor de factibilidad](../results/research-audit-0.23.0/calibration/engine_summary.csv)

![Error, cobertura y potencia de tres métodos bajo ocho procesos sintéticos](calibracion-0.23.0.svg)

## Qué se midió

Registro [8ba8021](https://github.com/Muriciod/quant-backtest/commit/8ba8021581ddc59728ae69f999ab610512da9188) anterior a las simulaciones. Cada escenario tiene 2.000 paneles independientes de 182 días, dos relojes diarios y cuatro activos por reloj. Las innovaciones de evento y control son independientes entre patas. El exceso comparte el evento con el neto. Escala basal por pata 120/√2 pb. Trasladar el evento por δ desplaza ambos estimandos en δ, preservando el error de cada réplica. Se reutiliza el panel para δ = 0, 10, 20 y el mínimo planificado. Comparaciones pareadas entre métodos y efectos.

Las primeras dos referencias comparten todo entre activos. La segunda reparte varianza 90/9/1 entre reloj, día y semana. En las restantes, un factor contemporáneo aporta 60 % y el componente propio 40 %. Se varía una característica sobre esa base. AR(1) con ρ = 0,6 empieza estacionario. El solapamiento suma ocho innovaciones consecutivas y divide por √8, con correlación de primer rezago 7/8. La t de tres grados se normaliza antes de mezclar factores y tiene varianza finita. El cambio de escala usa 0,5 y 1,5 por mitades. La deriva añade ±0,5 desviaciones comunes por pata con cambio diario del 3 %. Su media incondicional es cero aunque persista el signo durante una trayectoria. También eleva la varianza marginal.

Se aplica la media de los cuatro activos, luego los dos relojes y luego los días. Con datos balanceados equivale a ponderar cada reloj igual. Se comparan tres intervalos marginales del 90 %.

- **Plan** usa el ancho z₀․₉₅ σ/√n efectivo. En el calendario artificial las funciones originales de CML y OI coinciden con 364/1,22 = 298,36 relojes efectivos. Para el segundo planificador se usan controles desplazados cuatro semanas y RMS fija de 30 pb. La simulación representa innovaciones independientes en cada pata, sin reutilizar precios de esas fechas.
- **Ingenuo** usa 1.456 observaciones independientes. Control negativo deliberado. Con factor común de 60 %, la varianza de la media transversal es 0,70 veces la individual, mientras el cálculo ingenuo supone 0,25.
- **MBB7** usa los percentiles 5 y 95 de 499 medias por panel. Bloques móviles no circulares de siete días con truncamiento final e índices comunes. Se comprueban contra el remuestreador original. Este ensayo reproduce el mecanismo para medias balanceadas. No replica las predicciones, ratios con días vacíos, tamaños irregulares ni las 10.000 réplicas de estudios concretos.

**Error de decisión.** Un límite inferior positivo tiene objetivo unilateral de 5 % con efecto nulo. Si se requieren ambos límites, bajo nula global el falso positivo es la intersección. Bajo nula parcial, con el otro estimando inequívocamente positivo, el error se aproxima al marginal del estimando nulo. Por eso se publican los dos marginales. La unión mide el riesgo de declarar cualquiera favorable. La cobertura conjunta de dos IC marginales del 90 % no tiene objetivo automático del 90 %.

## Resultados del plan normal

Porcentajes, salvo la última columna en pb. FP es el error unilateral. La potencia exige ambos límites positivos frente a cero. El efecto común planificado para 80 % es **17,87 pb**.

| Proceso | FP neto | FP exceso | Ambos FP | Alguno FP | Cobertura exceso | Potencia +10 | +20 | +17,87 | MDE empírico [banda] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Reloj común | 3,00 | 3,80 | 1,30 | 5,50 | 93,05 | 36,55 | 92,50 | 85,05 | 16,81 [16,44–17,15] |
| Día y semana | 5,05 | 5,25 | 2,00 | 8,30 | 90,15 | 40,00 | 89,45 | 82,90 | 17,17 [16,69–17,62] |
| Factor común | 1,40 | 1,50 | 0,40 | 2,50 | 96,95 | 37,45 | 94,80 | 88,80 | 15,86 [15,62–16,25] |
| AR(1) | 12,20 | 13,10 | 6,70 | 18,60 | 73,10 | 36,95 | 77,90 | 70,50 | 20,60 [20,12–21,18] |
| Solapamiento | 22,85 | 20,80 | 12,80 | 30,85 | 55,60 | 36,55 | 67,00 | 61,00 | 25,21 [24,26–26,12] |
| t₃ | 1,35 | 1,05 | 0,35 | 2,05 | 97,60 | 36,85 | 94,80 | 88,45 | 15,99 [15,72–16,38] |
| Escala cambiante | 2,70 | 2,95 | 0,90 | 4,75 | 94,65 | 38,05 | 93,40 | 86,70 | 16,44 [16,11–16,78] |
| Deriva persistente | 32,60 | 31,55 | 21,40 | 42,75 | 35,60 | 36,35 | 56,45 | 51,85 | 35,27 [33,78–36,88] |

Para cada proporción, sufijos `_lo` y `_hi` dan Wilson al 95 %. Ejemplos del FP del exceso con día y semana, 4,36–6,32 %, y con solapamiento, 19,08–22,63 %. Cada MDE empírico toma el percentil 80 superior de max(−L neto, −L exceso), con banda por rangos 0,8 ± 1,96√(0,16/2000). Con desigualdad estricta y cuantiles discretos es una aproximación. Los intervalos son puntuales y solo cuantifican error Monte Carlo condicional al generador. No cubren incertidumbre de especificación ni son bandas simultáneas de las tablas.

**Conservadurismo excesivo en algunos diseños.** En el factor común sin persistencia, pagar por correlación transversal perfecta y por agrupación temporal sobredimensiona la incertidumbre. Con día y semana la cota conjunta a +10 es 7,06 % frente a 40 % simulado y a +20 es 88,38 % frente a 89,45 %. La desigualdad de unión es válida con potencias marginales correctas, pero puede ser muy holgada. El resultado de t₃ también incorpora diversificación parcial. Sería incorrecto atribuirlo solo a las colas.

**Insuficiente con memoria.** El ingenuo llega a 23,35 % de FP del exceso incluso bajo el reparto 90/9/1. Con solapamiento, MBB7 reduce el 20,80 % del plan a 7,75 %, pero su cobertura queda en 83,55 %. Con deriva registra 23,85 % de FP, 51,40 % de cobertura y 14,70 % de aprobaciones falsas de ambos. Un error global conjunto por debajo de 5 % tampoco garantiza validez bajo nulas parciales. La aparente potencia de un método que falla tamaño no justifica adoptarlo. No se eligió otro bloque después de ver los resultados.

## Research Feasibility Engine

Se reutilizó [simulate](../src/quant_backtest/feasibility_power.py) con trimestres equiponderados, 28 × 60 pares artificiales, un par por día en 12 semanas de cinco días por trimestre. El simulador trabaja con sumas de pesos cuadrados. Compara medias con 2,5 errores estándar entre trimestres. Objetivos de 0.6.0 de cobertura conjunta ≥94 %, error de al menos un rechazo ≤6 % y potencia conjunta ≥80 %. Se usaron 5.000 paneles de diseño y 5.000 de verificación por escenario. La segunda semilla verifica la potencia al MDE de la primera.

| Escenario | Pares efectivos estimados | Cobertura conjunta | Algún FP | Potencia +10 | MDE pb | Potencia de verificación |
|---|---:|---:|---:|---:|---:|---:|
| IID | 1.643 | 96,70 % | 1,56 % | 81,36 % | 9,86 | 79,92 % |
| Día | 1.677 | 96,74 % | 1,80 % | 79,92 % | 10,02 | 81,24 % |
| Semana | 682 | 96,82 % | 1,48 % | 36,48 % | 15,51 | 81,62 % |
| Escala | 1.237 | 97,40 % | 1,30 % | 64,34 % | 11,73 | 80,74 % |
| Deriva trimestral | 638 | 84,50 % | 7,48 % | 58,50 % | 12,92 | 80,50 % |

Los pares efectivos se estiman por 120² dividido por la varianza simulada de la media del exceso. Con un par diario, IID y día tienen igual distribución. Que caigan a lados distintos de 80 % ilustra el error de simulación. La verificación al MDE semanal obtuvo 80,52–82,67 % condicional al MDE estimado. No se incluye ahí la incertidumbre de estimarlo con la primera semilla. El error familiar persistente fue 6,78–8,24 %. La deriva del motor comparte ±10 pb trimestrales con cambio de signo de 20 %, distinta de la diaria anterior. El multiplicador es prudente en los cuatro primeros diseños e insuficiente en el persistente. Mayor densidad de pares no crea trimestres independientes.

## Qué se conserva y qué debe probarse en el futuro

1. [0.4.0](informe-0.4.0.md) calentó 250 velas contiguas y reinició en efectivo dos ventanas walk-forward de 2024. Evita arrastre de posiciones pero cambia la condición inicial y reutiliza datos vistos. La prueba del máximo centrado por ventana con índices alineados y Holm para cinco máximos respeta la familia declarada. En [0.4.1](informe-0.4.1.md) hubo además doce rangos en un diagnóstico posterior, separado.
2. En la calibración original de 0.4.1, 500 repeticiones de 182 días y 999 remuestreos con bloque 10 dieron cobertura marginal de 91,8 % y 86,6 % frente al 95 % en IID y AR. Potencia a +10 pb de 44,2 % y 23,2 %. En cinco ventanas con cuatro alternativas correlacionadas por ventana, el error sin ajuste fue 24,8 % y 37,6 %. Holm y máximo ×5 bajaron a 5,4 % y 12 %. Coinciden para algún rechazo bajo nula completa. Holm permite dependencia entre contrastes con valores p válidos. No repara valores p mal calibrados.
3. [0.5.0](informe-0.5.0.md) ya mostró en 5.000 paneles que 2.940 pares podían dar 86,34 % de potencia IID y 16,64 % con deriva. [0.6.0](informe-0.6.0.md) conserva trimestres vacíos en el calendario pero estima medias en los ocupados y separa semanas cortadas por trimestre. Sus 5.050 pares horarios equivalían a 886,48 bajo el escenario semanal, 47,78 % de potencia. Los 1.230 de compresión a 398,17 y 18,78 %. La comparación por pares puede reducir ruido compartido o añadir ruido y sesgo si los controles difieren.
4. [CML-01](protocolo-0.21.0.md) aplicó n²/(0,90n + 0,09Σd² + 0,01Σw²) con recuentos diarios y semanales. Pasó de 2.243 relojes a 1.119,34 y de 6,52 a 9,23 pb de MDE. El 86,27 % previsto se refiere a dos contrastes económicos. Quedaron fuera potencia del MSE, estabilidad y error del ajuste OLS, fijo en el bootstrap. No hay motivo para revisar C.
5. [OI-01](protocolo-0.22.0.md) pondera grupos y limita el efectivo diferencial también por agrupación de controles. Sobre 233 grupos, n efectivo 216,48 y 212,39. Escalas de diseño 278,94 y 386,68 pb por RMS horaria escalada por √8 y suma de varianzas sin covarianza. Persistencia puede elevar la escala y covarianza positiva reducir el ruido diferencial. La cota conjunta cero no implica potencia real nula. Incluso con independencia entre grupos el marginal del exceso era 19,62 % y el MDE común 65,47 pb. Bajo dependencia, 18,64 % y 68,42 pb. Se conserva B sin consultar etiquetas.
6. En protocolos nuevos, simular la unidad exacta de decisión, el emparejamiento, la pérdida de cobertura, la superposición y el ajuste predictivo cuando corresponda. Predefinir escenarios de dispersión mayor y menor, dependencia y nulas parciales. Si el error, la cobertura o la incertidumbre del cálculo no permiten certificar la puerta, pausar. Ninguna modificación se aplica al pasado.

### Inventario complementario de pruebas de robustez

| Estudio | Variantes y unidad de inferencia | Limitación |
|---|---|---|
| 0.4.0–0.4.1 | Bloques 5/10/20 días, principal 10. Media y Sharpe, máximo conjunto y Holm. Retirar las mayores 1/3/5/10 ganancias o repetir la peor racha | El tamaño efectivo por autocovarianzas con pesos triangulares y tope en n fue 149,7–184 días en 0.4.0. Solo caben 18 bloques completos de diez días por semestre. El cálculo depende del truncamiento |
| 0.5.0 | Siete medias anuales equiponderadas, t con seis grados de libertad y multiplicador 3,143. Independencia, shock común, autocorrelación, escala y deriva | Sin las siete medias no se ejecutó el contraste. Los shocks comunes redujeron la potencia sintética a 67,06 %, el cambio de escala a 57,68 % |
| 0.6.0 | Además del calendario observado, 4/13/26/52/104/208/416/832 pares por trimestre en cinco escenarios | Ningún tamaño superó todas las puertas. Con 23.296 pares el mínimo de potencia entre escenarios fue 43,7 % |
| 0.10.0–0.13.0 | Meses con activos comunes, ventanas secundarias y cortes por instrumento. En FRC-01 cuatro contrastes con IC 98,75 %. CSM remuestrea meses de origen. CAR remuestrea los 24 meses sobre el promedio diario BTC/ETH | Pocos meses con extremos y marcas. Una media de retornos diarios remuestreados no verifica solvencia intradía ni reproduce el camino de margen |
| 0.15.0–0.16.0 | OFA sin pares. FPR con bloques semanales conjuntos, ajuste previo congelado y seis fases de 14.875 filas sin solapamiento dentro de fase y contrato | Las fases se solapan entre sí. Hay 17.850 instantes y solo 62 fechas en la evaluación. Los intervalos son condicionales al ajuste |
| 0.21.0–0.22.0 | Bootstrap de siete días de panel, 10.000 réplicas. CML compara cero, retorno propio, rezago, escala y rango, momentum, otros tres destinos y por último BTC. OI evalúa frecuencia y retraso adicional de una hora | El bloque fijo no asegura tamaño correcto. En OI el bootstrap no estima rentabilidades. Sus controles se eligieron sin usar etiquetas |

## Reproducción local

Desde la raíz con el intérprete del proyecto, sin red. Usar directorios nuevos para los resultados. El gráfico de reutilización lee la matriz curada y el de calibración los CSV publicados.

```powershell
python -m research.calibrate_0230 "$env:TEMP/qb023-cal"
python -m research.figures_0230 "$env:TEMP/qb023-svg"
python -m pytest
```

[Implementación](../research/calibrate_0230.py) y [gráficos](../research/figures_0230.py). Python 3.11.8, NumPy 2.4.6 y pandas 3.1.2 en la corrida registrada. La reproducibilidad binaria se verificó en ese entorno. No se requiere el archivo local de históricos para simular.
