# Quant Backtest · Quant Terminal

Quant Backtest es mi laboratorio para investigar estrategias de criptomonedas. Su motor de Python prueba reglas de compra y venta con datos históricos de precio y volumen. En cada momento usa la información que ya estaba disponible, simula los costos de operar y genera reportes que permiten repetir y revisar cada prueba.

## Quant Terminal 0.34.0 · Adaptive Alpha Research Engine

**Research Lab → Futuros reales → Procesamiento local → Deep Research · 8 h** prepara [ASD-07](docs/protocolo-asd-07.md). El inicio requiere confirmación personal en el EXE. El paquete portable se construye con la [guía de compilación](docs/quant-terminal-build.md). La carpeta de datos de desarrollo permanece separada del programa. El presupuesto identifica la unidad para los diarios y ZIP. La recomendación de procesos usa [mediciones específicas](results/discovery-0.34.0/README.md) para el SSD del perfil y el HDD secundario.

- BTC, ETH, NEAR, AVAX y LINK, futuros perpetuos USDⓈ-M en 15 min, 1 h, 4 h y 1 día. Se investiga persistencia multidiaria, reversión del movimiento residual y recuperación tras shocks. Swing recibe el 60 % de las propuestas iniciales y Day el 40 %. Scalping requiere un ejercicio ficticio.
- Los lotes usan solo el desarrollo para proponer contrastes y descartar repeticiones. Se registran entradas, pagos, márgenes, motivos de descarte y requisitos de cada modelo. La cuenta simulada parte de 10.000 USDT. El laboratorio local funciona con cero invocaciones remotas. [Estado de Codex](docs/codex-cli-034.md).
- **Estado científico exploratorio.** El [diagnóstico de ASD-06](docs/diagnostico-asd-06.md) explica el agotamiento y el fallo diario. La selección se congela antes de un eventual exterior de 2024, ya utilizado. [CAL-034](docs/validacion-cal-034.md) recuperó tres de cinco mecanismos fuertes en un piloto reducido. Quedan pendientes la evaluación final de calibración y una muestra económica independiente. Se preservan 2025 y 2026.

El [control histórico de integración](results/discovery-0.34.0/README.md) completó 36 casos sobre 2023 y verificó 135 ajustes. Cuatro casos tuvieron neto positivo y 32 negativo en base. La campaña del titular sigue pendiente.

[Guía de Research Lab](docs/guia-asd-07.md) · [Informe de entrega](docs/informe-0.34.0.md) · [Fundamento](docs/factibilidad-asd-07.md) · [Datos](docs/preflight-asd-07.md) · [Verificación técnica](docs/qa-asd-07.md) · [Protocolo de calibración](docs/protocolo-cal-034.md)

## Quant Terminal 0.33.0 · Autonomous AI Research Lab

La [primaria ASD-06 auditada](docs/auditoria-asd-06.md) finalizó sin candidatas. El [informe de entrega](docs/informe-0.33.0.md) conserva la configuración original de Research Lab y la distribución portable. Las simulaciones ficticias siguen disponibles sin históricos. Una nueva búsqueda histórica requiere registro y autorización prospectivos.

- Cinco perpetuos USDⓈ-M. BTC, ETH, NEAR, AVAX y LINK en 1, 5 y 15 min, 1 h, 4 h y 1 día, con huecos localizados. Desarrollo 2021–2022, validación interior 2023 y exterior exploratorio 2024 solo para finalistas congeladas. Muestra reutilizada. 2025 y 2026 excluidos.
- Catorce reglas editables, búsqueda de pares y secuencias, modelos locales, cuenta común con funding, costos adversos, diario reanudable, gráficos y ZIP de evidencia. La CLI instalada tiene sesión ChatGPT pero carece de aislamiento verificable. El canal automático permanece bloqueado. El procesamiento local no necesita API.
- **Sin certificación ni ventaja confirmada.** CAL-032 sigue desfavorable. CAL-033 recuperó la interacción conocida en un caso con evidencia insuficiente. La [primaria ASD-06](docs/auditoria-asd-06.md) cerró con 10.660 cargos y cero candidatas exteriores. Las dos estrategias que operaron en 2024 perdieron antes de costos. La tercera se abstuvo por prefijo insuficiente.

