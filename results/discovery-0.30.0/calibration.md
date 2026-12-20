# Dictamen del diagnóstico ficticio de ASD-04

**20 de diciembre de 2026 UTC. Integridad del diagnóstico aprobada, calibración estadística reducida e inconclusa.** Se completaron las 18 trayectorias del [registro previo](https://github.com/Muriciod/quant-backtest/commit/6dc8a7d58e06f225af950ac23f30e7c5e9c1a0b6), dos por escenario. Ninguna se sustituyó o excluyó. Este dictamen se limita a los [generadores y presupuesto reducidos](../../docs/alpha-calibration.md). La aplicación de 8 h requiere las demás verificaciones técnicas y la acción del titular. Sigue cerrada la confirmación.

## Resultado de la cadena adaptativa

Cada mercado tiene cinco activos, 63 días, tres cortes, tres interiores de ocho días y un exterior posterior de ocho días por corte. Los 12 primeros ensayos por corte cubren un subconjunto de los 70 estratos. El segundo lote de ocho usa sus resultados. Las estrategias compiten con efectivo, tras costos, actividad, concentración, estabilidad y riesgo. Solo se simula el exterior de cada selección y sus controles. Nunca se usa un resultado exterior para guiar propuestas o elegir.

| Escenario | Campañas candidatas / 2 | Con algún corte favorable / 2 | Cortes favorables / 6 | Cortes en efectivo / 6 | Oráculo con neto adverso positivo / 6 |
|---|---:|---:|---:|---:|---:|
| Ruido independiente | 0 | 0 | 0 | 6 | 0 |
| Factor común | 0 | 0 | 0 | 6 | 0 |
| Colas pesadas y cambio de escala | 0 | 0 | 0 | 6 | 0 |
| Escala dependiente y etiquetas solapadas | 0 | 0 | 0 | 6 | 0 |
| Deriva inferior a costos | 0 | 0 | 0 | 6 | 0 |
| Señal larga | 2 | 2 | 6 | 0 | 6 |
| Señal corta | 2 | 2 | 6 | 0 | 6 |
| Señal solo en el primer instrumento | 0 | 2 | 2 | 3 | 6 |
| Degradación tras el primer exterior | 0 | 2 | 2 | 1 | 2 |

Los cinco generadores nulos produjeron cero candidaturas en diez campañas y 30 decisiones de efectivo. En estas pruebas el oráculo causal se abstuvo también. En los pulsos de ±40 pb/h de todos los instrumentos el oráculo tuvo 390 cierres largos y 390 cortos respectivamente y retornos medios adversos de +5,35 % y +4,62 % por cuenta. El algoritmo recuperó 4 de 4 señales generalizadas. En las dos localizadas perdió ambas oportunidades de candidatura aunque el oráculo obtuvo +0,84 % medio adverso. El primer activo aportó +83,34 y +62,25 USDT sumando las tres cuentas de cada trayectoria adaptativa, con uno y dos cortes en efectivo respectivamente. El cambio de régimen rindió un corte favorable inicial por trayectoria y ninguna candidatura. La magnitud de estos pulsos es artificial y el calendario de la señal está correlacionado con la base de marca. No representamos con ello condiciones de mercado o probabilidades de éxito realistas.

## Comparación emparejada

Los brazos fijos comparten 648 evaluaciones de reglas V2 y difieren en los filtros, puntaje y decisión de V1 o V2. Se reproduce el criterio de V1 aplicado a esa gramática común, conservando el costo de complejidad de la propuesta V2. El tercer brazo dispone además de 432 propuestas adaptativas. Una misma trayectoria se comparte entre procedimientos.

| Medida | Criterio V1, 12 por corte | Criterio V2, 12 por corte | V2 adaptativo, 20 por corte |
|---|---:|---:|---:|
| Elegibles interiores | 95/648 | 98/648 | 173/1.080 |
| Firmas base repetidas dentro de corte | 264/648 | 264/648 | 423/1.080 |
| Efectivo exterior | 25/54 | 34/54 | 34/54 |
| Frenos exteriores base o adverso | 0/54 | 0/54 | 0/54 |
| Algún corte favorable bajo nula | 1/10 | 0/10 | 0/10 |
| Límite inferior de retorno diario positivo bajo nula | 1/30 | 0/30 | 0/30 |
| Falsos candidatos completos | 0/10 | 0/10 | 0/10 |
| Señales recuperadas, largas, cortas y localizadas | 4/6 | 4/6 | 4/6 |
| Falsos negativos en estas alternativas | 2/6 | 2/6 | 2/6 |
| Declaraciones sobre alternativas / declaraciones totales | 4/4 | 4/4 | 4/4 |
| Candidaturas con degradación | 0/2 | 0/2 | 0/2 |

El criterio V2 cambió 11 de las 54 elecciones con propuestas fijas. La adaptación cambió 8 de 54 frente al V2 fijo. No aumentó el número de aciertos conjuntos. Las firmas idénticas se cuentan dentro de un corte y trayectoria, incluidos recorridos vacíos. Se verificó en el momento de la poda que los 620 casos cumplían un veto necesario en la primera ventana. Cero reglas elegibles V2 se pierden por esa poda lógica. Eso no implica que los filtros sean potentes. La decisión no acredita control de prueba múltiple ni la cobertura de intervalos condicionales. Las bandas temporales estiman cambios diarios respecto del capital inicial con cinco días por bloque. La ventana de ocho días es muy corta y solo admite además la sensibilidad de dos días.

Por escenario, 0/2 da intervalo binomial exacto bilateral marginal del 95 % de 0 a 84,19 % y límite unilateral de 77,64 %. Para 2/2 el bilateral va de 15,81 a 100 %. El error estándar Monte Carlo estabilizado es 26,35 puntos porcentuales en ambos extremos. Los recuentos combinados son descriptivos. Los escenarios no son intercambiables y los procedimientos comparten semillas. No se resuelve el objetivo de 5 % de error ni el de 80 % de potencia. Queda pendiente otra calibración con la escala, datos ficticios de duración completa, decisiones y presupuesto del diseño profundo, bajo registro específico.

## Ejecución y verificación

[Archivo íntegro](calibration.json) de 124.452 bytes, SHA-256 `b0d0a232231bb9e6aadd159fb4377ee89454120767cf5664e8a38cc7a8ecb50c`. El [ejecutor](../../qa/alpha_calibration.py) se invocó con `python -m qa.alpha_calibration results/discovery-0.30.0/calibration.json` desde el entorno del proyecto. La salida exige un nombre nuevo. Cada fila conserva escenario, semilla, huellas de entradas, propuestas y prefijos interiores por corte, selecciones y huellas de exteriores, pérdidas, oráculo y contadores. [Pruebas](../../tests/test_alpha_calibration.py) verifican sin repetir la campaña las 18 identidades, sus denominadores y la agregación. Las simulaciones unitarias usan una semilla ajena.

Se midieron 85,641 s de pared, 85,313 s CPU y 238.559.232 bytes de pico residente en un proceso con un hilo numérico. El reloj de pared va desde la entrada en el ejecutor hasta la preparación de la salida, sin el costo previo de importar módulos ni escribir el último JSON. Los lotes comunes y la comparación consumieron 34,703 s de CPU y los lotes adaptativos adicionales 23,047 s. La diferencia incluye generación, controles, exteriores, auditoría y agregación. No se atribuye todo el costo común a cada brazo. Hubo 1.080 ensayos, 620 podas, 460 completos, 1.566 ajustes efectivos, 1.052.255 predicciones crudas calculadas y 153 reutilizaciones de matrices. Se contabilizaron 5.374 simulaciones incluyendo controles, oráculo y exteriores compartidos una sola vez. El procedimiento profundo no se midió en estas trayectorias.

Huellas SHA-256 de los módulos de desarrollo al ejecutar el diagnóstico, cotejadas al término.

| Archivo en `quant_terminal/discovery/alpha` | SHA-256 |
|---|---|
| `calibration.py` | `4bbd0be00f349b45c88541cefbe426bddab18e9cc07004328a629351be69ad4f` |
| `search.py` | `10cfff43ac7f904477af35dc279d926aa3d23cb1ee112863754f757d975389ff` |
| `panel.py` | `1ea9138722498c0af441041a7cd9254e8b06dd13d8b4fa63520bb234d222c5f2` |
| `economy.py` | `ba9a0dc7adf3b4c77bb6ba62a787832c0dab05cf8c7995e33f509b26816af9fa` |
