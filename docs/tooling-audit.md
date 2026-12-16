# Auditoría de herramientas de Quant Backtest

15 de diciembre de 2026 · Base 0.19.0, `fa0b5db214a68d6c8bd091b442224a5aa2fe4b91` en `main`, verificada contra GitHub antes de trabajar.

Se incorporaron dos skills locales, un benchmark reproducible y Context7 para consultar documentación pública. La captura conserva el archivo JSONL Zstandard de 0.19.0. Los lectores columnares quedan como herramientas de laboratorio, sin dependencias nuevas en `pyproject.toml`. L2I-01 sigue en piloto técnico y 2025 permanece reservado. Los protocolos, estudios, datos y resultados archivados se conservan íntegros.

## Inventario y cuellos de botella

- El motor OHLCV procesa la apertura, las órdenes pendientes y el cierre en secuencia, con contabilidad `Decimal`. La ingestión y las métricas usan NumPy y Pandas. Walk-forward, bootstrap, Holm, controles y verificaciones independientes ya tienen implementación y pruebas propias. [Guía técnica](../TECHNICAL_GUIDE.md#arquitectura) · [`AGENTS`](../AGENTS.md) · [Protocolo estadístico](protocolo-0.4.0.md).
- El libro histórico (`src/quant_backtest/l2.py`) es independiente de la captura pública bajo `research/live*.py`. Los adaptadores sincronizan snapshots y lotes USDⓈ-M, verifican la continuidad y exportan cortes de investigación. Las decisiones de factibilidad siguen el calendario prospectivo, el presupuesto, la cobertura y el control de reloj. [Hoja de ruta](../ROADMAP.md#0200--factibilidad-antes-de-inferencia) · [Protocolo prospectivo](protocolo-0.18.0.md).
- El entorno del proyecto tiene Python 3.11.8, NumPy 2.4.6, Pandas 3.1.2, pytest 9.2.0, websockets 16.1.1, psutil 7.2.2, zstandard 0.26.0 y PyArrow 26.0.1. PyArrow ya figura en el extra `benchmark`. El metadato editable de `.venv` al inventariar decía 0.16.0. Se ejecutaron las pruebas desde el árbol 0.19.0 y las mediciones apuntaron explícitamente a `src` con un entorno aislado. [Dependencias declaradas](../pyproject.toml).
- 0.19.0 cerró bloques Zstandard verificables, separó FULL de RESEARCH, resolvió empates UTC mediante secuencia nativa y añadió controles de reloj y continuidad. BookTicker concentra el volumen FULL y los deltas dominan RESEARCH. El informe registró desfases de aproximadamente 873–880 ms en el último control y proyectó unos 341 GB para 181 días RESEARCH al ritmo de referencia, antes de margen y copias. Esas cifras provienen de pilotos de segundos. El piloto de 24 horas sigue pendiente de reloj, presupuesto y autorización. [Informe 0.19.0](informe-0.19.0.md#recursos).
- El entorno ya ofrece Ponytail, Superpowers 7.1.0, skill-creator y utilidades generales de documentación. En el clon no había skills propios. En el registro local de Codex figuraban `cua_repl`, `node_repl` y `godot-ai` habilitados y `codex_app` deshabilitado en la CLI. Los conectores del entorno no intervienen en el experimento.

## Skills incorporados y descartados

Los dos skills se redactaron a partir de protocolos y pruebas del proyecto y se validaron con skill-creator. [`quant-research-audit`](../.agents/skills/quant-research-audit/SKILL.md) cubre disponibilidad temporal, linaje, controles, multiplicidad y evidencia de réplica. [`l2-data-integrity`](../.agents/skills/l2-data-integrity/SKILL.md) cubre sincronización, relojes, continuidad, almacenamiento y equivalencia de replay. El alcance y las decisiones científicas se rigen por `AGENTS.md` y los protocolos registrados.

Se inspeccionaron los cuerpos de los skills, recursos, CLIs, importaciones y licencias de los candidatos en los árboles fijados abajo. La revisión fue estática. El formato `SKILL.md` es compatible con Codex. Los comandos específicos del host, las dependencias de sus scripts y las convenciones científicas requieren evaluación aparte. La fecha indica el último push observado en GitHub, como señal de mantenimiento.

| Repositorio y revisión | Licencia y mantenimiento | Compatibilidad y decisión |
| --- | --- | --- |
| [artheras/skills](https://github.com/artheras/skills/tree/4dd54a40b98e94046c82506cb2559351999686ce) · catálogo 0.11.0 | Apache-2.0 · 11 dic 2026 | Con `agents/openai.yaml`, referencias, políticas y tests de scripts. Los helpers invocables en Python ≥3.10 usan NumPy/Pandas y SciPy según el gate. Los comandos de Aria y sus políticas requieren su propio host. Se usó como referencia metodológica. |
| [agiprolabs/claude-trading-skills](https://github.com/agiprolabs/claude-trading-skills/tree/981e1d736cdc02bdc1c55c74ec9224e956414706) · sin release publicada | MIT · 3 sep 2026 | Markdown portable. Los helpers revisados abarcan biblioteca estándar, NumPy/Pandas y, según el skill, SciPy o scikit-learn. Se omitieron los paquetes y scripts externos. |
| [wshobson/agents](https://github.com/wshobson/agents/tree/ec7a90c03fcb6a453bf79e14de611b23d04c1c53) · revisión fijada | MIT · 14 dic 2026 | El plugin `quantitative-trading` tiene manifiesto Codex. `backtesting-frameworks` y `risk-metrics-calculation` ofrecen guías y ejemplos Python. Ya existen motor, walk-forward, costos y métricas adaptados al proyecto. |
| [obra/superpowers](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195) · v7.1.0 | MIT · 12 dic 2026 | El entorno ya ofrece la misma versión como plugin Codex. Se aplicaron sus comprobaciones de planificación y verificación sin duplicar la instalación. |

| Skill evaluado | Aporte y motivo para prescindir de la instalación |
| --- | --- |
| `point-in-time-research` | El script compara cuatro conjuntos de información y exige un calendario de sesiones en modo estricto. Su foco en fechas de publicación bursátil, versiones originales y próxima sesión aporta una lista de revisión. El skill local aplica esa revisión a recepción, disponibilidad, funding y ejecución continua de cripto. |
| `backtest-validation` | Incluye escalera de costos, IS/OOS, bootstrap estacionario y Deflated Sharpe. Las ventanas, costos, estimandos y remuestreo ya están congelados en los estudios correspondientes. |
| `factor-research` | Mide IC por rangos, deciles y persistencia de rangos mediante NumPy/Pandas. Ampliaría el trabajo hacia nuevas señales y comparaciones de factores. |
| `multiple-testing-correction` | Su script aplica Bonferroni y BH-FDR a una lista de contrastes y usa SciPy si está disponible. El protocolo local ya define pruebas globales dependientes, corrección Holm y familia completa. |
| `market-microstructure-traditional` | Sirve para consultar spread efectivo, shortfall e impacto. Sus scripts de spread y simulación de creación de mercado con NumPy/Pandas carecen de los controles de enlace y replay requeridos aquí. |
| `slippage-modeling` | Sus CLIs de costos y curvas se centran en AMM, comisiones DEX y MEV. L2I-01 requiere profundidad observada por lado, primer libro disponible y cantidades por nivel. |
| `feature-engineering` | Diseñado para ML. Sus scripts incluyen una vía opcional de consulta a Birdeye, selección y estimadores de scikit-learn. La auditoría solo verifica el linaje de los observables existentes. |
| `walk-forward-validation` | Trae ventanas rodantes o expansivas, purga, embargo, CPCV y diagnóstico de sobreajuste. El walk-forward del proyecto ya fija ventanas cronológicas, calentamiento contiguo, tramos e inferencia según protocolo. |

## MCP

- **Context7** quedó habilitado en la configuración global local de Codex 0.173.0 mediante `codex mcp add context7 --url https://mcp.context7.com/mcp`. Se usó el transporte remoto manual. El CLI ofreció OAuth y se detuvo ese inicio de sesión, ya que el acceso anónimo funcionó. `codex mcp get context7 --json` confirmó el registro sin cabeceras de autenticación. Una comprobación MCP directa verificó `initialize`, `tools/list`, `resolve-library-id` y `query-docs` consultando únicamente documentación pública de Arrow. El servidor informó 4.9.9 y el código publicado declara MIT. Una sesión nueva de Codex puede cargar el registro. Si el servicio cambia sus límites, `/mcp/oauth` y `codex mcp login context7` son opciones documentadas para una cuenta gratuita y requieren la decisión de su titular. [Context7 para Codex](https://context7.com/docs/clients/codex) · [Guía MCP de Codex](https://developers.openai.com/codex/mcp) · [Código y licencia](https://github.com/upstash/context7/tree/984d5013fe4aa06ba294718336ce03455527aa09).
- **MotherDuck MCP** v1.1.1, MIT, admite DuckDB local y MotherDuck remoto. El modo de lectura de la base local aún puede alcanzar rutas del sistema de archivos y cambiar ajustes de DuckDB. Para los derivados evaluados alcanza el acceso SQL desde Python a un archivo concreto. Se dejó sin instalar. [Configuración y límites](https://github.com/motherduckdb/mcp-server-motherduck/tree/v1.1.1#securing-for-production).

## Herramientas computacionales

| Herramienta | Versión y licencia | Evidencia y uso en el proyecto |
| --- | --- | --- |
| [Polars](https://github.com/pola-rs/polars/tree/py-2.2.0) | 2.2.0 · MIT | La consulta lazy/streaming puede proyectar columnas y filtrar sin materializar toda la entrada. Medido como lector de un Parquet común. El orden se hizo explícito porque algunas operaciones streaming pueden cambiarlo. [Guía 2.0](https://docs.pola.rs/releases/upgrade/2/). |
| [DuckDB](https://github.com/duckdb/duckdb/tree/v2.0.1) | 2.0.1 · MIT | SQL embebido para seleccionar datos de Parquet por columnas y predicados. Medido en una conexión local en memoria, con `ORDER BY ordinal`. Candidato para consultas recurrentes sobre derivados. |
| [Apache Arrow/PyArrow](https://github.com/apache/arrow/tree/apache-arrow-26.0.1) | 26.0.1 · Apache-2.0 | Escritura y verificación de Parquet Zstd 5 y lector de referencia. Seguimiento explícito de ordinal, timestamp entero y payload exacto. Ya es un extra opcional del proyecto. [Escritura Parquet](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.write_table.html). |
| [py-spy](https://github.com/benfred/py-spy/tree/v0.4.4) | 0.4.4 · MIT | Perfilador por muestreo externo. Funcionó con el intérprete CPython real del equipo y permitió atribuir muestras a decodificación y operaciones del libro. Queda para diagnóstico puntual. |

Se instalaron ruedas precompiladas de Polars, DuckDB, py-spy y PyYAML 6.0.5 (MIT, para validar los skills) solo en un entorno temporal fuera del proyecto. El extra de PyArrow y las dependencias vigentes bastan para reproducir la comparación de formatos anterior. No se incorporó código ni se ejecutaron instaladores de los repositorios de skills.

## Motores externos para validación independiente

| Proyecto y alcance evaluado | Posible uso y limitaciones |
| --- | --- |
| [HftBacktest](https://pypi.org/project/hftbacktest/2.4.4/) · Python 2.4.4, MIT, Python ≥3.11 | Primera opción para contrastar offline latencia de mercado, entrada y respuesta, colas y parciales. Tiene modelos conservadores y probabilísticos de posición en cola con L2. Comparar el primer libro elegible, consumo multinivel, tamaño insuficiente y parciales contra casos sintéticos precomputados. El replay mantiene fijo el mercado histórico y L2 agregado exige asumir la cola. NumPy `<2.3` en el manifiesto consultado de HftBacktest ya justifica aislarlo del NumPy 2.4.6 local. [Fills y cola](https://hftbacktest.readthedocs.io/en/latest/order_fill.html) · [Latencia](https://hftbacktest.readthedocs.io/en/latest/latency_models.html). |
| [NautilusTrader](https://github.com/nautechsystems/nautilus_trader/tree/v1.231.0) · 1.231.0, LGPL-3.0-or-later, Python 3.12–3.14 | Segundo contraste de replay, secuencia, temporizadores, órdenes parciales y consumo de niveles para slippage. En L2/L3 los precios recorridos provienen del libro. Los supuestos de relleno y consumo deben declararse al comparar. Tiene mayor costo de adaptación y requiere otra versión de Python. [Backtesting](https://nautilustrader.io/docs/latest/concepts/backtesting/) · [Modelos de fills](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-models/). |
| [Cryptofeed](https://github.com/bmoscon/cryptofeed/tree/v3.0.5) · 3.0.5, AGPL-3.0-or-later con término adicional en su licencia, Python ≥3.13 | Referencia para contrastar normalización y reconstrucción del feed y preservar tramas mediante pcap Zstd más metadatos. Su alcance es la captura y el replay del feed. El adaptador propio ya verifica secuencias y relojes USDⓈ-M. [Captura y replay](https://github.com/bmoscon/cryptofeed/tree/v3.0.5#data-capture-and-replay) · [Licencia](https://github.com/bmoscon/cryptofeed/blob/v3.0.5/LICENSE). |

Se evaluaron por documentación y manifiestos. Cualquier prueba posterior debería contrastar primero secuencia de eventos, decisiones de elegibilidad, precio, cantidad por nivel y remanente frente a fixtures, con ejecución offline. Conservar separados tiempo del exchange, de recepción y latencias simuladas. Los pilotos con reloj no apto no calibran latencia de ejecución ni impacto de mercado.

## Benchmarks locales

### Réplica de almacenamiento de 0.19.0

Se ejecutó [`research.benchmark_0190`](../research/benchmark_0190.py) sobre los mismos dos gzip de diciembre de 2026, sesión `73e1081f7d8642289762e3fd71b53500`. La réplica reprodujo los cuatro tamaños registrados. FULL coincidió con la secuencia original decodificada. RESEARCH coincidió con el filtro de referencia que retuvo 178 de 273.117 bookTicker. Ambos perfiles conservaron los 1.730 deltas y dos snapshots. Coincidieron los hashes publicados de los 180 cortes técnicos. [Evidencia original](informe-0.19.0.md#equivalencia).

| Formato probado sobre la misma entrada | Bytes | Cambio frente al gzip original |
| --- | ---: | ---: |
| Gzip 0.18.0 con metadatos | 8.055.316 | referencia |
| Parquet Zstd 5 del comparador existente, con pie interno | 5.508.555 | −31,62 % |
| FULL Zstandard con manifiestos | 5.125.967 | −36,37 % |
| RESEARCH Zstandard con manifiestos | 1.963.936 | −75,62 % |

Los tamaños comparan diseños concretos. FULL preserva los mensajes de aplicación con cierres incrementales, checksum y cadena SHA-256. El Parquet de la réplica aplana los ticker y guarda carga binaria en otros canales. RESEARCH reduce frecuencia de puntas. La diferencia de disco combina compresión y formatos y, en RESEARCH, muestreo explícito. Los picos de CPU y RAM observados durante capturas distintas en 0.19.0 no aíslan el efecto del formato.

### Consultas analíticas y replay

[`research.benchmark_tooling`](../research/benchmark_tooling.py) prepara dos Parquet con PyArrow, Zstd nivel 5 y grupos de 32.768 filas. Consulta los mismos archivos mediante cuatro lectores. En ambos casos selecciona por tipo y corte UTC, proyecta ordinal, recepción y valor y vuelve a ordenar por ordinal.

| Entrada | Filas de entrada | Bytes del Parquet común | Filas consultadas | SHA-256 del resultado ordenado |
| --- | ---: | ---: | ---: | --- |
| Piloto FULL `1d94cbf4cc2340ebac61e2f7276c0409`, BTC y ETH | 124.309 | 3.942.656 | 1.141 snapshots y deltas | `7b74e9bcc73643d363f63cbacdd25303219274a859fc596cca1f5862d9c87104` |
| Transacciones sintéticas deterministas, sin semilla | 1.000.000 | 7.567.277 | 9.434 transacciones | `46c3ed9ab4b10af1dd4d213c7866a41fa22db7b91eb8af3765d9881b5206fe7b` |

El Parquet local conserva la recepción en µs, el ordinal y el mensaje codificado completo, incluidos tiempos monotónicos, secuencias, decimales textuales, controles y orden de niveles. La escritura y relectura de la tabla completa coincidieron. El benchmark contrasta las consultas contra una referencia Python derivada del flujo verificado y de la fórmula sintética. En las 40 ejecuciones aisladas de consulta, tanto la primera lectura como su repetición coincidieron en recuento y hash. Las cinco reproducciones de cortes del piloto FULL en el motor local también coincidieron. El benchmark de consulta no ejecuta los deltas en los cuatro lectores. El Parquet es un derivado de laboratorio y el archivo de captura y sus manifiestos siguen siendo la entrada de replay.

Windows x64, Ryzen 7 5800XT (8 núcleos, 16 hilos lógicos), 31,92 GiB de RAM y Python 3.11.8. Cinco procesos nuevos por combinación, orden rotado y cómputo configurado a un hilo. Medianas de pared y CPU de proceso, en segundos. La memoria es el máximo del pico de conjunto de trabajo de Windows durante todo el proceso, incluidas las importaciones y la segunda lectura. Las consultas incluyen filtrado, orden, conversión a filas y hash, y excluyen la preparación de archivos y el arranque explícito de bibliotecas. El primer uso puede inicializar módulos internos. DuckDB abre una conexión por lectura. Los archivos recién escritos pueden estar en la caché del sistema operativo.

| Consulta | Lector | Pared 1.ª | CPU 1.ª | Pared 2.ª | CPU 2.ª | RAM pico MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| L2 | Pandas/PyArrow | 0,141 | 0,125 | 0,089 | 0,078 | 183,58 |
| L2 | PyArrow | 0,660 | 0,484 | 0,092 | 0,078 | 197,88 |
| L2 | Polars | 0,083 | 0,078 | 0,070 | 0,078 | 88,03 |
| L2 | DuckDB | 0,156 | 0,141 | 0,127 | 0,141 | 67,66 |
| Transacciones sintéticas | Pandas/PyArrow | 0,103 | 0,094 | 0,063 | 0,063 | 115,53 |
| Transacciones sintéticas | PyArrow | 0,602 | 0,484 | 0,065 | 0,063 | 104,66 |
| Transacciones sintéticas | Polars | 0,047 | 0,047 | 0,040 | 0,031 | 62,11 |
| Transacciones sintéticas | DuckDB | 0,113 | 0,125 | 0,090 | 0,094 | 56,86 |

Polars redujo la mediana de la segunda consulta frente a Pandas/PyArrow un 21 % en L2 y un 36 % en la entrada sintética. DuckDB tuvo el menor pico de RAM en ambas. Es evidencia para consultas selectivas y para esta máquina. Queda por medir una consulta recurrente integral, el costo de construir el derivado, el desempeño fuera de caché y una carga operativa prolongada. El millón de filas es sintético de baja selectividad de salida (0,94 % retenido) y no caracteriza ráfagas ni presión de memoria de una campaña L2. Los lectores comparten disco en este diseño.

El replay verificado del FULL de 60 s tardó **1,518 s de pared**, **1,469 s de CPU** y alcanzó **26,86 MiB**. Se midió la lectura del archivo con manifiesto, aplicación de lotes y generación y hash de los cortes. En un perfil aparte, py-spy tomó 152 muestras a 100 Hz sin errores. Por marco final hubo 32 en métodos de `JSONDecoder`, 30 en `Book.apply`, 29 en `Book.sample` y sus expresiones, 14 en `levels` y 9 en `unpack_side`. Este muestreo local orienta a revisar decodificación y actualización o muestreo del libro antes de cambiar de motor. La ejecución inicial bajo el lanzador de `.venv` falló al reconocer la versión de Python. Apuntar al intérprete real permitió perfilarlo y reprodujo los mismos hashes del replay.

### Reproducción en el equipo con los pilotos

Desde la raíz del clon en PowerShell. El entorno y los informes de medición se crean fuera del repositorio y los dos programas escriben nuevas salidas bajo `QuantBacktest` en la carpeta personal. El perfil se guarda en el entorno temporal. `metrics.json` conserva las mediciones individuales, los hashes y los tamaños.

```powershell
$lab = Join-Path $env:TEMP ('quant-tooling-' + [guid]::NewGuid().ToString('N'))
uv venv --python 3.11.8 $lab
$py = Join-Path $lab 'Scripts\python.exe'
uv pip install --python $py --only-binary :all: --no-config `
    'numpy==2.4.6' 'pandas==3.1.2' 'pyarrow==26.0.1' 'psutil==7.2.2' `
    'zstandard==0.26.0' 'websockets==16.1.1' 'polars==2.2.0' 'duckdb==2.0.1' 'py-spy==0.4.4'
$env:PYTHONPATH = 'src'
& $py -m research.benchmark_0190
& $py -m research.benchmark_tooling

$basePython = & $py -c 'import sys; print(sys._base_executable)'
$env:PYTHONPATH = "src;$(Join-Path $lab 'Lib\site-packages')"
& (Join-Path $lab 'Scripts\py-spy.exe') record --rate 100 --format raw `
    --output (Join-Path $lab 'replay-profile.txt') -- $basePython -S -m research.benchmark_tooling replay
```

## Decisiones y siguientes comprobaciones

- Conservar JSONL Zstandard como almacenamiento primario. Ante una consulta recurrente, medir primero un derivado PyArrow por sesión y partición contra la solución existente, con el costo de escritura, I/O, retención de originales y orden explícito incluidos en la comparación. Los números de Polars y DuckDB justifican evaluarlos en ese caso concreto.
- Antes de cambios en el replay, usar los dos skills y reproducir los hashes en el mismo flujo. Para una validación independiente de ejecución, empezar con fixtures sintéticos de latencia, cola, slippage y parciales, en un entorno aislado. La inferencia de L2I-01 sigue las condiciones de parada y el calendario ya registrados.
- Pasaron las 475 pruebas de `python -m pytest` y los dos validadores de skill-creator. La auditoría se hizo sin ejecutar capturas nuevas ni usar datos reservados, cuentas financieras o conexiones de trading real.
