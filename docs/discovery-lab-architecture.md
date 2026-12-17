# Arquitectura de Discovery Lab · 0.27.0

[Registro previo](protocolo-asd-01.md) · [Política de investigación](research-policy.md) · [Arquitectura separada del agente](ai-trader-architecture.md)

## Alcance y componentes reutilizados

El laboratorio es local, offline y exclusivamente exploratorio. Las entradas que acepta se enumeran en [config.py](../quant_terminal/discovery/config.py). La receta **ASD-01** queda cerrada a los dos activos spot y el calendario de 2022. El laboratorio sintético permite variar semilla, escenario, símbolos ficticios, intervalo, grupos de variables, modelo, objetivo, horizonte y presupuesto. Ninguna ruta de configuración ejecuta texto ni carga un modelo externo.

| Componente auditado | Uso y límite |
|---|---|
| Datos y Market Scanner | [data.py del motor](../src/quant_backtest/data.py) analiza los mismos bytes verificados por SHA-256. Se reutilizan `MarketData`, `Candle`, `parse_interval` y la comprobación de ruta local del catálogo spot. El escáner del agente exige su propio arranque, cinco mercados y un minuto sintético. El panel del laboratorio exige en cambio la coincidencia íntegra del calendario por activo antes de la primera variable. |
| Feature Engine y walk-forward | Se reutilizan `Donchian.observe` y `Structure.update`. El calentamiento causal se conserva en las observaciones y la cuenta empieza vacía en cada ventana. `warm_indicators` prepara estrategias que reciben una vela por vez. El panel de aprendizaje necesita, además, etiquetas con dos extremos y ajuste supervisado purgado. |
| Motor de backtesting, costos y riesgo | [economy.py](../quant_terminal/discovery/economy.py) envía `Signal` en `on_close` a `run_backtest`. El motor decide el intento posterior, aplica `ExecutionCosts`, verifica saldo, lleva `Portfolio` y liquida en Decimal. El adaptador limita la exposición, añade demora y liquidez y bloquea ante caída por cuenta. `LinearPosition` seguiría requiriendo marcas y financiación de perpetuos. No se aplica al contado. |
| Trade Journal y Performance Analytics | El diario del agente registra decisiones por minuto y tiene semántica de posiciones abiertas. El laboratorio conserva resultados por configuración y ventana, con la misma disciplina transaccional y salidas locales. `equity_risk` extrae de `calculate_metrics` la misma fórmula de Sharpe y caída para la suma de cuentas segregadas. No se suman cantidades de monedas distintas. |
| Inferencia e interfaz | Bloques de `quant_backtest.bootstrap` para diagnósticos sintéticos. Puente de operaciones enumeradas, modos, preferencias, glosario y lienzos de la terminal. Sin servidor, servicios externos, capturas o integración operativa. |

## Evaluación técnica del 17 de diciembre de 2026

Se contrastaron documentación primaria, metadatos de las versiones citadas en PyPI y las ruedas de CPython 3.11 Windows x64. Context7 sirvió para revisar el ajuste con escalado local, la generación reproducible, la paralelización, SQLite y el arranque empaquetado. Las licencias se consignan como metadatos técnicos. La comprobación de una rueda disponible no equivale a una prueba de ejecución congelada.

