# Guía técnica de Quant Backtest 0.33.0

[Volver a la presentación del proyecto](README.md)

**Quant Terminal** es la aplicación de escritorio de Quant Backtest para Windows x64. En **Discovery Lab** se entrenan y comparan reglas con un presupuesto. **Agente IA** mantiene su propia simulación en cinco mercados ficticios. La aplicación se inicia en español, en modo simple y sin conectarse al mercado.

## Abrir la aplicación

En el equipo donde se compiló, hacé doble clic en **`dist\QuantTerminal\QuantTerminal.exe`**. Si recibiste el ZIP, elegí **Extraer todo** y conservá `_internal` junto al ejecutable. Para la demo no hacen falta Python, ChatGPT, Codex, un navegador externo, claves ni históricos.

### Research Lab · Perpetuos

**Research Lab → Futuros reales → Procesamiento local** prepara ASD-06 con cinco contratos entre 2021 y 2024. Revisa los recursos y la disponibilidad de derivados verificados en la carpeta de usuario. Se requiere confirmación en la ventana. En **Crear estrategia** podés editar y validar condiciones v1 por lado, riesgo y salidas. En **Diagnóstico** queda accesible la comprobación de desarrollo de CAL-033. Los resultados adversos de CAL-032 permanecen archivados.

[Guía de inicio](docs/guia-asd-06.md) · [Indicadores](docs/reglas-asd-06.md) · [Arquitectura](docs/discovery-lab-architecture.md) · [Seguridad de Codex](docs/codex-cli-033.md) · [Datos locales](docs/preflight-asd-06.md) · [Pruebas acotadas](docs/qa-asd-06.md)

### Discovery Lab de contado · 0.27.0

Abrí **Discovery Lab → Sintético**. Revisá objetivo, familias, modelos y límites antes de pulsar **Iniciar investigación**. La aplicación conserva los intentos, sus configuraciones y los resultados en SQLite. Permite reanudar, comparar y reproducir campañas. La configuración histórica está limitada a una réplica de ASD-01 con dos CSV de contado, horarios y verificados. El resultado de un exterior nunca altera la grilla.

[Guía de uso](docs/discovery-lab-user-guide.md) · [Arquitectura](docs/discovery-lab-architecture.md) · [Validación](docs/discovery-lab-validation.md) · [Informe y capturas](docs/informe-0.27.0.md)

### Agente IA

1. Abrí **Agente IA → Demostración** y pulsá **Iniciar**. El canal de Donchian aplica reglas. La regresión logística es el único modelo de aprendizaje automático del agente y usa ejemplos sintéticos.
2. Elegí un mercado o un evento. **¿Por qué tomó esta decisión?** permite reconstruir el corte original. Un agente que espera sin operar también está funcionando.
3. **Pausar** congela el reloj. Al minimizar la ventana el agente sigue trabajando. **Detener** cancela las entradas e intenta cerrar las posiciones con costos y liquidez limitada.
4. Consultá **Historial**, **Diario**, **Resultados** o **Sesiones**. Las sesiones interrumpidas son de solo lectura. La aplicación no opera con dinero real.

[Guía del agente](docs/ai-trader-user-guide.md) · [Arquitectura](docs/ai-trader-architecture.md) · [Validación](docs/ai-trader-validation.md) · [Informe y capturas](docs/informe-0.26.0.md)

![Agente IA con una posición virtual y registro de decisiones](docs/quant-terminal/agente/abierta.png)

**Observador** comparte una captura pública breve que solo se inicia con confirmación. Se limita a la descripción de BTC y ETH. **Paper Trading sobre mercados reales sigue pendiente de habilitación científica.** Las simulaciones sintéticas no acreditan una ventaja económica.

[Guía de Quant Terminal](docs/quant-terminal-user-guide.md) · [Compilación y requisitos](docs/quant-terminal-build.md) · [Versión 0.25.0](docs/informe-0.25.0.md)

Los gráficos históricos de Mercado usan perpetuos de Binance USDⓈ-M. Los datos de contado tienen un catálogo independiente. La sección Backtesting usa únicamente los dos ejemplos sintéticos del motor. El monitor público es opcional, exige confirmación y limita cada demo a 30 o 60 segundos de BTC y ETH. No hay cuentas, dinero real ni capturas automáticas.

El repositorio contiene el código, el icono, los ejemplos pequeños y los materiales de lectura. Los binarios, el ZIP y los históricos se mantienen fuera de Git. Si descargaste solo las fuentes, consultá la [guía de compilación](docs/quant-terminal-build.md).

## Estado de la investigación

**Exploración controlada A/B.** [ASD-01](docs/protocolo-asd-01.md) concluyó sin candidatos con BTC y ETH de contado en 2022. El neto medio de los tres exteriores fue −0,161 %. La fase C, la confirmación independiente, sigue bloqueada. Continúan en pausa las líneas de 0.24.0. OI-01 permanece sin retornos posteriores y L2I-01 pendiente de factibilidad. Todo 2025 sigue cerrado.

[Decisión ejecutiva](docs/informe-0.24.0.md) · [Fuentes y factibilidad](docs/feasibility-0.24.0.md) · [Matriz de decisión](results/feasibility-0.24.0/decision_matrix.csv) · [Política vigente](docs/research-policy.md)

[Auditoría de 0.23.0](docs/informe-0.23.0.md) · [Economía histórica](docs/research-audit.md) · [Registro](results/research-audit-0.23.0/hypotheses.csv) · [Reutilización](docs/reutilizacion-0.23.0.svg) · [Factibilidad por modalidad](results/research-audit-0.23.0/feasibility.csv) · [Calibración sintética y reproducción](docs/statistical-calibration.md)

Simulador histórico basado en eventos para evaluar estrategias sobre velas OHLCV. Su objetivo es verificar la calidad de la simulación y facilitar experimentos reproducibles. Los resultados históricos por sí solos no permiten inferir rentabilidad futura.

El proyecto investiga ventajas sostenibles exclusivamente en criptomonedas. La línea principal es **day trading sistemático** con estructura, acción del precio, VWAP, flujo de órdenes y gestión del riesgo. La línea complementaria estudia **estrategias cuantitativas cripto** en distintos horizontes. BTC, ETH, NEAR, AVAX y LINK tienen prioridad de cobertura y comparten los mismos criterios. Todo 2025 permanece reservado. El trabajo es local, sin cuentas reales, préstamos, apalancamiento adicional ni entrenamiento sobre información financiera real.

## Instalación y ejecución del motor desde Python

