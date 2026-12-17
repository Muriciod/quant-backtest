# Quant Terminal 0.27.0 · Discovery Lab

17 de diciembre de 2026 UTC · Windows x64 · Rama `cx/quant-0270`

Implementación publicada y verificada en GitHub en [`7f5018bfea74d9dab8d063c646148299640939d8`](https://github.com/Muriciod/quant-backtest/commit/7f5018bfea74d9dab8d063c646148299640939d8). El registro de la entrega se añadió después de contrastar el hash remoto.

**El laboratorio quedó operativo. ASD-01 terminó con cero candidatos.** Una de las tres evaluaciones exteriores llegó a operar y perdió 48,27 USDT simulados. Se conservaron las elecciones en efectivo, todas las configuraciones descartadas y la réplica. La fase de confirmación independiente permanece cerrada.

[Guía de uso](discovery-lab-user-guide.md) · [Arquitectura y variables](discovery-lab-architecture.md) · [Validación y costos](discovery-lab-validation.md) · [Registro previo](protocolo-asd-01.md) · [Resumen de resultados](../results/discovery-0.27.0/summary.json)

## Cómo empezar

Abrí `dist\QuantTerminal\QuantTerminal.exe` y elegí **Discovery Lab → Sintético → Equilibrado → Iniciar investigación**. Podés minimizar la ventana. Para interrumpir el trabajo y continuar más tarde, elegí **Pausar**. En **Historial** podés abrir el piloto local, verificar su ficha, repetirlo en otro diario o exportar los detalles. La versión portable permite ejercicios sintéticos sin históricos. Para reproducir ASD-01 necesitás los dos archivos locales registrados.

![Progreso del laboratorio durante el ejercicio con ruido compartido](quant-terminal/discovery/activa.png)

## Qué se implementó

- Un generador de reglas con variables, modelos, umbrales y condiciones de abstención predefinidos. Los ejercicios sintéticos admiten cinco símbolos, siete intervalos, ocho escenarios y tres objetivos. Se eligió scikit-learn con cuatro estimadores y una búsqueda finita reproducible. El [análisis de alternativas](discovery-lab-architecture.md) explica por qué se prescindió de Optuna y de bibliotecas adicionales de boosting.
- Validación cronológica anidada. Se purgan las etiquetas que llegan a la frontera y se aprende la escala en cada ajuste. Dos ventanas interiores determinan la regla por corte. Se guarda la elección antes de medirla en el exterior, con capital reiniciado, costos base y adversos, comparación con efectivo y compra pasiva. El motor de contado audita las órdenes. El resultado exterior nunca dirige la búsqueda.
- Cuatro perfiles de recursos, detección de hardware, límites, ejecución por procesos, pausa, parada y recuperación. El diario SQLite registra versiones, semillas, parentescos, intentos truncados, errores y huellas. Las investigaciones y exportaciones quedan fuera del repositorio, de OneDrive y de los datos originales.
- Modos Simple y Avanzado con explicaciones, comparación, curvas, operaciones y motivos cuantificados de descarte. La importancia describe el ajuste. No establece causalidad. Las investigaciones no se transfieren al agente. Funciona sin Codex, servicios de IA, claves o cuentas financieras.

## Qué encontró ASD-01

El [protocolo y presupuesto](https://github.com/Muriciod/quant-backtest/commit/07cac41bd3ff1023f39932e3dcd3ae6e1ff83086) preceden al cálculo económico. El [dictamen técnico](https://github.com/Muriciod/quant-backtest/commit/da2c5ec498eded4bf6e5dcf4c43431d3efbb09cb) precede al acceso histórico. La [matriz de cobertura](../results/discovery-0.27.0/coverage.csv) distingue 70 combinaciones de activo, instrumento y frecuencia. El único conjunto utilizado para entrenar con precios históricos fueron las 8.760 velas horarias por activo de BTCUSDT y ETHUSDT de contado de 2022. Ambos calendarios coincidieron sin huecos.

La pregunta fue si el precio subiría entre las aperturas de entrada y salida, separadas por cuatro horas. Se dejó una hora adicional después de la vela de decisión. Dos grupos de cuatro y siete variables combinan retornos, posición en el rango, volatilidad, volumen relativo y hora UTC. Se compararon regresión logística regularizada y boosting de árboles pequeños. La grilla fijada en 16 configuraciones por corte quedó por debajo del techo de 100. Se completaron 48 evaluaciones interiores, tres exteriores y 97 ajustes.

| Exterior de 2022, UTC | Elección | Cierres | Neto base | Neto adverso | Pasiva base |
|---|---|---:|---:|---:|---:|
| 19 ago – 2 oct | Efectivo | 0 | 0 % | 0 % | −4,529 % |
| 3 oct – 16 nov | Efectivo | 0 | 0 % | 0 % | −2,022 % |
| 17 nov – 31 dic | Logística 11 | 4 | −0,483 % | −0,713 % | −0,357 % |
| **Promedio por corte** | | | **−0,161 %** | **−0,238 %** | **−2,302 %** |

El procedimiento perdió frente al efectivo. Evitar dos períodos de caída explica la diferencia frente a la compra pasiva. En el último corte, sobre 10.000 USDT simulados, el bruto ya era negativo y las fricciones sumaron 12,73 USDT. El Brier de 0,250417 tampoco mejoró la referencia constante de 0,250000. El promedio de los tres cortes incluye los ceros y no representa un retorno anual ni una curva continua.

**Se descartaron los 48 ensayos internos.** El motivo principal fue riesgo en 26, cantidad insuficiente de operaciones en 18 e inestabilidad en 4. Algunas reglas incumplieron varias condiciones. Comparar estas variantes como si fueran 48 hipótesis independientes exageraría la evidencia. La réplica reprodujo las 51 huellas. Se conciliaron de forma independiente 19.580 órdenes por ejecución, incluidos comparadores y escenarios de costos.

| Trabajo | CPU de cálculo | Resultados locales | Tope registrado |
|---|---:|---:|---|
| Calibración sintética | 759,42 s | 20.152.767 bytes | 3.600 s y 256 MiB |
| Piloto y réplica en conjunto | 35,48 s | 18.247.680 bytes | 7.200 s y 1 GiB |

El piloto tardó 11,30 s activos y alcanzó 353,20 MiB residentes entre trabajadores. La réplica tardó 11,17 s. Las cifras dependen del equipo. El [detalle de la validación](discovery-lab-validation.md) distingue el tiempo de pared, el muestreo de CPU y la holgura de los presupuestos.

## Qué permiten concluir las pruebas

1. **Cálculo y registro.** Pasaron las 838 pruebas originales y 136 nuevas, 974 en total. Se alteraron datos futuros y se inyectaron errores de contabilidad y de diario. La calibración completó 256 trayectorias, 25.296 ajustes y ocho escenarios. En las cuatro nulas hubo 42 netos positivos de 384 exteriores y cero candidatos conjuntos observados. Con 32 trayectorias por escenario, el límite superior marginal del 95 % para al menos un falso candidato todavía es 10,7 %.
2. **Ventana.** Se verificaron 1366 × 768, 1920 × 1080 y 2560 × 1440, ambos temas y modos, teclado, escalas, contraste, estados y navegación. Se corrigió un botón de historial fuera del área visible. Se repitieron 162 controles con captura en el ejecutable, más 27 en la ubicación de entrega.
3. **Distribución.** Desde el ZIP extraído en una ruta con espacios y acentos se probó la acción de apertura de Windows, sin Python en PATH. Se verificaron los cuatro modelos, la minimización, el cierre, la interrupción del proceso padre y la reanudación. Las 75 evaluaciones de la campaña sintética recuperada coincidieron con una réplica continua, sin duplicados ni hijos huérfanos. También se probó la compatibilidad con un perfil temporal de 0.26.0.

El control artificial fuerte pasó los tres cortes en 28 de 32 trayectorias. La señal parcial lo hizo en 1 de 32. La cobertura empírica de los intervalos de diagnóstico fue de 76,04 % a 87,50 % frente al 90 % nominal. Esto limita la inferencia aun sobre los procesos simulados. No se acreditó potencia para un efecto real mínimo ni control conjunto de falsos descubrimientos.

## Capturas de la aplicación

Imágenes de la ventana real con perfiles de prueba. **Todas son sintéticas**. Corresponden a varias ejecuciones. La fila favorable del historial es el control con señal artificial conocida. Las cifras de ASD-01 están en la tabla histórica de este informe.

| Recorrido | Capturas |
|---|---|
| Configurar y observar | [Configuración](quant-terminal/discovery/configuracion.png) · [Activa](quant-terminal/discovery/activa.png) · [Pausada](quant-terminal/discovery/pausada.png) |
| Entender la clasificación | [Descartadas](quant-terminal/discovery/descartadas.png) · [Detalle de modelo](quant-terminal/discovery/detalle.png) · [Explicación del descarte](quant-terminal/discovery/motivos.png) |
| Revisar y reproducir | [Finalizada](quant-terminal/discovery/finalizada.png) · [Estadísticas](quant-terminal/discovery/estadisticas.png) · [Historial](quant-terminal/discovery/historial.png) · [Interrumpida](quant-terminal/discovery/interrumpida.png) |

## Distribución local y límites

| Archivo o carpeta | Bytes | MiB |
|---|---:|---:|
| `dist\QuantTerminal\QuantTerminal.exe` | 18.877.833 | 18,00 |
| `dist\QuantTerminal`, incluida la carpeta `_internal` | 168.311.279 | 160,51 |
| `dist\QuantTerminal-0.27.0-windows-x64.zip` | 72.521.682 | 69,16 |

SHA-256 del ZIP local `a4bede01df6cd358bde54c518e78d155f4de74548aa5d455f28ed509e70d00eb`. Se conserva su archivo `.sha256`. La [receta de compilación](quant-terminal-build.md) explica cómo comprobar la copia concreta. Se preservaron `dist\QuantTerminal-0.26.0` y su ZIP original. Los binarios y diarios privados quedan fuera de Git.

Se probó un equipo Windows 11 x64 con Ryzen 7 5800XT, 16 hilos y unos 32 GiB. Se necesita WebView2 Runtime y .NET Framework 4.6.2 o posterior. El ejecutable carece de firma Authenticode. Se simuló la desconexión del control web sin cambiar la red del equipo. Quedan por verificar otras configuraciones físicas de pantalla, lectores de pantalla y otros equipos.

**Decisión científica.** Conservar el resultado adverso. La muestra ya estudiada, el sesgo de supervivencia y la falta de profundidad y reloj de recepción impiden extrapolarlo. La [política](research-policy.md) habilita solo A y B en el ámbito registrado. Se excluyeron todo 2025, OI-01, los pilotos L2 y los emparejamientos protegidos. No se descargó mercado ni se iniciaron capturas. El siguiente trabajo propuesto es mejorar la calibración sintética con un presupuesto nuevo y verificar la portabilidad. Ninguna promoción, operación real ni apertura de la fase C está autorizada.