[Guía de Research Lab](docs/guia-asd-06.md) · [Informe de entrega](docs/informe-0.33.0.md) · [Evidencia](results/discovery-0.33.0/README.md) · [Protocolo](docs/protocolo-asd-06.md) · [Datos](docs/preflight-asd-06.md) · [Reglas](docs/reglas-asd-06.md) · [Cuota](docs/codex-cli-033.md) · [Pruebas históricas](docs/qa-asd-06.md) · [Auditoría](docs/auditoria-cal-032.md) · [Calibración](docs/validacion-cal-033.md) · [Compilación](docs/quant-terminal-build.md)

## Quant Terminal 0.32.0 · Alpha Discovery Engine Repair

En **Discovery Lab → Diagnóstico del investigador → Abrir diagnóstico** se conserva el piloto. **Seguir una señal** muestra dónde se perdió. La [calibración nocturna de 2.017 pares](docs/auditoria-cal-032.md) ya se completó y auditó. La comprobación breve ficticia sigue disponible. Los resultados del piloto que siguen corresponden a un conjunto distinto.

**Dictamen científico desfavorable.** En 170 campañas fuertes emparejadas de 60 ensayos por motor, la recuperación fue 59/170 en 0.31 y 105/170 en 0.32. El cambio de +27,06 puntos porcentuales tiene un intervalo descriptivo del 95 % de −2,87 a +48,38. Retrocedieron Long y Short. Ambos motores fallaron las 34 interacciones. Ninguno produjo falsos en 170 nulos, con precisión insuficiente para acreditar 5 % por escenario. Sin promoción histórica, confirmatoria ni operativa.

[Guía](docs/guia-cal-032.md) · [Entrega y aceptación](docs/informe-0.32.0.md) · [Causas](docs/diagnostico-cal-032.md) · [Protocolo](docs/protocolo-cal-032.md) · [Estadística](docs/validacion-cal-032.md) · [Evidencia](results/discovery-0.32.0/README.md) · [Compilación](docs/quant-terminal-build.md)

## Quant Terminal 0.31.0 · Multi-Strategy Alpha Discovery

La primaria de ASD-05 terminó sin candidatura. En **Discovery Lab → Historial ASD-05 → Auditar** se verifican el diario y el informe ya guardados. La [conciliación independiente](docs/auditoria-asd-05.md) obtuvo 203 cierres, −1.318,10 USDT netos y −4,394 % de media sobre tres cuentas separadas. Los tres cortes también perdieron sin costos.

La primaria evaluó 101.100 ensayos con dos trabajadores. El laboratorio combina reglas, indicadores y estructura de precios con especialistas y controles generalistas, riesgo conjunto y margen simulado hasta 10×. Usó cinco perpetuos de 2021–2022 en 15 min, 1 h y 4 h. Los 5 min quedan restringidos a ejercicios sintéticos.

[Guía](docs/multi-strategy-user-guide.md) · [Informe](docs/informe-0.31.0.md) · [Protocolo](docs/protocolo-asd-05.md) · [Compositor](docs/strategy-composer.md) · [Margen](docs/futures-margin-engine.md) · [Evidencia](results/discovery-0.31.0/README.md)

## Quant Terminal 0.30.0 · Alpha Discovery V2

Se conserva en `dist\QuantTerminal-0.30.0\QuantTerminal.exe`. La [auditoría posterior](docs/auditoria-asd-04.md) de la primaria ejecutada por el titular verificó 108.000 ensayos y 1.046 cierres exteriores. El promedio por cuenta fue −2,28 % y no hubo candidaturas.

[Guía de uso](docs/alpha-discovery-v2-user-guide.md) · [Informe](docs/informe-0.30.0.md) · [Protocolo](docs/protocolo-asd-04.md) · [Validación](docs/alpha-discovery-v2-validation.md) · [Evidencia](results/discovery-0.30.0/README.md)

## Quant Terminal 0.29.0