Desde este directorio, con Python 3.11 o posterior, creá y activá un entorno virtual o ejecutá directamente su intérprete. En PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\quant-backtest.exe examples/buy_and_hold.toml --output results/btc
.\.venv\Scripts\quant-backtest.exe examples/ema_crossover.toml --output results/eth
.\.venv\Scripts\python.exe -m pytest
```

En Linux o macOS usá `.venv/bin/python` y `.venv/bin/quant-backtest`. También podés ejecutar `python -m quant_backtest` desde el entorno instalado. Ambos CSV de `examples/` son sintéticos. Para correr un experimento con datos propios, copiá un TOML y ajustá `[data]`, `[account]`, `[costs]` y `[strategy]`.

La ruta `data.csv` es relativa al TOML, salvo que sea absoluta. `--output` se resuelve desde el directorio de ejecución y por defecto apunta a `results/backtest`. Elegí un directorio nuevo para repetir una corrida. Los archivos se publican juntos y las corridas repetidas con el mismo TOML, los mismos bytes del CSV y el mismo entorno producen reportes idénticos. `experiment.json` guarda los parámetros efectivos, las versiones de software y el SHA-256 del CSV.

La [auditoría de herramientas](docs/tooling-audit.md) reúne los benchmarks locales, los skills de auditoría y la configuración opcional de Context7.

## Open Interest Shock & Recovery · 0.22.0

**OI-01 · B, evidencia insuficiente.** En 2024 hubo 747 caídas horarias con contracción extraordinaria de interés abierto. Los 330 pares comparables formaron 233 grupos temporales. La potencia para detectar 20 pb de exceso a ocho horas fue 18,64 % con dependencia. El protocolo detuvo el estudio antes de calcular retornos. No hay estimación de rentabilidad ni estrategia. L2I-01 sigue pendiente de factibilidad.

[Informe](docs/informe-0.22.0.md) · [Protocolo previo](docs/protocolo-0.22.0.md) · [Factibilidad](docs/factibilidad-0.22.0.md) · [Gráficos](docs/oi-0.22.0.svg) · [Inventario](results/oi-0.22.0/inventory.csv) · [Resultados](results/oi-0.22.0/preflight.json)

El primer comando reconstruye los gráficos con los resúmenes del clon. Los siguientes verifican los originales y repiten el preflight en un directorio nuevo con la [caché histórica](docs/informe-0.22.0.md#reproducción-local). No usan red.

```powershell
python -m research.figures_0220 results/oi-0.22.0 results/oi-local.svg
python -m research.oi_data_0220
python -m research.oi_0220 results/oi-local
```

## Cross-Market Lead-Lag Research · 0.21.0

**CML-01 · C, económicamente desfavorable.** En 2.243 eventos horarios de 2024, seguir el signo de BTC en ETH, NEAR, AVAX y LINK dio −2,28 pb brutos, −14,32 pb netos base y −19,32 pb adversos. Añadir BTC al control no acreditó información predictiva incremental. Es un estudio exploratorio de perpetuos Binance USDⓈ-M, sin estrategia operativa. L2I-01 sigue pendiente de factibilidad.

[Informe](docs/informe-0.21.0.md) · [Registro previo](docs/protocolo-0.21.0.md) · [Gráficos](docs/leadlag-0.21.0.svg) · [Economía](docs/economia-0.21.0.md) · [Resultados reproducibles](results/leadlag-0.21.0/)

Desde la raíz, con el entorno activado y salidas nuevas. El gráfico se reconstruye solo con el resumen versionado. La réplica completa requiere el panel `results/carry-0.13.0/market.csv.gz` de [0.13.0](#carry-de-financiación--0130) y los 15 ZIP de minutos y respuestas REST del [inventario local](results/ofa-preflight-0.15.0/inventory.csv) en la [caché de 0.15.0](docs/informe-0.15.0.md#reproducción). Los originales y la traza completa quedan fuera de Git.

```powershell
python -m research.figures_0210 results/leadlag-0.21.0 results/leadlag-local.svg
python -m research.leadlag_0210 results/leadlag-pre
python -m research.study_0210 results/leadlag-local
Get-FileHash results/leadlag-local/events.csv
```

El segundo comando se limita al preflight. El tercero lo repite antes de formar etiquetas. Compará la huella de eventos con `events_sha256` de la [decisión publicada](results/leadlag-0.21.0/decision.json) y los resúmenes con la misma versión de Python, Pandas y NumPy. Los comandos no descargan datos.

## Captura en vivo · 0.20.0

Solo BTCUSDT y ETHUSDT perpetuos de Binance USDⓈ-M, sin credenciales. **L2I-01 continúa en piloto técnico.** Windows Time está sincronizado. La comprobación del arranque autorizado de 24 horas falló por una medición de Binance fuera de tolerancia. La cobertura diaria sigue pendiente. [Informe 0.20.0](docs/informe-0.20.0.md) · [Protocolo](docs/protocolo-0.17.0.md) · [Calendario](docs/protocolo-0.18.0.md).

| Perfil | Puntas nativas | Resto del archivo |
|---|---|---|
| FULL, predeterminado | Todos los bookTicker | Todos los mensajes de los canales suscritos y controles |
| RESEARCH | Primer bookTicker recibido por contrato y segundo UTC con actividad | Mismos lotes L2, snapshots, U/u/pu, relojes, flujo, marca, OI, financiación consultada y controles |

RESEARCH pierde la trayectoria intrasegundo de las puntas nativas. Conserva íntegro el libro por precio para reproducir los cortes y localizar los primeros lotes disponibles para una eventual ejecución. Ambos perfiles reciben todo el tráfico. La codificación de precios y Zstandard son reversibles. Un derivado nunca sustituye al archivo original.

### Piloto breve y control

Usá el entorno de pruebas o instalá el extra `live`. Desde la raíz del clon en PowerShell, usá un directorio local externo a Git y OneDrive. El ejemplo dura 60 segundos y genera una sesión nueva.

```powershell
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$base = "$HOME\QuantBacktest\Market-Data-0200"
& $py -m pip install -e '.[live]'
& $py -m research.live start --base "$base/brief" --profile RESEARCH --seconds 60 --mib 128 --reserve-mib 4096
```

En otra consola usá el mismo intérprete y destino. `status`, `assets`, `errors`, `storage` y `panel` informan actividad, recursos y cobertura. El [panel local](http://127.0.0.1:8765/) conserva hasta diez minutos desde su apertura. Usá `stop` o Ctrl+C para terminar antes. Tras el cierre, verificá y exportá una sesión concreta.

```powershell
$brief = (& $py -m research.live status --base "$base/brief" | ConvertFrom-Json).session
& $py -m research.live quality --base "$base/brief" --session $brief
& $py -m research.live_audit --root "$base/brief/pilot" --session $brief --output "$base/audits/$brief"
```

Revisá `sequence_errors`, `unfinished`, `timing`, interrupciones y cobertura por activo. Sin `--session`, `quality` inspecciona la serie completa. Un `.part` obliga a revisar esa sesión. Un reinicio crea otra con snapshot nuevo. Conservá los tramos independientes. El auditor toma la ventana completa, registra cortes ausentes y contrasta dos replays. La exportación `research.live features` sigue disponible para derivados por corte. [Esquema de exportación](docs/informe-0.19.0.md#archivos-y-reproducción).

<a id="captura-en-vivo--0180"></a>

Los gzip anteriores siguen disponibles con `--base "$HOME/QuantBacktest/Live-0180"`. [Informe de 0.18.0](docs/informe-0.18.0.md). Los originales de mercado y derivados permanecen fuera del repositorio.

### Reloj de Windows y piloto de 24 horas pendiente

Con autorización del responsable del equipo, sincronizá Windows. Repetí el piloto breve y consultá el siguiente preflight. Revisa W32Time, dos referencias NTP, tres GET de Binance, suspensión, almacenamiento y evidencia de red, reloj y archivo en la sesión breve. `approved: true` habilita la solicitud de autorización para la captura de 24 horas. Un fallo da salida distinta de cero. [Guía de Microsoft](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-tools-and-settings).

```powershell
& $py -m research.live_pilot preflight --base $base --brief-session $brief
```

**Solo tras autorización explícita y preflight favorable**, ejecutá el siguiente bloque en una consola de PowerShell local. Arranca un proceso independiente de la consola y de Codex. El proceso repite los controles y usa un destino vacío bajo `day/pilot`, BTCUSDT y ETHUSDT, RESEARCH, 86.400 segundos, 8 GiB de cuota y 4 GiB de reserva. Guardá los logs en la base externa.

```powershell
$logs = New-Item -ItemType Directory -Path (Join-Path $base ('logs-' + [guid]::NewGuid().ToString('N')))
$piloto = '-m research.live_pilot start --base "{0}" --brief-session {1} --authorize-long' -f $base, $brief
Start-Process -FilePath $py -ArgumentList $piloto -WorkingDirectory (Get-Location).Path `
  -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs.FullName 'pilot.log') `
  -RedirectStandardError (Join-Path $logs.FullName 'pilot.err') -PassThru
