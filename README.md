# Quant Backtest · Quant Terminal

Quant Backtest es mi laboratorio para investigar estrategias de criptomonedas. Su motor de Python prueba reglas de compra y venta con datos históricos de precio y volumen. En cada momento usa la información que ya estaba disponible, simula los costos de operar y genera reportes que permiten repetir y revisar cada prueba.

Quant Terminal es la aplicación de escritorio del proyecto. En **Agente IA → Demostración → Iniciar** podés ver cómo un agente decide cuándo entrar, salir o esperar en cinco mercados ficticios. El diario registra sus decisiones, costos y resultados. También podés probar estrategias con los ejemplos incluidos o explorar gráficos si tenés datos históricos. Todas las operaciones usan capital virtual. [Guía de uso](docs/quant-terminal-user-guide.md)

## Cómo instalarlo

En **Windows de 64 bits**, extraé el ZIP portable, dejá la carpeta `_internal` junto a `QuantTerminal.exe` y abrí el ejecutable. Necesitás Microsoft Edge WebView2 Runtime y .NET Framework 4.6.2 o posterior. La demostración funciona sin conexión. Si tenés el repositorio con el código fuente, podés generar el ejecutable siguiendo la [guía de compilación](docs/quant-terminal-build.md).

Para usar solo el motor, abrí PowerShell en la raíz del repositorio con Python 3.11 o posterior. Estos comandos lo instalan y guardan en `results/demo` los reportes de una prueba con datos ficticios.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\quant-backtest.exe examples/buy_and_hold.toml --output results/demo
```

## Qué tengo proyectado

Lo próximo es verificar la aplicación en más equipos Windows, con distintas escalas de pantalla y tecnologías de asistencia. A largo plazo quiero evaluar si hay estrategias sistemáticas de corto plazo que funcionen después de costos en BTC, ETH, NEAR, AVAX y LINK. Esa investigación está en pausa hasta contar con datos verificables, presupuesto suficiente y una muestra independiente para confirmar los resultados. Una futura simulación con precios reales también requiere una hipótesis y un protocolo aprobados. [Hoja de ruta](ROADMAP.md) · [Documentación técnica y reproducción de estudios](TECHNICAL_GUIDE.md)