La entrega anterior se conserva en `dist\QuantTerminal-0.29.0\QuantTerminal.exe` y sus diarios se pueden abrir en **Historial ASD-03**. Tras aquella entrega el titular ejecutó la primaria. La [auditoría](docs/auditoria-asd-03.md) verificó 720 ensayos interiores y 591 cierres exteriores. No hubo candidatos completos.

[Guía nocturna](docs/guia-investigacion-nocturna.md) · [Informe de 0.29.0](docs/informe-0.29.0.md) · [Protocolo](docs/protocolo-asd-03.md) · [Evidencias](results/discovery-0.29.0/README.md)

## Quant Terminal 0.28.0

Abrí `dist\QuantTerminal\QuantTerminal.exe` y elegí **Discovery Lab → Futuros perpetuos**. Podés ensayar reglas con datos ficticios, leer el informe sin descargar precios o reproducir exactamente el estudio registrado si tenés sus originales locales. El cálculo usa una cuenta virtual compartida de 10.000 USDT. Podés minimizar la ventana y reanudar desde el historial.

**ASD-02 terminó sin candidatos.** Se evaluaron BTC, ETH, NEAR, AVAX y LINK en perpetuos horarios de 2021 y 2022 con horizonte de cuatro horas. Las 48 puntuaciones interiores fueron negativas. La elección fue efectivo en los tres cortes de 2022 y el resultado exterior fue 0 USDT. La réplica coincidió en las 51 huellas. La confirmación sigue cerrada.

[Primeros pasos](docs/quant-terminal-user-guide.md) · [Informe de 0.28.0](docs/informe-0.28.0.md) · [Resultado reproducible](results/discovery-0.28.0/README.md) · [Factibilidad de scalping](docs/factibilidad-scalping-0.28.0.md)

## Contado y demostraciones anteriores

En **Discovery Lab → Sintético → Iniciar investigación** podés probar cómo se entrenan y comparan reglas con precios inventados. Elegí un presupuesto, seguí el progreso, pausá y reanudá desde el historial. Abrí un ID en **Explorador** para ver sus operaciones, costos y motivos de descarte. El cálculo funciona localmente, sin Codex ni servicios de IA.

**El piloto ASD-01 terminó sin candidatos.** Estudió BTC y ETH de contado en 2022. Dos períodos exteriores quedaron en efectivo y el tercero perdió 0,483 % después de costos. El promedio fue −0,161 %. La confirmación independiente sigue bloqueada. [Guía de Discovery Lab](docs/discovery-lab-user-guide.md) · [Informe y capturas](docs/informe-0.27.0.md)

En **Agente IA → Demostración → Iniciar** podés seguir una sesión aparte en cinco mercados ficticios. También podés probar estrategias con los ejemplos de **Backtesting** o explorar gráficos si tenés datos históricos. Todas las operaciones usan capital virtual. [Guía de Quant Terminal](docs/quant-terminal-user-guide.md)

## Cómo instalarlo

En **Windows de 64 bits**, extraé el ZIP portable, dejá la carpeta `_internal` junto a `QuantTerminal.exe` y abrí el ejecutable. Necesitás Microsoft Edge WebView2 Runtime y .NET Framework 4.6.2 o posterior. La demostración funciona sin conexión. Si tenés el repositorio con el código fuente, podés generar el ejecutable siguiendo la [guía de compilación](docs/quant-terminal-build.md).

Para usar solo el motor, abrí PowerShell en la raíz del repositorio con Python 3.11 o posterior. Estos comandos lo instalan y guardan en `results/demo` los reportes de una prueba con datos ficticios.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\quant-backtest.exe examples/buy_and_hold.toml --output results/demo
```

## Qué tengo proyectado

La prioridad es evaluar el procedimiento de ASD-05 y medir su sensibilidad en sintéticos. La primaria y su única réplica requieren inicios independientes del titular. Conservo las investigaciones anteriores y sus condiciones de reproducción. Se mantienen la pausa de otras líneas, la reserva de todo 2025 y el bloqueo de operaciones reales. [Hoja de ruta](ROADMAP.md) · [Documentación técnica y reproducción de estudios](TECHNICAL_GUIDE.md)