| Candidato y licencia | Compatibilidad, coste de distribución y decisión |
|---|---|
| [scikit-learn 1.8.0](https://pypi.org/project/scikit-learn/1.8.0/) · BSD-3-Clause | Rueda cp311 x64. Una API cubre [logística](https://scikit-learn.org/1.8/modules/generated/sklearn.linear_model.LogisticRegression.html), Ridge, árboles y [boosting](https://scikit-learn.org/1.8/modules/generated/sklearn.ensemble.GradientBoostingClassifier.html) de poca profundidad. Elegida. Implica incluir las extensiones nativas y [SciPy 1.17.1](https://pypi.org/project/scipy/1.17.1/) (BSD y avisos de terceros). |
| [LightGBM 4.7.0](https://pypi.org/project/lightgbm/4.7.0/) · [MIT](https://github.com/lightgbm-org/LightGBM) | Python ≥3.10, rueda x64 y [biblioteca nativa](https://lightgbm.readthedocs.io/en/latest/Installation-Guide.html). Otra DLL y control de hilos para una búsqueda pequeña que ya cubre scikit-learn. |
| [XGBoost 3.4.1](https://pypi.org/project/xgboost/3.4.1/) · Apache-2.0 | La versión consultada requiere Python ≥3.12 y [runtime de Visual C++](https://xgboost.readthedocs.io/en/stable/install.html). No se cambia el intérprete ni se añade otra distribución de boosting. |
| [Optuna 5.1.0](https://pypi.org/project/optuna/5.1.0/) · MIT | Compatible con 3.11. Interesante para espacios grandes. Su [FAQ](https://optuna.readthedocs.io/en/stable/faq.html#how-can-i-obtain-reproducible-optimization-results) advierte del no determinismo en búsquedas paralelas. La grilla completa es pequeña, cerrada y ordenada antes del ajuste. Se evita introducir dependencias de persistencia adicionales y el orden de llegada de los ensayos carece de efecto. |
| [Polars 2.2.0](https://docs.pola.rs/user-guide/installation/) · MIT, [DuckDB 2.0.1](https://pypi.org/project/duckdb/2.0.1/) · MIT, [PyArrow 26.0.1](https://arrow.apache.org/docs/python/install.html) · Apache-2.0 | Ruedas x64 compatibles con 3.11. Las bibliotecas nativas y los derivados columnares aportarían más en consultas de gran tamaño como las de la [auditoría de 0.20.0](tooling-audit.md). Aquí se leen dos archivos acotados. PyArrow sigue como extra del benchmark. |
| [Joblib 1.5.3](https://pypi.org/project/joblib/1.5.3/) y [threadpoolctl 3.6.0](https://github.com/joblib/threadpoolctl) · BSD-3-Clause | Dependencias de scikit-learn compatibles con 3.11. Evitar un segundo nivel de [paralelismo](https://joblib.readthedocs.io/en/stable/user_guide/parallel.html). Las configuraciones independientes usan procesos de Python. Se controla BLAS y OpenMP en cada trabajador. |
| [SHAP 0.54.1](https://pypi.org/project/shap/0.54.1/) · MIT y [LIME 0.2.0.1](https://github.com/marcotcr/lime) · BSD-2-Clause | El primero requiere 3.12 en esa versión y combina extensiones con supuestos sobre [dependencia de observables](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html). LIME admite 3.11 por metadatos pero la versión consultada se distribuye como fuente. Sus perturbaciones locales podrían romper la estructura temporal. Se usan estadísticas internas del ajuste, sin binarios adicionales. |

Se incorporan las cuatro dependencias faltantes del entorno de [compilación](../quant_terminal/requirements-build.txt). No se instala software al abrir la aplicación. Los modelos se entrenan en memoria. El protocolo, las versiones y las huellas permiten repetir el ajuste en vez de importar objetos serializados.

## Diccionario de observables

[Implementación](../quant_terminal/discovery/data.py). Cada índice i denota una vela cerrada. Todo valor está disponible al cierre i+1, en UTC. El mercado es spot en ASD-01 o completamente sintético. Las ventanas se expresan en barras. Para que todas las configuraciones compartan soporte se omiten 24 filas previas, aun cuando una variable se pueda calcular antes. Sin imputación, relleno, extrapolación ni estadísticas globales. Falta de bloque completo, valor no finito o denominador inválido interrumpen la investigación. No se incorpora el precio de ejecución futuro. En el histórico hay una espera de una hora adicional por incertidumbre de recepción.

| Nombre | Fórmula, fuente y unidad | Historia mínima y riesgo temporal |
|---|---|---|
| `log1`, `log6` | 10.000 ln(Cᵢ/Cᵢ₋ₖ), cierre, pb | 1 o 6 barras previas. No adelantar el cierre |
| `range12` | (Cᵢ−mín. L)/(máx. H−mín. L), OHLC, razón | 12 anteriores. El máximo y mínimo excluyen la actual |
| `rms24` | Raíz de la media de los cuadrados de 24 log1, pb | 24 previas, incluye el retorno recién cerrado. Prohibido centrar la ventana |
| `volume24` | Volumen base actual / media de 24 previos, razón | 24 anteriores. La referencia excluye la actual |
| `sin`, `cos` | Seno y coseno de 2π × hora UTC entera de cierre / 24, adimensionales | Calendario conocido, sin requerir precios ni promedios de sesiones futuras |
| `body` | 10.000 × (Cᵢ/Oᵢ−1), pb | Solo al cierre. Exclusiva del ejercicio sintético |
| `atr14` | 10.000 × media de 14 rangos verdaderos / cierre, pb | 14 previas para extremos y último cierre previo. Exclusiva de sintéticos |
| `trend` | Dirección −1, 0 o +1 de la última ruptura confirmada de `Structure` | Pivote de ancho dos, mínimo cinco observaciones, neutral hasta ruptura. No se retrotrae al pivote. Sintética |
| `relative`, `dispersion` | log6 menos su media transversal y desviación poblacional entre activos, pb | 6 previas y cierres simultáneos de al menos dos activos. Solo sintéticos alineados |

### Otras familias consideradas

Cuerpo, mechas, aceleración, posición, distancias a extremos, medias y canales comparten precio y rango. Volatilidad móvil, expansión, percentiles y contracción solapan la información de RMS. Se excluyen más transformaciones y umbrales para limitar variantes. Se conservan separadas las reglas archivadas de RSI, MACD, EMA, Bollinger y Donchian. Medir un rango previo no implica optimizar sus cruces. VWAP, barridos y pivotes ya tienen código en el motor. ADX, rotación por sesión y correlaciones adicionales aumentarían el espacio sin una comparación registrada. Se evita mezclar volumen agresor con intención, profundidad o liquidaciones. Delta, CVD, spread observado, OBI, footprint y POC no tienen cobertura continua apta en este panel. Funding, basis, marca e índice son de otro instrumento. La sincronía transversal exige calendario común, sin propagar el último valor.

### Objetivos y ajuste

Solo **dirección** en ASD-01. En el ejercicio sintético también se permite clasificar un movimiento superior a 32,05 pb (aproximación de equilibrio) o estimar el retorno simple futuro en pb mediante Ridge, con α de 1 o 10 y umbrales de 45 u 80 pb. Para clasificación se ofrece además árbol de profundidad 1 o 2 y hoja mínima 24. Los empates de dirección son cero. El precio actual no es el de entrada. Las variantes de ejercicio admiten tenencias de 2, 4 o 6 barras. El objetivo se fija antes de iniciar. Clasificar cortos exigiría otro instrumento y predecir el primer toque de barreras requiere resolver el orden intravela. No se infiere ese orden de OHLC.

Los grupos se declaran de antemano. `StandardScaler` y cada estimador solo ajustan con el prefijo purgado de esa partición. Se verifica una reconstrucción de prefijo y se prohíbe la validación aleatoria de parada anticipada. Cada registro conserva muestras de ajuste, extremos de etiquetas, medias, escalas e importancias. Para lineales se guardan pesos e intercepto. Las barras de importancia corresponden a valores absolutos estandarizados o reducción de impureza normalizados. Pueden repartirse entre variables correlacionadas. No prueban causalidad ni utilidad fuera del ajuste. [Límites de interpretación](https://scikit-learn.org/stable/modules/permutation_importance.html).

Para dirección o costo se compara Brier contra 0,5, prevalencia del ajuste y 0,55/0,45 según el signo del último retorno. En regresión se informa error cuadrático medio en pb² frente a cero, media del ajuste y último log retorno. El acierto compara dirección a cero en regresión o probabilidad superior a 0,5 en clasificación. La comparación económica se consulta aparte. El [protocolo](protocolo-asd-01.md) especifica la selección anidada y los filtros, sin estimar una cantidad de ensayos independientes.