```

Consultá el proceso en marcha con el mismo destino.

```powershell
$day = "$base/day"
& $py -m research.live status --base $day
```

Para interrumpir la captura antes del vencimiento, usá la parada ordenada.

```powershell
& $py -m research.live stop --base $day
```

Después del cierre normal, el proceso escribe automáticamente `audit.json` y `recursos.svg` bajo `audits/<sesión>`. Para verificar una vez más en una salida nueva:

```powershell
$session = (& $py -m research.live status --base $day | ConvertFrom-Json).session
& $py -m research.live quality --base $day --session $session
& $py -m research.live_audit --root "$day/pilot" --session $session --compare "$base/audits/$session/audit.json" --output "$base/audits/$session-replica"
```

Guardá una copia del inventario fuera del volumen de los originales. Para una captura interrumpida revisá el estado, los logs y `quality` antes de reintentar el replay. Un cierre sin manifiesto o con `.part` requiere conservar la evidencia. El límite de escritura produce `disk_limit` y salida 2. [Informe de continuidad](docs/continuidad-0.20.0.md) · [Presupuesto y copias](docs/almacenamiento-0.20.0.md).

## Datos históricos y reproducción

El repositorio conserva los [manifiestos de los datasets](market-data/processed/), los [inventarios y checksums de las fuentes](market-data/raw/), los [registros de las corridas](results/) y el [listado de SHA-256 de 0.4.0](docs/sha256-0.4.0.txt). Los ZIP, los CSV históricos, los resultados detallados de gran tamaño y los visores que incorporan series se conservan como archivos locales. Las referencias a esos archivos indican la ruta de cada entrega original. Los ejemplos sintéticos y la suite de pruebas funcionan desde un clon recién instalado.

Si conservás una copia de la caché, recuperá los originales y los procesados respetando sus rutas. Si vas a descargarlos desde Binance Vision, usá un catálogo nuevo para que los manifiestos del clon sirvan como referencia. Por ejemplo, con el entorno activado:

```powershell
quant-backtest data fetch ETH/USDT 4h --start 2024-06-01 --end 2024-06-03 --root market-data-reproducido
quant-backtest data verify --root market-data-reproducido
```

Contrastá el SHA-256 de la descarga procesada y las huellas de los originales con el [manifiesto histórico del mismo tramo](market-data/processed/ETHUSDT/4h/2024-06-01_2024-06-03/manifest.json). Si el proveedor revisó un archivo o ya no lo ofrece, necesitás la copia histórica para una réplica exacta. Usá las versiones de software que figuran en el registro del estudio correspondiente.

Las secciones por versión describen las fuentes y el orden de ejecución para perpetuos, funding y microestructura. Los estudios que dependen de rutas fijas esperan sus originales en `market-data/raw/` y los resultados de etapas previas en `results/`. Conservá los registros versionados y elegí directorios nuevos para cada réplica. OFA-01 también requiere la [caché externa de originales](docs/informe-0.15.0.md#reproducción).

## Liquidez histórica · 0.17.0

**L2I-01 se limita a un piloto técnico.** BTCUSDT y ETHUSDT, Binance USDⓈ-M, 1 de junio de 2024, primeros diez minutos UTC. El panel local combina libro pendiente, puntas, OBI, spread y máximos persistentes con footprint y CVD de operaciones individuales. Un guion indica una medida ausente. Las fechas gratuitas del primero de mes incumplen el [protocolo](docs/protocolo-0.17.0.md). No se evaluaron retornos. [Calidad y recursos](docs/informe-0.17.0.md) · [Inventario](results/l2-0.17.0/inventory.csv)

### Reproducir L2I-01

Con el entorno activado, usá un directorio local ajeno al proyecto y a toda carpeta sincronizada. En el equipo del piloto, abrí `$base/0.17.0/liquidez.html` directamente o generá otra copia sin red con los originales disponibles.

```powershell
$base = Join-Path $HOME 'QuantBacktest/L2-0170'
python -m research.pilot_0170 "$base/raw" "$base/nueva"
Compare-Object (Get-Content results/l2-0.17.0/quality.json) (Get-Content "$base/nueva/quality.json")
Start-Process "$base/nueva/liquidez.html"
```

Desde un clon sin datos, antes de ejecutar Python, recuperá solo los ocho prefijos gratuitos con el siguiente bloque. Requiere curl con soporte de rangos. Usá una carpeta nueva y conservá los originales. Si cambia un hash, la réplica se detiene. No publiques originales, capturas ni el HTML con datos. Consultá las [condiciones de Tardis](https://docs.tardis.dev/legal/terms-of-service).

```powershell
$base = Join-Path $HOME 'QuantBacktest/L2-0170'
New-Item -ItemType Directory -Path "$base/raw" -ErrorAction Stop
foreach ($r in Import-Csv results/l2-0.17.0/inventory.csv) {
    $n = [long]$r.prefix_bytes
    $path = Join-Path "$base/raw" "$($r.symbol)-$($r.feed).part"
    $http = curl.exe -fsSL --max-filesize $n --range "0-$($n-1)" -w "%{response_code}" -o $path $r.url
    if ($LASTEXITCODE -ne 0 -or $http -ne '206' -or (Get-FileHash $path).Hash -ne $r.sha256) {
        throw "Verificá el prefijo $path antes de continuar"
    }
}
```

## Flow-Price Response · 0.16.0

**FPR-01 archivada, clasificación C.** En 89.250 ventanas de evaluación de diciembre de 2023 y enero de 2024, el bruto teórico fue +0,67 pb por nominal desplegado y el neto base −11,34 pb. La correlación positiva fue débil y la mejora predictiva incremental incierta. OFA-01 sigue archivada como inconclusa. Todo 2025 continúa reservado.

[Informe](docs/informe-0.16.0.md) · [Ocho gráficos](docs/flow-0.16.0.svg) · [Protocolo previo](docs/protocolo-0.16.0.md) · [Resultados e intervalos](results/flow-0.16.0/decision.json)

### Reproducción de FPR-01

Desde la raíz, con el entorno activado y rutas de salida nuevas. La corrida es local. Requiere el panel horario de 0.13.0, los 15 ZIP de minutos y respuestas REST de reparación del [inventario de 0.15.0](results/ofa-preflight-0.15.0/inventory.csv) y los 45 ZIP de métricas del [detalle](results/ofa-preflight-0.15.0/detail_inventory.csv). Conservá las rutas de la [caché histórica](docs/informe-0.15.0.md#reproducción) y las métricas reutilizadas de 0.10.0 y 0.11.0. No hacen falta ZIP de operaciones o puntas. El verificador compara los hashes con la corrida de referencia y recalcula por separado las ventanas, el funding y el neto base.

```powershell
python -m research.study_0160 results/flow-replica
python -m research.verify_0160 results/flow-replica
python -m research.figures_0160 results/flow-replica results/flow-replica.svg
```

El gráfico también se puede regenerar solo con los resúmenes versionados, usando `python -m research.figures_0160 results/flow-0.16.0 results/flow-resumen.svg`. El detalle de observaciones y predicciones queda fuera de Git.

## OFA-01 · 0.15.0

**Evidencia insuficiente.** Entre noviembre de 2023 y enero de 2024, cuatro contactos cumplieron la condición de presión en el extremo. Solo se confirmó un long de BTC. A 30 minutos dio −11,12 pb netos en una referencia hipotética de 100 USDT. Faltó un control histórico equivalente y no hubo señales short. El exceso frente al control queda sin estimar. OFA-01 no pasa a estrategia.

El visor interactivo de los 54 episodios se genera localmente con los [pasos de reproducción](#reproducción-de-ofa-01). El [informe](docs/informe-0.15.0.md) detalla el muestreo, los costos, los resultados por activo y el déficit de datos. El [protocolo](docs/protocolo-0.14.0.md), las [aclaraciones](docs/aclaraciones-0.15.0.md) y la [regla de calidad](docs/calidad-0.15.0.md) se verifican por SHA-256.

[Preflight sin retornos](results/ofa-preflight-0.15.0/preflight.json) · [Recuento diario](results/ofa-preflight-0.15.0/counts.csv) · [Puntas](results/ofa-0.15.0/quotes.csv) · [Resultados](results/ofa-0.15.0/summary.csv) · [Decisión](results/ofa-0.15.0/decision.json)

### Reproducción de OFA-01

Desde la raíz con el entorno activado y la caché disponible, el primer comando contrasta las dos corridas publicadas y verifica los originales. Los demás generan resultados en rutas nuevas. El análisis corre sin red. La [preparación de la caché](docs/informe-0.15.0.md#reproducción) requiere los inventarios y el panel horario de 0.13.0. Usá `--latency-ms` de 0 a 1999 para simular una demora adicional fija dentro de la ventana original de dos segundos.

```powershell
python -m research.verify_0150
python -m research.preflight_0150 results/ofa-local-pre
python -m research.study_0150 results/ofa-local-pre results/ofa-local --latency-ms 0
python -m research.panel_0150 results/ofa-local-pre results/ofa-local results/ofa-local.html
```

## Piloto de microestructura · 0.14.0

El [panel de flujo ejecutado](#reproducción-local) se genera localmente y funciona sin conexión. Incluye los cinco perpetuos USDT en las sesiones del 3 y 6 de febrero de 2024 UTC. Permite elegir velas de 1, 5 y 15 minutos, inspeccionar Footprint, POC, delta y CVD, y contrastar precio, VWAP, pivotes, interés abierto y spread posterior.

Las 10.894.896 operaciones individuales conciliaron las 14.400 velas oficiales de un minuto. Los agregados difirieron en volumen en 759 minutos. Los niveles miden ejecuciones. No se reconstruyeron órdenes pendientes, cancelaciones ni liquidaciones. El piloto de dos sesiones registró OFA-01 sin estimar retornos. CAR-01 y las señales anteriores permanecen archivadas.

[Informe técnico y limitaciones](docs/informe-0.14.0.md) · [Registro previo](docs/protocolo-0.14.0.md) · [Inventario](results/micro-0.14.0/inventory.csv) · [Auditoría JSON](results/micro-0.14.0/audit.json) · [Métricas](results/micro-0.14.0/features.csv) · [Footprint](results/micro-0.14.0/footprint.csv.gz) · [Spread por hora](results/micro-0.14.0/spread.csv)

### Reproducción local

Con el entorno activado desde la raíz, el primer comando verifica la entrega. Los otros generan una copia nueva de los resultados y del HTML en destinos inexistentes.

```powershell
python -m research.verify_0140 results/micro-0.14.0 results/micro-replica-0.14.0
python -m research.pilot_0140 results/micro-local
python -m research.verify_0140 results/micro-local results/micro-0.14.0
python -m research.panel_0140 results/micro-local results/micro-local.html
```

Los originales del [piloto](market-data/raw/micro-0140/) y el [panel de financiación de 0.13.0](results/carry-0.13.0/market.csv.gz) son necesarios para repetir el procesamiento. `python -m research.micro_data_0140` valida los manifiestos y ZIP sin red. Solo con `--fetch` descarga originales faltantes del piloto desde Binance y comprueba sus hashes. El verificador lee las velas y el OI originales. El HTML entregado ya incluye los datos para inspección y no requiere Python.

## Carry de financiación · 0.13.0

**CAR-01 queda archivada con clasificación B, evidencia insuficiente.** Durante los 730 días evaluados, BTC ganó 2,73 % y ETH 3,05 % acumulado a 30 días sobre el capital total. Ambos quedaron por debajo del 3 % anual de referencia y perdieron al duplicar fricciones o reducir a la mitad el funding. Hubo seis ciclos con déficit de garantía en BTC y cinco en ETH. Los cierres tras esos déficits son hipotéticos.

[Informe cuantitativo](docs/informe-0.13.0.md) · [Gráficos por activo y plazo](results/carry-0.13.0/carry.html) · [Método y fuentes](docs/tecnica-0.13.0.md) · [Registro previo](docs/protocolo-0.13.0.md) · [Anexo](docs/addenda-carry-0.13.0.md) · [75 series](results/carry-0.13.0/summary.csv) · [Decisión](results/carry-0.13.0/audit.json) · [Microestructura 0.14.0](docs/microestructura-0.14.0.md)

La investigación combina una posición spot y otra corta del mismo activo en un perpetuo lineal. Usa el motor de ejecuciones y el de derivados con cuentas segregadas. El funding interviene como flujo económico. FRC y CSM permanecen archivadas.

### Verificar o repetir CAR-01

Desde la raíz del proyecto con el entorno activado, ejecutá el primer comando para verificar las dos entregas. Los demás crean y comparan dos corridas nuevas sin red. Elegí destinos inexistentes.

```powershell
python -m research.verify_0130 results/carry-0.13.0 results/carry-replica-0.13.0
python -m research.study_0130 results/carry-a
python -m research.study_0130 results/carry-b
python -m research.verify_0130 results/carry-a results/carry-b
```

Se requieren los ZIP horarios spot de BTC y ETH y los originales de [0.10.0](market-data/raw/um-0100/), [0.12.0](market-data/raw/um-0120/) y [0.13.0](market-data/raw/carry-0130/). `python -m research.carry_data_0130 --fetch` recupera únicamente originales nuevos ausentes si están disponibles públicamente y coinciden con el manifiesto local. Conservá la caché histórica. Para comparar bytes usá el mismo entorno de [registro](results/carry-0.13.0/registration.json).

## Momentum transversal · 0.12.0

**CSM-01 queda archivada.** En 1.626 días con al menos 20 contratos elegibles, el ranking de siete días tuvo una correlación de Spearman media de **−0,0492** con el retorno de las siguientes 24 h. Los ganadores superaron a los rezagados en 12,66 pb de media, con un intervalo del 95 % que abarca cero. Con un 25 % largo y un 25 % corto, el aporte neto hipotético fue **+1,32 pb diarios** [−2,43 a +5,41]. En 2021–2024 promedió −1,20 pb. No se justifica desarrollar un motor de carteras. El funding sigue archivado como predictor y se contabiliza como costo o ingreso.

[Informe y decisión](docs/informe-0.12.0.md) · [Gráfico interactivo](docs/momentum-0.12.0.html) · [BTC, ETH, NEAR, AVAX y LINK](docs/activos-0.12.0.md) · [Protocolo previo](docs/protocolo-0.12.0.md) · [Resultados](results/momentum-0.12.0/) · [Veredicto reproducible](results/momentum-0.12.0/audit.json)

El panel cubre 391 símbolos de perpetuos lineales cotizados en USDT desde septiembre de 2019 hasta diciembre de 2024. Incluye 53 que dejaron de negociarse antes del corte y cuatro reaperturas. El primer día con 20 elegibles fue el 14 de julio de 2020. Se usan 20 velas cerradas consecutivas con operaciones, mediana de volumen negociado ≥ 10 millones de USDT y último día ≥ 5 millones. Los cinco activos destacados pasan el mismo filtro. El último origen es el 30 de diciembre de 2024, con salida el 31. **2025 permanece reservado.**

- Revisá [altas y cobertura](results/momentum-0.12.0/contracts.csv), [episodios](results/momentum-0.12.0/episodes.csv), [bajas documentadas](results/momentum-0.12.0/settlements.csv), [OHLCV](results/momentum-0.12.0/ohlcv.csv.gz), [funding](results/momentum-0.12.0/funding.csv.gz), [elegibilidad](results/momentum-0.12.0/eligibility.csv.gz) y [ranking](results/momentum-0.12.0/ranking.csv.gz).
- Consultá [resultados por año y régimen](results/momentum-0.12.0/periods.csv), [referencias](results/momentum-0.12.0/benchmarks.csv), [aporte por contrato](results/momentum-0.12.0/attribution.csv) y [cinco fichas por año](results/momentum-0.12.0/priority.csv). Las contribuciones se calculan sobre 10.000 USDT constantes. Una cuenta ejecutable requeriría datos de profundidad, reglas históricas de negociación y margen.

### Reproducir y verificar sin red

Desde la raíz del proyecto, con los [originales de futuros](market-data/raw/um-0120/) y los 64 ZIP mensuales de BTCUSDT spot de 1 día en la caché local, usá dos directorios nuevos. Para auditar el material entregado basta ejecutar el tercer comando con `results/momentum-0.12.0` y `results/momentum-replica-0.12.0`.

```powershell
.\.venv\Scripts\python.exe -m research.study_0120 results/mi-0120
.\.venv\Scripts\python.exe -m research.study_0120 results/mi-0120-replica
.\.venv\Scripts\python.exe -m research.verify_0120 results/mi-0120 results/mi-0120-replica
.\.venv\Scripts\python.exe -m pytest
```

Para reconstruir una caché de futuros desde los servicios públicos, la secuencia opcional es la siguiente. Con los manifiestos locales se exigen las huellas originales. Binance puede revisar archivos o dejar de servir un símbolo. Conservá los originales para poder replicar esta edición.

```powershell
.\.venv\Scripts\python.exe -m research.um_0120 --fetch
.\.venv\Scripts\python.exe -m research.um_0120 --vision --fetch
.\.venv\Scripts\python.exe -m research.recover_0120 --fetch
```

## Funding continuo · 0.11.0

FRC-02 evaluó la magnitud del funding en 4.384 retornos a 8 h de BTCUSDT y ETHUSDT en 2023–2024. La relación fue débil, el pronóstico perdió frente a la media histórica y la exposición inversa arrojó −11,30 pb después de costos. FRC-02 queda archivada. 2025 sigue reservado.

[Informe](docs/informe-0.11.0.md) · [Protocolo previo](docs/protocolo-0.11.0.md) · [Resultados](results/funding-0.11.0/) · [Originales complementarios](market-data/raw/um-0110/)

Desde la raíz, con la caché de 0.10.0 y los originales complementarios disponibles, elegí una ruta nueva. La descarga complementaria es opcional y accede solo a los ZIP públicos registrados en el protocolo.

```powershell
.\.venv\Scripts\python.exe -c "from research.um_0110 import fetch; errors = fetch(); print(*errors, sep=chr(10)); raise SystemExit(bool(errors))"
.\.venv\Scripts\python.exe -m research.study_0110 results/mi-0110
.\.venv\Scripts\python.exe -m pytest
```

## Perpetuos de BTC y ETH · 0.10.0

Estudio de eventos de 2023 y 2024 con datos públicos de Binance y posiciones lineales independientes. A 8 h, los shorts tras funding extremo positivo perdieron 1,43 pb en BTC y 26,02 pb en ETH en las muestras pareadas. Los controles perdieron más. Con funding extremo negativo solo hubo un par válido entre ambos activos. Evidencia insuficiente para avanzar. Las estrategias anteriores quedan archivadas y 2025 sigue reservado.

[Informe, datos y fondeo](docs/informe-0.10.0.md) · [Protocolo previo](docs/protocolo-0.10.0.md) · [Resultados](results/funding-0.10.0/primary.csv) · [Originales locales](market-data/raw/um-0100/)

Desde la raíz con el entorno instalado, usá rutas nuevas. Solo el primer comando, opcional si la caché está completa, accede a la red. Los demás abortan si faltan originales o cambian sus huellas.

```powershell
.\.venv\Scripts\python.exe -m research.um --fetch
.\.venv\Scripts\python.exe -m research.um
.\.venv\Scripts\python.exe -m research.study_0100 results/mi-0100
.\.venv\Scripts\python.exe -m research.study_0100 results/mi-0100-replica
.\.venv\Scripts\python.exe -m research.verify_0100 results/mi-0100 results/mi-0100-replica
.\.venv\Scripts\python.exe -m pytest
```

El módulo `quant_backtest.perpetual` expone `LinearPosition`. Usá cantidad positiva para long o negativa para short, instantes UTC y valores Decimal. `fund` aplica un pago con su marca, `equity` valora la posición abierta, `check_exposure` comprueba el nominal y `close` liquida el PnL al precio negociado con fricción. El investigador entrega los pagos interiores en orden y verifica los extremos de marca. El estudio registra cada escenario por separado. Quedan pendientes margen de mantenimiento, liquidación forzosa y reglas de fondeo. La CLI de estrategias y sus TOML siguen operando en spot.

## Calidad de entrada y gestión de salidas · 0.9.0

Se auditó Higher-Timeframe Trend Continuation con cinco horizontes de 30 minutos a 8 horas y controles del mismo activo, horario, tendencia, estructura y volatilidad. En el horizonte principal de 2 horas, las entradas quedaron 5,53 pb por detrás del control en BTC y 16,85 pb en ETH. Ninguna política probada logró rentabilidad neta. D se archiva y 2025 sigue reservado.

[Informe](docs/informe-0.9.0.md) · [Protocolo](docs/protocolo-0.9.0.md) · [Resultados locales](results/entry-exit-0.9.0/)

Con los recortes de 0.5.0 y los CSV publicados por 0.8.0 disponibles, elegí dos rutas nuevas desde la raíz.

```powershell
.\.venv\Scripts\python.exe research/study_090.py results/mi-090
.\.venv\Scripts\python.exe research/study_090.py results/mi-090-replica
.\.venv\Scripts\python.exe research/verify_090.py results/mi-090 results/mi-090-replica
.\.venv\Scripts\python.exe -m pytest
```

`entries.csv` incluye ejecutadas, rechazos, controles, horizontes y exclusiones. `paired.csv` compara las mismas entradas a tamaño fijo. `comparison.csv` y `periods.csv` distinguen tamaño fijo y backtest completo. `orders.csv`, `trades.csv` y `stop_updates.csv` permiten revisar la secuencia y los precios. R es el riesgo monetario de entrada. Las excursiones de 8h están en pb. Retornos, porcentajes de salidas y drawdown se guardan en fracciones. Un vacío indica que la medición no aplica o no está definida.

`run_backtest(..., manage_exit=callback)` admite gestión opcional de entradas protegidas. El callback recibe una vela completada, la orden de entrada y las tasas. Puede devolver `ExitUpdate(close=True)` para vender en la apertura siguiente o `ExitUpdate(stop=precio)` para elevar el stop desde esa apertura. El motor registra los ajustes con su instante de vigencia. El objetivo y R inicial se conservan. Se evalúan primero los gaps de los niveles vigentes.

## Economía de cada operación · 0.8.0

El laboratorio concilia las 13.557 operaciones de 0.7.0 y evalúa Higher-Timeframe Trend Continuation (D) frente al mismo setup sin filtro económico (D0) y las reglas A–C. Las 30 cuentas cerraron en pérdida. La selección redujo el costo medio por operación en base de 0,253 R en D0 a 0,155 R en D. En D quedaron −0,139 R netos por trade. La reserva de 2025 permanece cerrada.

[Informe cuantitativo](docs/informe-0.8.0.md) · [Distribuciones interactivas](docs/costos-0.8.0.html) · [Protocolo](docs/protocolo-0.8.0.md) · [Mercados y fondeo](docs/mercados-0.8.0.md) · [Resultados](results/trade-economics-0.8.0/)

Desde la raíz, con los recortes de 0.5.0 y la publicación original de 0.7.0 presentes. Elegí rutas nuevas. No se necesita red. El estudio siempre audita primero A–C. Para detenerlo tras la auditoría, agregá `--audit-only` al primer comando y omití el gráfico.

```powershell
.\.venv\Scripts\python.exe research/study_080.py results/mi-080
.\.venv\Scripts\python.exe research/verify_080.py results/mi-080
.\.venv\Scripts\python.exe research/costs_080.py results/mi-080 results/mi-080.html
.\.venv\Scripts\python.exe -m pytest
```

- `registration.json` y `protocol.md` registran los insumos, código y plan. `orders.csv` incluye solicitudes rechazadas y niveles conocidos antes de ejecutar. `trades.csv` registra diagnóstico de cada operación. Cruzá por símbolo, setup, escenario e ID de compra. `comparison.csv` y `periods.csv` contienen las métricas globales y semestrales. Los dos archivos de distribuciones separan la auditoría y el experimento. Los importes están en USDT. Retornos, tasas y drawdown son fracciones. Un campo vacío significa que la medición no aplica o no está definida.
- `Protection(stop, reward, bars, max_cost_r=Decimal(".25"), min_net_rr=Decimal("1.25"))` activa los límites. Los dos son opcionales. A la apertura se estima el costo de ida y vuelta hasta el objetivo, se divide por la pérdida prevista al stop con costos y se compara antes de cambiar el saldo. `Order.economics` conserva la cotización incluso ante rechazo económico. Una apertura inválida se rechaza antes de cotizar. El presupuesto supone salida sin gap.
- `cost_r` es la fricción prevista al TP y `actual_cost_r` la pagada en la salida real. `net_rr` es el beneficio potencial en R y `realized_rr` la razón de ganancia media a pérdida media absoluta en R. `economics.excursions(market, trade)` es un diagnóstico para operaciones protegidas cerradas. Las columnas `mfe_r` y `mae_r` usan el recorrido bruto observable. `censored` advierte que se desconoce el orden de extremos en la vela de salida. Las columnas de tiempo son cotas superiores en minutos.

## Laboratorio de day trading · 0.7.0

La investigación pasa a reglas de estructura, acción del precio y VWAP, con límites de riesgo por operación. Se evaluaron tres hipótesis long spot en BTC y ETH, con 15m para ejecución, 1H para estructura y 4H para tendencia. Las 18 cuentas perdieron dinero. Ninguna regla pasa a confirmación. 2025 continúa cerrado.

[Protocolo registrado](docs/protocolo-0.7.0.md) · [Informe y gráficos](docs/informe-0.7.0.md) · [Datos de microestructura](docs/datos-0.7.0.md) · [Resultados locales](results/systematic-lab-0.7.0/)

Desde la raíz, con los recortes y el manifiesto de 0.5.0 disponibles, elegí un directorio nuevo. La verificación recalcula señales y ejecuciones desde los CSV con un método independiente y requiere los hashes de código de la corrida que verifica. Para auditar la publicación antigua desde 0.8.0 usá el estudio anterior con `--audit-only`. Se conserva el [código original](results/source-0.7.0.zip) para reproducir el entorno en una carpeta separada. Los tests sintéticos funcionan sin esos recortes.

```powershell
.\.venv\Scripts\python.exe research/study_070.py results/mi-070
.\.venv\Scripts\python.exe research/verify_070.py results/mi-070
.\.venv\Scripts\python.exe -m pytest
```

Para cada activo, `summary.csv` resume las nueve cuentas, `daily.csv` registra pérdidas y umbrales, `regimes.csv` desglosa por tendencia previa y `orders.csv` y `trades.csv` permiten conciliar cada operación. Los nombres llevan el prefijo del activo. Uní por activo, regla, escenario e ID de orden. Los SVG corresponden al primer caso de cada categoría disponible en base. La carpeta incluye el protocolo y las huellas SHA-256 de código e insumos. No reutilices carpetas de corridas.

El laboratorio se ejecuta por el script de investigación. La API permite devolver `Protection(stop=candle.low, reward=Decimal(2), bars=16)` desde `on_close` para programar una entrada con salidas automáticas. Importá `Protection` desde `quant_backtest.sizing`. Se puede omitir `order_notional` si no se emite `Signal.ENTER` simple. `fraction` y `limit` valen 0,0025 por defecto y `max_amount` agrega un tope en moneda cotizada. `trade.r_multiple` divide el neto por el riesgo efectivo inicial. El motor no garantiza ese límite ante gaps.

`context.frames(market, width=2, bands=1)` entrega una observación por cierre base de 15m o 5m desde medianoche UTC. La estructura de 1H cambia solo al cierre de hora. Las reglas registradas requieren 15m. Los regímenes diarios solo intervienen en los reportes. La simulación se limita al histórico local.

## Research Feasibility Engine · 0.6.0

El preflight estima viabilidad antes de evaluar resultados posteriores a una señal. Registra versiones, calendario de eventos y controles, costos de equilibrio, potencia y ventaja detectable. La comparación de las tres candidatas quedó sin recomendación bajo el diseño registrado. 2025 sigue reservado. [Protocolo](docs/protocolo-0.6.0.md) · [Informe](docs/informe-0.6.0.md) · [Resultados](results/research-feasibility-0.6.0/preflight/comparison.csv)

Desde la raíz del proyecto, en PowerShell, usá un nuevo directorio por corrida.

```powershell
.\.venv\Scripts\python.exe research/audit_060.py results/mi-060/audit
.\.venv\Scripts\python.exe research/preflight_060.py results/mi-060/preflight
.\.venv\Scripts\python.exe -m pytest -q
```

La auditoría usa el catálogo mensual de Binance Spot de 15m anterior a 2025, los recortes con flujo, el inventario y el recuento archivado de 0.5.0. El preflight toma el manifiesto y los recortes de `results/order-flow-0.5.0/inputs/`. El catálogo y los resultados están fuera de Git. Ambas ejecuciones usan datos locales.

- El registro toma definiciones JSON de `research/hypotheses/`. Para un nuevo conjunto podés indicar `--registry` con la ruta a una carpeta de archivos JSON. Cambiá la versión cuando cambien las reglas. Cada corrida conserva los bytes originales, el SHA-256 y las versiones de hipótesis y software. Los detectores implementados corresponden a compresión y sesión, más la comprobación de insumos de fuerza relativa.
- `registration.json` y `registry/` identifican la definición y los datos disponibles. `annual.csv` separa por año y activo las señales, los solapamientos, la censura y los controles. `events.csv` registra timestamps y estados. `power.csv` y `prospective.csv` estiman cobertura, error familiar, potencia, ventaja detectable y tamaños de referencia. `result.json` conserva los motivos de limitación y la recomendación, si corresponde.
- La [auditoría de 2017](results/research-feasibility-0.6.0/audit/yearly.csv) verifica la anomalía de frecuencia usando información disponible al cierre de las velas. El [detalle mensual](results/research-feasibility-0.6.0/audit/monthly.csv) y las [comprobaciones de origen](results/research-feasibility-0.6.0/audit/coverage.csv) conservan los recuentos y controles de unidades.

## Order Flow Research · 0.5.0

**Hipótesis archivada por evidencia insuficiente.** Se cerraron las seis investigaciones anteriores y todo 2025 permanece reservado. El estudio de eventos mide la recuperación posterior a ventas agresoras en BTC/USDT y ETH/USDT spot a 15 minutos. No añade una estrategia ejecutable. Consultá el [protocolo previo](docs/protocolo-0.5.0.md), el [informe estadístico](docs/informe-0.5.0.md) y la [decisión](results/order-flow-0.5.0/events/result.json).

Desde la raíz del proyecto, con el entorno instalado, usá una carpeta nueva para cada reproducción. La simulación sintética inicial funciona sin datos de mercado. Los pasos posteriores requieren los ZIP y CHECKSUM mensuales de la caché local de Binance Spot en los cuatro intervalos desde agosto de 2017 hasta diciembre de 2024 inclusive. Los históricos y resultados no se incluyen en Git. Estos comandos no usan red ni API privadas.

```powershell
.\.venv\Scripts\python.exe research/calibrate_050.py results/mi-flujo
.\.venv\Scripts\python.exe research/audit_050.py results/mi-flujo/inputs
.\.venv\Scripts\python.exe research/study_050.py results/mi-flujo
.\.venv\Scripts\python.exe research/verify_050.py results/mi-flujo
```

1. `calibration.json` conserva el hash del diseño, la potencia y la cobertura. Si falla la calibración, el estudio continúa únicamente como diagnóstico exploratorio.
2. `inputs/` contiene fuentes, anomalías y recortes continuos verificados. El formato ampliado de CSV añade `quote_asset_volume`, `number_of_trades`, `taker_buy_base_asset_volume` y `taker_buy_quote_asset_volume` a las seis columnas originales. El lector admite los dos esquemas completos. Los históricos previos y sus hashes permanecen intactos.
3. `events/signals.csv` permite reconstruir cada decisión y, cuando corresponde, el control, las aperturas y los retornos. `counts.csv` incluye los años sin pares por símbolo. `comparison.csv` separa años, activos y regímenes. Las columnas terminadas en `_bp` están en puntos básicos. El desequilibrio y desplazamiento son fracciones. Delta y CVD se expresan en unidades del activo base. El CVD se reinicia al comenzar cada tramo.
4. El verificador independiente contrasta señales con los recortes originales, comprueba las ventanas y reconcilia costos. La presión agresora observada representa operaciones ejecutadas. No permite reconstruir profundidad, cancelaciones ni spread del libro de órdenes.

## Regímenes de mercado y calibración estadística · 0.4.1

**2025 sigue cerrado.** EMA 20/50 y Donchian 20/10 quedan con evidencia insuficiente. Los estados de mercado solo se usan para diagnóstico. Consultá el [plan previo](docs/protocolo-0.4.1.md), el [informe cuantitativo](docs/informe-0.4.1.md), la [comparación de cohortes](results/regimes-0.4.1/summary/comparison.csv) y las [métricas por régimen](results/regimes-0.4.1/summary/by_regime.csv).

Desde la raíz del proyecto, con el entorno instalado, ejecutá los pasos en orden y usá una carpeta nueva para cada réplica. Solo el primer comando necesita red si faltan archivos anteriores a 2021. Se puede omitir con la caché completa.

```powershell
.\.venv\Scripts\python.exe research/fetch_041.py
.\.venv\Scripts\python.exe research/catalog_041.py results/mi-041/catalog
.\.venv\Scripts\python.exe research/study_041.py results/mi-041/catalog results/mi-041/market
.\.venv\Scripts\python.exe research/calibrate_041.py results/mi-041/synthetic
.\.venv\Scripts\python.exe research/compare_041.py results/mi-041
```

- La descarga admite reanudación y verifica SHA-256. El catálogo requiere también los 96 originales mensuales de 2021 de la instalación de 0.2.0 en `market-data/`. Conserva únicamente días completos por serie. Los archivos `sources.csv`, `issues.csv` y `segments.csv` registran origen, anomalías y tramos válidos. La alineación intradía se comprueba dentro del rango solicitado. Una apertura anómala fuera de él queda registrada por el inventario y no invalida un recorte sano.
- El estudio requiere el plan archivado en `results/lab-0.3.0/plan.toml`, las cuatro ventanas locales correspondientes, `results/study-0.4.0/experiments.jsonl` y `results/study-0.4.0/tables/classification.csv`. Los históricos y los resultados locales están excluidos de Git. Una instalación sin esos insumos puede ejecutar la calibración sintética y los tests por separado.
- `market/labels.csv` usa los 21 cierres previos. La dirección, la volatilidad y la persistencia son ejes superpuestos. `market/regimes.csv` atribuye el cambio de equity y los costos a cada día y los cierres al día de salida. Su `net_return` es la contribución sobre el capital inicial. `market/episodes.csv` contiene el retorno desde el inicio de cada episodio continuo. Las magnitudes porcentuales están en fracción y los importes en USDT.
- `synthetic/` contiene calibración de la media, Sharpe y error familiar. `summary/` contiene las tablas comparativas, intervalos exploratorios y clasificación. El [informe](docs/informe-0.4.1.md) documenta los supuestos y límites de cada medición.

## Robustez estadística y validación · 0.4.0

**2025 permanece reservado.** Ninguna estrategia pasó a la fase siguiente. Consultá el [informe estadístico](docs/informe-0.4.0.md), la [auditoría de rechazos y sizing](docs/sizing-0.4.0.md), la [clasificación](results/study-0.4.0/tables/classification.csv) y el [protocolo futuro](docs/protocolo-futuro-2025.md). El [plan previo](docs/protocolo-0.4.0.md) conserva los filtros de 0.3.0. La validación interna ya fue examinada y no acredita desempeño futuro.

Desde la raíz de esta copia local, con el paquete instalado y los registros de 0.2.0 y 0.3.0 disponibles, reproducí el estudio en directorios nuevos. Ejecutá cada etapa solo si terminó correctamente la anterior.

```powershell
.\.venv\Scripts\python.exe research/replay_040.py --output results/mi-estudio
.\.venv\Scripts\python.exe research/inference_040.py results/mi-estudio --output results/mi-estudio/stats --draws 10000 --seed 4003 --blocks 10 5 20
.\.venv\Scripts\python.exe research/summary_040.py results/mi-estudio --stats results/mi-estudio/stats --output results/mi-estudio/tables
```

El estudio oficial se encuentra en [results/study-0.4.0](results/study-0.4.0/). Los scripts usan los archivos de esta instalación, excluidos de Git. Se necesitan `results/historical-0.2.0/backtests.csv`, sus TOML de `configs/`, el plan, JSON y órdenes de `results/lab-0.3.0/`, además de los recortes verificados y ZIP originales en `market-data/` para los cuatro períodos del plan y el rango continuo del 25 de marzo de 2023 al fin de 2024. No hay descarga automática ni sustitución por ejemplos sintéticos. El entorno y los hashes de entrada figuran en [environment.json](results/study-0.4.0/environment.json).

1. `replay_040.py` reconcilia las referencias y simula 1.704 trayectorias. `experiments.jsonl`, `orders.csv` y `trades.csv` se unen por ID. En `daily.npz` cada ID contiene retornos simples diarios de estrategia y control, en ese orden. El walk-forward registra el ID de desarrollo y solo arrastra información de indicadores.
2. `inference_040.py` guarda intervalos, [distribuciones](results/study-0.4.0/stats/distributions.jsonl) y [contrastes](results/study-0.4.0/stats/multiple_testing.csv). Usá otra salida para análisis exploratorios con otras semillas, réplicas o bloques. Los índices son comunes por rango. No se unen períodos.
3. `summary_040.py` exige la matriz y el diseño estadístico congelados. Exporta auditoría, concentración, tamaños, sensibilidad paramétrica, walk-forward, clasificación y [gráfico de intervalos](results/study-0.4.0/tables/excess.svg). Los retornos, pesos y drawdowns de los archivos se expresan en fracción, los costos en USDT y las recuperaciones en horas.

### Configurar el tamaño de posición

Los TOML individuales y del laboratorio admiten una tabla opcional de primer nivel. Por ejemplo, para limitar el desembolso inicial al 25 % del equity disponible, incluida la comisión de compra, agregá lo siguiente.

```toml
[sizing]
model = "budget"
fraction = 0.25
```

Con `model = "equity"`, la fracción es nominal y la comisión se paga aparte. Usá `fraction = 0.50` para 50 %. El rango admitido es (0, 1]. Con `model = "fixed"` omití la fracción. Si falta la tabla se conserva el nominal fijo. El campo `order_notional` sigue siendo obligatorio y solo determina la entrada con tamaño fijo. La reserva se redondea hacia abajo. Cada señal ENTER calcula su nominal al cierre y solo puede ejecutarse en la apertura siguiente.

Las métricas distinguen decisiones, HOLD, entradas, salidas, intenciones de entrada consecutivas, órdenes presentadas, ejecutadas, rechazadas y vencidas. El identificador de intención y el nominal solicitado se guardan por orden. Las señales repetidas siguen generando intentos individuales. Las expiradas nunca se presentan.

## Laboratorio cuantitativo

El comando `lab` combina las estrategias, activos, frecuencias, períodos y escenarios del [plan TOML](examples/lab.toml). El [protocolo previo](docs/protocolo-0.3.0.md) fija las hipótesis, reglas, calentamientos, umbrales y límites estadísticos. El [informe técnico](docs/informe-0.3.0.md) analiza la matriz publicada.

Desde el proyecto, con el entorno instalado y los originales de 0.2.0 en el catálogo local, ejecutá una corrida en un directorio nuevo.

```powershell
.\.venv\Scripts\quant-backtest.exe lab examples/lab.toml --output results/mi-laboratorio
.\.venv\Scripts\quant-backtest.exe lab results/mi-laboratorio/plan.toml --catalog market-data --output results/mi-replica
```

El catálogo se resuelve desde el TOML. Al mover el plan, usá `--catalog` para indicar la raíz desde el directorio de ejecución. El laboratorio trabaja sin red. Reconstruye los recortes a partir de los ZIP en caché y verifica los hashes, el manifiesto y los originales. Si empezás con un catálogo vacío, usá `data fetch` para cada activo, intervalo y rango exacto del plan. Por ejemplo, para la primera serie del desarrollo ejecutá `quant-backtest data fetch BTC/USDT 1h --start 2022-01-01 --end 2023-01-01`.

Cada bloque `[[periods]]` usa fechas TOML UTC sin comillas, con fin exclusivo. Se requieren fases `development` y `validation` ordenadas, disjuntas y con al menos una ventana por fase. Cada corrida empieza en efectivo, con calentamiento nuevo. El límite de investigación es el 1 de enero de 2025 a las 00:00 UTC, fin exclusivo. También se aplica a backtests individuales y llamadas directas al motor. La última vela de 2024 puede terminar exactamente en ese límite.

Configurá un bloque por estrategia y uno por escenario, con `base` y `stress` obligatorios. Los costos de estrés deben aumentar al menos una tasa y mantener o aumentar las demás. Los ejemplos incluyen un control de costo cero. El nominal por orden es fijo por defecto. Los rechazos por falta de saldo quedan en el registro.

| Salida | Uso |
| --- | --- |
| `plan.toml` y `experiments.jsonl` | Copia del plan y registro incremental de cada experimento completado. El identificador se calcula con SHA-256 de parámetros efectivos, versión, metadatos de la ventana, datos, capital y costos. Las réplicas de la misma configuración conservan el ID. |
| `orders.csv` | Señales de las estrategias convertidas en órdenes, incluidas ejecuciones, rechazos y vencimientos, enlazadas por ID. |
| `comparison.csv` | Una fila por experimento. Incluye todas las métricas, controles y el retorno de estrés correspondiente a cada combinación. Los retornos, el drawdown y las exposiciones son fracciones. |
| `results.json` | Versiones, hash del plan, resultados y métricas de los tres controles por experimento. |
| `equity.svg` y `drawdown.svg` | Escenario base por ventana, activo e intervalo. Se grafica el equity al cierre diario y el mayor drawdown de los cierres del día. Cada panel tiene escala propia. Las métricas usan todas las velas. |
| `report.md` | Comparación de riesgo y retornos, muestras insuficientes, costos, regímenes y conclusiones del filtro. |

Los controles pasivos incluyen efectivo, Buy and Hold con el saldo completo después de reservar la comisión y Buy and Hold con peso medio equiparado. Este último se calcula a posteriori y se usa exclusivamente para el análisis. `market_exposure` mide tiempo en posición y `mean_weight` mide el promedio de la fracción de equity invertida al cierre. El retorno del subyacente se conserva como referencia de precio. Cada control aplica los costos correspondientes a sus propias ejecuciones.

Si falla una ventana, quedan el plan y los experimentos completados. Corregí el problema y repetí el plan en un directorio nuevo. Para auditar una réplica, compará los identificadores, el hash del plan y las versiones registradas.

## Históricos públicos de Binance Spot

La CLI admite `BTC/USDT` y `ETH/USDT` en `15m`, `1h`, `4h` y `1d`. Las fechas se interpretan a medianoche UTC con inicio inclusivo y fin exclusivo. Por ejemplo, `--end 2025-01-01` termina con el 31 de diciembre de 2024. Para esta investigación usá solo recortes previos a la reserva. Se admiten días UTC completamente transcurridos. El cliente usa los ZIP públicos mensuales de Binance Vision y recurre a los diarios cuando el mensual aún no existe. La publicación depende del calendario de Binance. [Binance Public Data](https://github.com/binance/binance-public-data#spot)

```powershell
.\.venv\Scripts\quant-backtest.exe data fetch BTC/USDT 1h --start 2023-03-25 --end 2024-01-01
.\.venv\Scripts\quant-backtest.exe data update market-data/processed/BTCUSDT/1h/2023-03-25_2024-01-01 --end 2025-01-01
.\.venv\Scripts\quant-backtest.exe data list
.\.venv\Scripts\quant-backtest.exe data verify market-data/processed/BTCUSDT/1h/2023-03-25_2025-01-01
```

`--root` cambia el catálogo local, que por defecto está en `market-data/`. `data verify` sin rutas verifica todo el catálogo y devuelve un error si falla cualquier dataset. `data update` publica un nuevo rango, conserva la versión anterior y reutiliza los ZIP y checksums ya disponibles. Una descarga fallida deja disponibles los archivos previamente verificados para reintentar. Los errores transitorios de red tienen hasta tres intentos.

Los ZIP y `.CHECKSUM` se conservan tal como se descargaron bajo `market-data/raw/binance-spot/`. Los directorios de `market-data/processed/` contienen `ohlcv.csv` y `manifest.json`. Cada manifiesto registra cobertura en UTC, hashes del CSV y de los originales, URLs, recortes aplicados y unidad de timestamp por fuente. La verificación sin red reconstruye el CSV con los originales y compara los hashes y la procedencia. La API REST pública y los datos del día en curso quedan fuera de esta integración. Si Binance corrige un ZIP publicado, la caché local conserva la versión capturada. Para inspeccionar la revisión del proveedor se puede descargar en un catálogo separado mediante `--root`. [Checksum y revisiones de Binance Vision](https://github.com/binance/binance-public-data#checksum)

El cargador de Binance valida apertura, cierre, alineación y continuidad tanto dentro de un archivo como entre archivos. Espera milisegundos hasta el 31 de diciembre de 2024 y microsegundos a partir del 1 de enero de 2025. Ante un hueco o un cierre irregular dentro del rango solicitado, conserva la fuente original y detiene la publicación del CSV. El [informe de la versión](docs/informe-0.2.0.md) detalla las excepciones encontradas y los tramos limpios procesados. [Formato spot de Binance Vision](https://github.com/binance/binance-public-data#spot)

Para usar el catálogo en un backtest, reemplazá `csv` por `dataset` en el TOML. Indicá un directorio procesado relativo al TOML o una ruta absoluta. El activo y la temporalidad deben coincidir con el manifiesto.

```toml
[data]
symbol = "BTC/USDT"
interval = "1h"
dataset = "../market-data/processed/BTCUSDT/1h/2023-03-25_2025-01-01"
```

Conservá los bloques `[account]`, `[costs]` y `[strategy]` de los ejemplos. Ejecutá `quant-backtest backtest ruta/al/experimento.toml --output results/mi-corrida`. El backtest comprueba el SHA-256 y la cobertura del CSV. `experiment.json` registra también el hash del manifiesto. El campo `underlying_return` es `último cierre / primera apertura − 1`, una referencia pasiva de exposición total al precio durante la ventana, sin costos. La rentabilidad de la estrategia es `net_return`, sobre todo el capital simulado y con sus costos.

Para reconstruir los tramos históricos, las cuatro reconciliaciones y los 24 backtests publicados, ejecutá desde el proyecto:

```powershell
.\.venv\Scripts\python.exe research/run_020.py --output results/historical-0.2.0-replay
```

La investigación local usa los datos públicos bajo los términos de Binance Vision. El proveedor limita su uso a investigación y otros fines no comerciales en las condiciones publicadas. [Términos de Binance Vision](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md)

## Contrato de datos

- CSV delimitado por comas, codificado en UTF-8, con las seis columnas `Timestamp,Open,High,Low,Close,Volume` y opcionalmente el conjunto completo de cuatro campos adicionales de 0.5.0. El encabezado admite mayúsculas o minúsculas, espacios alrededor de los nombres y cualquier orden de columnas.
- Cada timestamp identifica **la apertura**. Usá ISO 8601 con segundos y zona explícita, por ejemplo `2024-01-01T00:00:00Z` o `2023-12-31T21:00:00-03:00`. Se aceptan hasta seis decimales de segundo. El cargador normaliza a UTC antes de detectar duplicados y comprobar la cadencia.
- `interval` indica una duración fija, por ejemplo `30s`, `15m`, `1h`, `1d` o `1w`. El mercado se modela como continuo. Los huecos, duplicados, desorden, filas incompletas o sobrantes, valores no finitos y rangos OHLC inválidos detienen la corrida con la línea del CSV. Los precios son positivos y el volumen es no negativo.
- Cada CSV representa un activo y una temporalidad. `symbol` identifica la serie en los resultados. El cargador supone que ya confirmaste el activo, la procedencia, que las velas están cerradas y que el timestamp publicado corresponde a su apertura.

## Arquitectura

| Módulo | Responsabilidad |
| --- | --- |
| `data.py` | Carga, validación, normalización a UTC e identificación del CSV por hash. |
| `binance_vision.py` | Cliente público y validación de ZIP, checksums y timestamps spot. |
| `datasets.py` y `dataset_cli.py` | Caché, versiones procesadas, verificación desde originales y comandos de históricos. |
| `config.py` | Configuración TOML, validación de parámetros y construcción de las estrategias de ejemplo. |
| `engine.py` | Secuencia de apertura y cierre, órdenes pendientes y auditoría del experimento. |
| `sizing.py` y `diagnostics.py` | Nominal, reserva, señales, conciliación independiente, concentración y recuperación. |
| `walk_forward.py` y `bootstrap.py` | Calentamiento contiguo, remuestreo diario emparejado, estadísticos y ajuste de Holm. |
| `regimes.py` y `calibration.py` | Estados diarios causales, atribución por episodio y calibración Monte Carlo de la inferencia. |
| `order_flow.py`, `flow_events.py` y `flow_inference.py` | Presión agresora, emparejamiento cronológico, retornos posteriores y calibración por grupos anuales. |
| `research/*_050.py` | Auditoría de archivos de velas, calibración previa, estudio de eventos y verificación independiente. |
| `research/*_041.py` | Ampliación histórica, inventario, reproducción de EMA y Donchian y comparación entre cohortes. |
| `research/*_040.py` | Reproducción histórica, ventanas cronológicas, inferencia múltiple y tablas de decisión. |
| `strategies.py` | Interfaz `Strategy`, señales y estrategias de referencia. |
| `lab.py` y `lab_report.py` | Planes, matriz de simulaciones, controles pasivos, registro y comparaciones. |
| `portfolio.py` | Órdenes, posiciones, operaciones cerradas, efectivo y snapshots de cuenta. |
| `execution.py` | Fill a partir del precio disponible y modelo de comisiones y slippage. |
| `risk.py` | Validación del efectivo y de las transiciones de posición. |
| `metrics.py` | Análisis de la curva de equity y estadísticas de operaciones con Pandas y NumPy. |
| `reporting.py` y `cli.py` | Reportes reproducibles y punto de entrada de terminal. |

### Secuencia, ejecución y contabilidad

Las fórmulas siguientes describen órdenes simples. Para una entrada protegida, el motor evalúa además disparadores de mercado en la apertura y el rango antes de valorar el cierre. Sustituí `Open_salida` por la referencia de salida en el bruto y el slippage. En las ventas automáticas, la señal original identifica la instrucción de protección. Con `intrabar=True`, la hora de ejecución identifica la apertura de la vela que contiene el evento y se desconoce el instante exacto. El [protocolo](docs/protocolo-0.7.0.md) detalla la prioridad y los precios.

1. El motor empieza con el efectivo inicial y una posición de tamaño cero. Para cada vela, intenta primero la orden pendiente del cierre anterior usando solo el precio de apertura.
2. Al cierre, valúa la posición con `Close` y llama a `on_close` con la vela completada y un snapshot inmutable de la cuenta. Una señal puede crear una orden para la apertura siguiente. En velas contiguas, `signal_at` y `executed_at` pueden tener el mismo timestamp. `signal_bar` identifica la vela anterior y la secuencia es cierre, señal y apertura siguiente. El modelo supone latencia cero entre esos eventos. [QuantConnect, reconciliación de simulaciones y ejecución](https://www.quantconnect.com/docs/v2/writing-algorithms/live-trading/reconciliation#look-ahead-bias)
3. La compra usa el nominal cotizado definido por el modelo de tamaño. La cantidad es `nominal / precio_ejecutado`. El efectivo requerido es `nominal + comisión`. La venta cierra toda la cantidad. Se permiten fracciones y se mantiene una sola posición long por corrida, sin apalancamiento.
4. Tasas en puntos básicos, con `10 000 bps = 100 %`. El precio ejecutado es `Open × (1 + slippage_bps/10000)` en la compra y `Open × (1 − slippage_bps/10000)` en la venta. La comisión de cada lado es `nominal ejecutado × fee_bps/10000`. El slippage ya está incorporado en los precios ejecutados. También se registra como `cantidad × abs(precio_ejecutado − Open)` para el desglose de costos.
5. Una orden se intenta una vez. Si falta efectivo o se pide una transición incompatible con la posición, se rechaza y se registra el motivo. Una señal en la última vela puede dejar una orden `expired`. Al finalizar, una posición abierta conserva su valuación al último cierre y los costos de entrada ya pagados. Los costos de una salida futura quedan fuera de esa valuación.

El equity es `efectivo + cantidad × Close`. Por operación, el PnL bruto es `cantidad × (Open_salida − Open_entrada)` y el neto es `ingreso de venta después de comisión − costo de compra incluida la comisión`. El PnL realizado suma las operaciones cerradas. El no realizado es `valor de mercado − costo de compra incluida la comisión` para la posición abierta y cero con la cuenta plana. La contabilidad usa `Decimal` con 34 dígitos significativos y sin redondeo a lotes. Las métricas JSON y los gráficos usan valores de punto flotante.

### Estrategias

- `buy_and_hold` emite una compra en el primer cierre y mantiene la posición. Si la orden se rechaza, la estrategia termina sin posición.
- `ema_crossover` usa cierres y EMA incrementales con `α = 2/(período + 1)`. Cada EMA arranca en el primer cierre. Tras completar el calentamiento de la EMA lenta, compara dos valores consecutivos ya calentados. Entra cuando la EMA rápida cruza hacia arriba estando plana y sale cuando cruza hacia abajo estando comprada. Los valores predeterminados son `fast = 20` y `slow = 50`.

En el TOML individual, usá `[strategy]` con `name` y los parámetros del bloque correspondiente de [lab.toml](examples/lab.toml). La biblioteca incluye también `donchian`, `bollinger`, `rsi`, `macd` y `momentum`. Los parámetros de umbral de Momentum se expresan como fracción y los del RSI en puntos entre 0 y 100. Las reglas precisas y sus limitaciones están en el [protocolo](docs/protocolo-0.3.0.md).

Para agregar una estrategia, implementá `on_close(candle, account)` y devolvé `Signal.HOLD`, `Signal.ENTER` o `Signal.EXIT`. Guardá en la instancia el estado de indicadores y construí una instancia nueva por corrida.

```python
from decimal import Decimal

from quant_backtest.data import load_market
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.strategies import Signal


class MiEstrategia:
    def on_close(self, candle, account):
        if account.quantity == 0 and candle.close > candle.open:
            return Signal.ENTER
        return Signal.HOLD


market = load_market("examples/btc_usdt_sintetico.csv", "BTC/USDT", "1d")
result = run_backtest(
    market, MiEstrategia(), initial_cash=Decimal("10000"),
    order_notional=Decimal("1000"),
    costs=ExecutionCosts(entry_fee_bps=10, exit_fee_bps=12, slippage_bps=5),
)
```

Para invocarla desde TOML, agregala a `LIBRARY` en `strategies.py`, validá los parámetros en el constructor e indicá su etiqueta y color en `lab_report.py` si va a aparecer en la matriz. Mantené el estado basado en los eventos ya recibidos, también al preparar datos externos o indicadores.

## Métricas

Las cantidades monetarias se expresan en moneda cotizada. Retornos, drawdown, exposición y win rate son fracciones en JSON. La serie comienza con el capital inicial y agrega un punto por cierre, incluyendo los períodos sin posición. Sean `E₀` el equity inicial, `Eₜ` el equity al cierre `t`, `rₜ = Eₜ/Eₜ₋₁ − 1`, `N` la cantidad de velas y `A = 365 × 86400 / duración_de_vela_en_segundos`.

| Campo | Fórmula y convención |
| --- | --- |
| Capital inicial, final y efectivo final | `E₀`, `Eₙ` y saldo líquido al último cierre, respectivamente. |
| Rentabilidad neta y PnL neto | `Eₙ/E₀ − 1` y `Eₙ − E₀`. El PnL neto suma el realizado y el no realizado. |
| PnL bruto | `PnL neto + comisiones + slippage` de todas las ejecuciones. Separa costos del recorrido a precio de referencia conservando las cantidades efectivamente simuladas. |
| Operaciones y win rate | Cantidad de ciclos compra–venta cerrados y `ganadoras / operaciones cerradas`. Se clasifican con PnL neto. Los empates cuentan en el denominador. |
| Profit Factor y expectancy | `suma de ganancias / abs(suma de pérdidas)` y PnL neto promedio por operación cerrada, respectivamente. |
| Ganancia y pérdida promedio | Medias de las operaciones netas positivas y negativas, respectivamente. La pérdida promedio se expresa con signo negativo. |
| Rachas | Mayor cantidad consecutiva de operaciones positivas o negativas. Un empate interrumpe ambas rachas. |
| Drawdown y máximo | `1 − Eₜ / max(E₀, …, Eₜ)` y el máximo de la curva. Se reportan como magnitudes positivas. |
| Sharpe | `√A × media(r) / desviación_estándar_muestral(r)`, con tasa libre de riesgo cero. |
| Sortino | `√A × media(r) / √media(min(r, 0)²)`, con objetivo cero y todos los períodos en el denominador. [CFA Institute, The Sortino Ratio](https://rpc.cfainstitute.org/-/media/documents/code/gips/the-sortino-ratio.pdf#page=1) |
| Calmar | `((Eₙ/E₀)^(A/N) − 1) / max_drawdown`, usando todo el horizonte de la corrida. En series cortas puede dar valores muy sensibles al período. [Mutual Fund Directors Forum, Assessing Risk in Equity Funds](https://www.mfdf.org/docs/default-source/default-document-library/publications/white-papers/measuringrisk.pdf#page=39) |
| Costos y exposición | Suma de comisiones y slippage, incluidos los de posiciones abiertas. Exposición es `velas cerradas con posición / N`. Con salidas intravela es una cota inferior del tiempo en mercado. |

Sharpe, Sortino y Calmar requieren al menos dos retornos. Un denominador cero o un ratio fuera del rango numérico se representa como `null`. Esto incluye Profit Factor cuando no hay pérdidas y Calmar sin drawdown. Sin operaciones cerradas, win rate y expectancy son `null` y las rachas valen cero. Sin ganancias o pérdidas, el promedio de esa categoría es `null`.

## Reportes y alcance

- Terminal con capital, PnL, retorno, drawdown, exposición, operaciones, órdenes y costos.
- `equity.csv` y `drawdown.csv` con las series completas y `equity.svg` y `drawdown.svg` para abrir en el navegador.
- `orders.csv` con órdenes ejecutadas, rechazadas y vencidas. `trades.csv` contiene las operaciones cerradas y permite unirlas por identificadores de entrada y salida.
- `metrics.json` con las métricas y `experiment.json` para identificar y repetir la corrida.

El motor de estrategias de la CLI simula operaciones spot en un solo activo por corrida, con fills completos y liquidez suficiente al precio modelado. El volumen se valida y queda disponible al cierre. El slippage es fijo. Quedan fuera el spread variable, la cola de órdenes, los fills parciales, el impacto de mercado y la latencia. Las curvas usan cierres y pueden omitir pérdidas intravela. El motor conserva en memoria la serie, los snapshots y el historial. Para evaluar una cuenta de fondeo concreta habría que modelar su calendario, límites y reglas de valoración. La [hoja de ruta](ROADMAP.md) detalla los siguientes pasos.
