# Quant Backtest · Quant Terminal

Quant Backtest es mi laboratorio para investigar estrategias de criptomonedas. Su motor de Python prueba reglas de compra y venta con datos históricos de precio y volumen. En cada momento usa la información que ya estaba disponible, simula los costos de operar y genera reportes que permiten repetir y revisar cada prueba.

## Quant Terminal 0.30.0 · Alpha Discovery V2

Abrí `dist\QuantTerminal\QuantTerminal.exe` y elegí **Discovery Lab → Alpha Discovery V2 → Investigación histórica exploratoria ASD-04 → Deep Research nocturno · 8 h**. Esperá los 360 registros verificados, revisá el presupuesto y pulsá **Iniciar Deep Research**. Mantené el equipo encendido y sin suspensión. Podés cerrar la ventana y seguir, o pausar y recuperar desde Historial V2.

**La primaria está pendiente del titular.** Con cuatro trabajadores el plan de ocho horas comprende 108.000 ensayos, con techo global de 120.000 intentos incluidos reintentos. Reservá 12 GiB libres, incluidos 8 GiB de margen. No se conectan cuentas ni se descargan datos. La calibración reducida de 18 campañas ficticias es inconclusa para ese tamaño. Una estrategia perdedora queda fuera aunque supere una referencia peor. El resultado puede ser efectivo en todos los cortes.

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

Quiero verificar la aplicación en más equipos Windows y mejorar la medición de falsos descubrimientos con experimentos sintéticos. En históricos se admiten la primaria de [ASD-04](docs/protocolo-asd-04.md), su réplica y las reproducciones autorizadas de [ASD-03](docs/protocolo-asd-03.md), [ASD-01](docs/protocolo-asd-01.md) y [ASD-02](docs/protocolo-asd-02.md). Se mantiene la pausa de las demás líneas, la reserva de todo 2025 y el bloqueo de operaciones reales. [Hoja de ruta](ROADMAP.md) · [Documentación técnica y reproducción de estudios](TECHNICAL_GUIDE.md)
