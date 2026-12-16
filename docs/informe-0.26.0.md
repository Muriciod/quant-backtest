# Quant Terminal 0.26.0 · Autonomous AI Paper Trader

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/507e375f05065a7a5bed3547f27041306e4006d9) · `507e375f05065a7a5bed3547f27041306e4006d9` · 838 pruebas aprobadas.

16 de diciembre de 2026 · Windows x64 · [Base 0.25.0](https://github.com/Muriciod/quant-backtest/commit/53c2fb05f86f0cd00be47d2b9d736c566f62bd1a) · Rama de trabajo `quant-0260` · Rama principal `main`

**Para probarlo**, abrí `dist\QuantTerminal\QuantTerminal.exe` con doble clic. Elegí **Agente IA → Demostración → Iniciar**. Podés minimizar la ventana, consultarla desde otra sección y detener la sesión. En **Sesiones** queda el registro local, incluso después de cerrar el programa.

[Guía del agente](ai-trader-user-guide.md) · [Arquitectura y contabilidad](ai-trader-architecture.md) · [Validación y resultados adversos](ai-trader-validation.md) · [Requisitos y compilación](quant-terminal-build.md)

![Panel del agente con una propuesta de entrada en LINK y cuatro mercados en espera](quant-terminal/agente/analizando.png)

## Decisión científica

La demostración permite comprobar la infraestructura técnica sin capital real. **Paper Trading sobre mercados reales sigue pendiente de habilitación científica.** El observador público solo describe BTC y ETH mediante el monitor voluntario. No hay credenciales, adaptadores para enviar órdenes, transferencias, aprendizaje en línea ni entrenamiento con información financiera real.

Se mantiene la [pausa científica](research-policy.md). No se tocaron los resultados ni los protocolos previos, no se accedió al mercado reservado de 2025 y no se calcularon retornos posteriores de OI-01. No se inició la campaña L2I-01 ni se reactivaron las hipótesis archivadas. El uso de un canal como referencia didáctica no modifica su clasificación histórica. La única excepción de aprendizaje automático documentada en AGENTS.md corresponde al ejercicio local con datos generados.

## Auditoría y cambios

Se partió de los documentos de gobierno, la política y auditoría de investigación, la calibración, la evaluación de herramientas, los informes de 0.24.0 y 0.25.0 y las guías de escritorio. Se revisaron el motor por eventos, la contabilidad y los derivados, indicadores, cobertura de flujo y L2, captura pública, vistas y distribución. Las 660 pruebas originales pasaron antes de empezar.

- Se conservaron el motor histórico y los protocolos. Se reutilizaron velas, estructura, VWAP, cálculo del canal, costos, evaluación económica y posición lineal. El cálculo del límite anterior de Donchian se comparte con la regla didáctica. Las pruebas históricas permanecen intactas.
- La nueva sección integra un generador causal de cinco mercados y seis escenarios, seis escalas, actividad con motivos y gráficos de entrada y salida. Los dos motores son el canal de Donchian, que sigue reglas, y una regresión logística explicable, que estima la dirección del siguiente cierre. El modelo se ajusta y recalibra en muestras artificiales separadas.
- Una propuesta debe superar los costos y límites al cierre y otra vez en una apertura posterior. La ejecución admite largos, cortos, vencimiento, stop, objetivo, saltos, latencia, financiación y rechazo por capacidad. La cuenta muestra por separado importes realizados, abiertos y costos.
- Las esperas y los rechazos se registran junto con las operaciones. El diario usa transacciones SQLite, una cadena de huellas y exportación CSV y JSON. Se puede consultar el gráfico al corte exacto de decisión o el recorrido hasta la salida. El archivo de una sesión interrumpida es de solo lectura.
- La ventana se conserva en español. Admite niveles simple y avanzado, temas claro y oscuro, alto contraste, texto grande, reducción de movimiento, ayuda contextual y control desde otra sección. No se instalaron servicios ni se modificó el inicio de Windows.

## Evidencia visual

Las 14 capturas de demostración y recuperación provienen del ejecutable con perfiles de prueba. La imagen del Observador se obtuvo desde las fuentes con un transporte local que identifica los datos como sintéticos. Los horarios de enero de 2000 son sintéticos. Las pantallas corresponden a sesiones distintas. Los casos de fallo se provocaron exclusivamente en copias temporales.

| Captura | Qué conviene mirar |
|---|---|
| [Agente detenido](quant-terminal/agente/detenido.png) | Cuenta inicial y selección de motor, escenario y ritmo antes de operar |
| [Analizando](quant-terminal/agente/analizando.png) | Primera propuesta y espera hasta una apertura válida |
| [Esperando](quant-terminal/agente/esperando.png) | Reloj activo sin oportunidades ni posiciones |
| [Posición abierta](quant-terminal/agente/abierta.png) | Entrada, precio, stop, objetivo y PnL abierto con el reloj pausado |
| [Operación cerrada](quant-terminal/agente/cerrada.png) | Entrada, salida manual y costos en el gráfico |
| [Pérdida por stop](quant-terminal/agente/perdida.png) | Cierre con resultado negativo en el tema claro |
| [Rechazo](quant-terminal/agente/rechazo.png) | Un objetivo que no cubre los costos y el riesgo |
| [Límite por activo](quant-terminal/agente/limite-con-costos.png) | La comisión impide abrir al límite del 10 %. El saldo queda en 10.000 USDT virtuales |
| [Explicación del modelo](quant-terminal/agente/explicacion.png) | Variables, probabilidad de subida, umbrales y motivo de espera |
| [Diario](quant-terminal/agente/diario.png) | Registros del motor, motivos y exportación |
| [Estadísticas](quant-terminal/agente/estadisticas.png) | Capital, caída, costos, pérdidas, aciertos y tamaño de la muestra |
| [Sesión completa con pérdida](quant-terminal/agente/sesion-con-perdida.png) | Un día volátil, 337 cierres, 219 pérdidas y 254 rechazos, con costos y desglose de los cinco activos |
| [Error de escritura](quant-terminal/agente/error.png) | Último corte guardado y estado de error |
| [Sesión interrumpida](quant-terminal/agente/interrumpida.png) | Posición congelada sin reanudación ni orden adicional |
| [Observador con retraso de BTC](quant-terminal/agente/libro-atrasado.png) | Ensayo sin red. La hora de origen invalida BTC mientras ETH mantiene cobertura |

![Una posición sintética llega al stop y cierra con pérdida después de costos](quant-terminal/agente/perdida.png)

## Pruebas y alcance

Se aprobaron **838 pruebas** con las 660 previas y 178 nuevas. Se midieron 504 vistas en tres resoluciones, tres escalas y dos perfiles de accesibilidad. Los tres ciclos combinaron pruebas del motor, de la ventana y del ejecutable, incluidas interrupciones reales de procesos temporales. Se verificaron la minimización, el control desde otras secciones, el cierre cancelado y aceptado, la restauración de preferencias de la versión anterior y la recuperación en otra ventana. [El informe de validación](ai-trader-validation.md) incluye las condiciones, las huellas de reproducción, los recursos y el alcance de las mediciones de pantalla.

En cuatro pasadas de cinco escenarios se obtuvieron las mismas decisiones y cuentas por corte sintético. Entre otros resultados, una sesión volátil de 1.440 minutos con el modelo local tuvo 337 cierres, de los cuales 219 fueron pérdidas, y un resultado de −48,978459 USDT virtuales. Hubo también 720 minutos sin entradas y un caso con 860 rechazos. Los casos usan configuraciones distintas. Ninguno establece la rentabilidad de un motor.

## Entrega local de Windows

| Archivo o carpeta | Bytes |
|---|---:|
| `dist\QuantTerminal\QuantTerminal.exe` | 12.084.817 |
| `dist\QuantTerminal\` completa, 849 archivos | 79.371.891 |
| `dist\QuantTerminal-0.26.0-windows-x64.zip` | 36.319.107 |

SHA-256 del ZIP de esta compilación, también en el archivo `.zip.sha256` contiguo.

`d611642fa3af643942a60844e9121bed82c5bfd89ba4154b5c3e4752a1282137`

Se cotejaron los archivos de la carpeta distribuida con las entradas descomprimidas del ZIP. También se comprobaron los 840 archivos de la copia 0.25.0, guardada en `dist\QuantTerminal-0.25.0\` con su ZIP y su suma de control anteriores. Las compilaciones previas que estén fuera de `dist` se mantienen donde estaban. No se incluyen distribuciones, bases personales ni datasets en Git.

Usá **Extraer todo** si partís del ZIP. El EXE requiere su carpeta `_internal` con el intérprete, NumPy, SQLite, pywebview, el puente y los recursos locales. El equipo requiere Windows x64, .NET Framework 4.6.2 o posterior y WebView2 Runtime. No se añadieron dependencias de ejecución. La verificación de paquetes pasó en los dos entornos. PyInstaller informó dos módulos no encontrados, `pycparser.lextab` y `pycparser.yacctab`. No hicieron falta en los recorridos comprobados. La distribución personal no tiene firma Authenticode.

## Límites y próximos pasos

- La autonomía dura mientras la aplicación esté abierta y el equipo siga funcionando. Una pérdida de energía o un cierre forzado pueden impedir guardar el último minuto en curso. Se conserva el último confirmado. La cadena local permite detectar alteraciones accidentales. No garantiza integridad ante una reescritura deliberada completa.
- El simulador usa velas, costos y capacidad artificiales. No estima prioridad de cola, fills parciales ni rentabilidad esperada. Se mantiene separada la información pública. La verificación de pérdida de sincronía utilizó transporte sintético y no acredita el estado de una conexión externa actual.
- La revisión se hizo en Windows con perfiles aislados y emulación de dimensiones del contenido. Conviene probar otros equipos, escalas físicas y tecnologías de asistencia antes de una distribución más amplia.
- La [política científica](research-policy.md) exige una hipótesis elegible, presupuesto, cobertura, un protocolo prospectivo aprobado y publicado, un preflight sin etiquetas favorable y autorización expresa antes de cualquier evaluación sobre mercados reales. Esta versión no levanta la pausa.
