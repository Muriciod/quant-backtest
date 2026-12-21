# Quant Terminal 0.32.0 · Alpha Discovery Engine Repair

21 de diciembre de 2026 UTC · Windows 11 x64 · [Guía de uso](guia-cal-032.md) · [Evidencia pública](../results/discovery-0.32.0/README.md)

[Implementación publicada y verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/40c2469c8a5d83150ce17fc27f783fca4ea19117) · `40c2469c8a5d83150ce17fc27f783fca4ea19117`. Este registro posterior identifica la revisión del código entregado. El EXE, el portable y los archivos privados permanecen en el equipo del titular.

**Estado técnico implementado y verificado.** La distribución local abre con doble clic, audita los resultados guardados, ejecuta comprobaciones sintéticas y muestra dónde se pierde una señal conocida. El piloto acotado terminó una vez. La calibración prolongada requiere inicio y confirmación del titular en el EXE.

**Estado científico desfavorable.** No recomiendo otra exploración histórica con este buscador. En el piloto la variante recuperó más mecanismos en total, pero falló todas las interacciones y retrocedió en ambas tendencias. Sigue sin acreditarse el máximo de falsas candidaturas. El protocolo no permite promover un resultado reducido a investigación histórica, fase C, agente o trading.

## Qué abrir

1. Abrí `dist\QuantTerminal\QuantTerminal.exe`. Conservá a su lado la carpeta `_internal`.
2. En **Discovery Lab → Diagnóstico del investigador → Abrir diagnóstico** ya está la comparación. En **Seguir una señal** mirá *Flujo en ambos sentidos* e *Interacción de flujo y volumen*. En **Avanzado** podés identificar la regla, el corte, los horarios UTC, el umbral y cada componente del puntaje.
3. Para auditar la primaria elegí **Historial ASD-05 → Auditar** en la fila **773777B1**. La etiqueta distingue el diario local verificado de la evidencia publicada. Abrir el informe no dispara una réplica.
4. Para compartir por chat elegí **Exportar ZIP compacto → Abrir carpeta**. El archivo del piloto tiene 540.155 bytes. La exportación completa de 15.301.732 bytes agrega despachos, lotes y controles. El ZIP de auditoría tiene 13.697 bytes. Quedan en `%LOCALAPPDATA%\QuantTerminal\discovery\diagnosis`, fuera de Git y OneDrive.
5. En **Nueva comprobación** podés repetir tres ejemplos ficticios con 180 ensayos por versión. Se estiman 15–45 s con dos trabajadores y el límite inicial es de tres minutos. El trabajo nocturno tiene su propio diálogo y muestra cuotas, RAM disponible, reserva de disco y tiempo antes de confirmar.

## Qué falló y qué cambió

**Cobertura.** Las 3.400 calibraciones anexas a ASD-05 registraron 208.124 propuestas brutas y 204.000 ensayos. Cada campaña repartía 60 entre tres cortes de 12 + 8. Hubo 41.339 intentos adaptativos. La agenda dejaba poco espacio para la regla buscada. En el caso bidireccional del piloto, la referencia nunca propuso la cláusula correcta en 102 cortes. La regla causal sola y la insertada sin prioridad pasaron en 34/34 campañas. La variante la propuso y eligió en 102/102 cortes. En interacción la inserción volvió a ganar 34/34, pero ninguna versión propuso la combinación en 102 cortes. El mejor padre activo de la variante nunca fue de flujo en ese escenario. [Matriz de equivalencias, controles y pruebas de desarrollo](diagnostico-cal-032.md).

**Cambio de diseño.** Se conservaron la [referencia 0.31.0](../quant_terminal/discovery/diagnosis/reference.json) y sus 32 huellas. La [variante de CAL-032](../quant_terminal/discovery/diagnosis/engine.py) cubre doce familias al inicio, prueba especialistas y una confirmación del mejor padre activo y evita repetir una misma firma activa entre padres. La puntuación, el desempate, el efectivo, la poda, los costos, el margen, el apalancamiento, el riesgo y la ejecución en i+2 siguen iguales. La variante queda en el laboratorio ficticio. No se alteró ASD-05 ni se corrigió una pérdida observada cambiando la estrategia.

**Selección.** En Long, 0.32 propuso una regla equivalente y elegible en 102/102 cortes. Ganó 75. En los otros 27, una regla con mayor puntaje ganó por Donchian 19 veces, FVG cinco y expansión tres. Identificar la EMA exacta es más exigente que capturar una tendencia genérica. En los casos escaso, débil y caduco también aparecieron fallos de actividad, neto o vigencia exterior. Se preservan por separado las alertas de ejecución, los rechazos de estrategias y las abstenciones.

**Primeros 120 Long.** Las dos reglas admitían ambos lados. Sus cierres interiores ya eran 52/0 y 44/0, y los exteriores 68/0 y 52/0. Al emparejar corte, reloj, horizonte y boosting sin segunda rama, los grupos dieron 9.477/0 y 6.270/1. En el conjunto de boosting con ambos sentidos, 2.904 de 9.174 ensayos tuvieron algún Short. Se verificó el signo de la regresión continua, la caché, la reflexión y la coherencia de los residuales de los 203 cierres. Sin evidencia de doble inversión. La dirección de los vetos previos no quedó registrada. No se puede atribuir cada ausencia de Short a un pronóstico, a la regla o a un límite de cartera.

**4 h, generalistas y reglas simples.** Entre 775 elegibles hubo 700 de 4 h, 666 generalistas y 461 sin confirmación. Las tasas por 100 ensayos fueron 1,932 a 4 h frente a 0,198 a 15 min y 0,031 a 1 h. La cuenta conjunta facilita alcanzar 15 cierres y seis días. La subhora tiene mayor fricción y exige 21 pb estimados frente a 15. Cada confirmación agrega 0,10 pb de penalidad y puede reducir oportunidades. En el control de 720 horas de posición por reloj, 1 h y 4 h dieron el mismo neto. La adaptación, 128 firmas entre los 775 elegibles y la falta de horas de exposición de los descartes impiden atribuir una ventaja causal propia a 4 h. [Denominadores, cohortes, firmas y puntuaciones reconstruidas](auditoria-asd-05.md).

## Qué muestran los pares

El [protocolo](protocolo-cal-032.md) y la [receta](../quant_terminal/discovery/diagnosis/recipe.json) quedaron publicados en [c39a0b3](https://github.com/Muriciod/quant-backtest/commit/c39a0b3557bb516ab2f8ade132419c56e21c2179) antes de abrir el piloto con [99d3cda](https://github.com/Muriciod/quant-backtest/commit/99d3cda2021d381764d95e0cb5e5ac8e9d4ab6d0). El [registro de resultados](https://github.com/Muriciod/quant-backtest/commit/e546344f936d27b1043648a253ebaa7280c0007c) conserva la decisión y la evidencia adversa.

| Unidad de comparación | 0.31.0 | 0.32.0 | Diferencia en puntos porcentuales, IC descriptivo del 95 % |
|---|---:|---:|---|
| Recuperación de señales fuertes | 59/170 · 34,71 % | 105/170 · 61,76 % | +27,06 [−2,87 a +48,38] |
| Falsa candidatura en nulos | 0/170 | 0/170 | 0 [−16,16 a +16,16] |
| Long | 29/34 | 17/34 | −35,29 [−58,75 a −2,99] |
| Short | 30/34 | 27/34 | −8,82 [−35,51 a +20,14] |
| Ambos sentidos | 0/34 | 34/34 | +100 [+75,82 a +100] |
| Localizada | 0/34 | 27/34 | +79,41 [+47,58 a +92,42] |
| Interacción | 0/34 | 0/34 | 0 [−12,09 a +12,09] |

Cada uno de los 354 pares usó el mismo panel y calendario para ambas versiones. Hubo 21.240 ensayos por versión a 60 por campaña, con 21.645 y 21.271 propuestas brutas por colisiones. Los otros 14 pares son diagnósticos. En positivos hubo 65 ganancias y 19 pérdidas exclusivas. El límite inferior simultáneo de la diferencia fue −7,76 pp. Cada señal causal fuerte pasó 34/34. El límite superior de la variante fue 76,70 % en Long y 19,51 % en interacción, ambos por debajo del 80 % exigido. En cada nulo, 0/34 deja el superior en 19,51 %, por encima del 5 % admisible. [Criterios, intervalos, datos por control y costos](validacion-cal-032.md).

**Escala pendiente.** La noche de uso único estima tres a seis horas con dos trabajadores y tope de ocho horas activas. Usa 2.014 pares reducidos, 200 por escenario principal y 14 diagnósticos. Otros tres comparan 60, 180 y 101.100 ensayos por motor en un mismo mercado de 730 días. Puede precisar las tasas reducidas y contrastar cómo cambia la cobertura al ampliar el presupuesto. Solo uno de esos pares alcanza la escala completa. El programa de referencia de 2.000 pares completos sigue pendiente, unas 3.713 horas de CPU extrapoladas. No se inició ni se programó ninguna de esas corridas. Las semillas del piloto están consumidas y no se repetirán por el resultado.

## Aceptación técnica

La suite completa con `python -m pytest -q --durations=12` aprobó **1.526 pruebas en 380,03 s**, 97 más que la línea de base. Las pasadas previas aprobaron 1.523 en 358,40 s y 1.524 en 360,07 s. Se añadió el control de liquidez de los once perfiles y después dos regresiones de auditoría y alcance de reglas mixtas. Se conservaron las pruebas anteriores. Las expectativas de versión, recursos de diagnóstico y cantidad de documentos se actualizaron para la nueva distribución.

| Verificación | Evidencia y alcance | Resultado |
|---|---|---|
| Punto de partida | [Alcance previo](cal-032-alcance.md), main local y remoto en `50814b72ceb1552a7fa48b678c557b2ceae65f73`, árbol limpio, 1.429 pruebas iniciales en 324,87 s. [Fixtures previos](../tests/test_cal_reference.py) y hashes de fuentes y contratos | Aprobada |
| Fuente ASD-05 | [Auditoría](auditoria-asd-05.md), SQLite de solo lectura, vista consistente, 214.654 eventos, esquema, cadena, manifiesto, SHA256SUMS y huella del resultado. El ZIP y el diario físicos conservaron sus SHA-256. Se verificaron 190.495 propuestas, 101.100 ensayos, 101.037 configuraciones y 6.965 podas | Aprobada |
| Conciliación independiente | [Pruebas](../tests/test_cal_audit.py). 203 cierres, 161 Long, 42 Short, 79 ganancias y 124 pérdidas. Bruto −1.137,972146 y neto −1.318,096407 USDT. Media de tres cuentas de 10.000 USDT de −4,39365 %. Error máximo 1,245 × 10⁻³⁰ frente a tolerancia 10⁻¹⁶ USDT. Tres pérdidas aun sin costos y una liquidación de ETH | Aprobada |
| Fallos de integridad | Esquema desconocido, alteración, ZIP truncado, ZIP ajeno y discrepancias de huella en pruebas. Con una copia sin ZIP, el EXE mostró «Auditoría bloqueada», explicó el motivo y ocultó la exportación | Aprobada |
| Reloj y ejecución | [Economía](../tests/test_cal_economy.py), [margen](../tests/test_multi_margin.py) y [señales](../tests/test_multi_signals.py). Futuro alterado, reflexión, purga, marcas, funding, huecos, 2R, liquidación, apalancamiento y riesgo. No se resuelve el orden intravela ausente | Aprobada |
| Búsqueda ciega | [Pruebas del motor](../tests/test_cal_engine.py) y [entrada del trabajador](../tests/test_cal_runtime.py). El selector solo recibe el prefijo, el diseño, el corte, la versión, el flujo de propuestas y los tamaños. Ningún modelo recibe la semilla del mercado o la verdad. Las seis elecciones se sellan antes de evaluar controles exteriores | Aprobada |
| Decisión y registro | [Estadística](../tests/test_cal_statistics.py), [recibos](../tests/test_cal_publication.py) y [exportaciones](../tests/test_cal_share.py). Se conciliaron 354/354 pares ya cerrados, orden, cantidades, decisiones y huellas sin recalcular la reserva | Aprobada, dictamen desfavorable |
| Escritura y recuperación | [Prueba de procesos](../qa/cal_recovery.py). Un trabajador frente a dos con pausa, interrupción deliberada del coordinador y reanudación. Igualdad de recibos y huella científica. Cargos anteriores conservados. El bloqueo de escritor y la secuencia evitan confirmar un lote dos veces | Aprobada |
| Aplicación y lectura sin conexión | [Interfaz](../tests/test_cal_terminal.py), 86 documentos locales, nueve filtros, navegación por teclado, temas, modos, controles de cierre, comparación y exportación. Sin instalación de Python para el usuario | Aprobada en Windows 11 x64 |
| Trabajo prolongado | Configuración, estimación, rechazo sin confirmación, presupuesto y reserva única verificados. Se abrió el diálogo y se volvió atrás. La ejecución completa depende del inicio del titular | Preparado, sin ejecutar |
| Escala científica | Desarrollo de 60 y 180, medición a tiempo igual y 1.500 ensayos por motor sobre un panel de 730 días. Piloto de 60, con 63 días y relojes de 1 h y 4 h | Sin certificación de 101.100 |

**Controles de economía.** A nominal fijo, 1×, 2×, 3×, 5× y 10× produjeron el mismo neto de 64,413685 USDT. La garantía necesaria varió por perfil. Con exposición ampliada, los perfiles registrados de 3×, 5× y 10× llegaron a 1,5000×, 2,0000× y 2,3265× en aislado y cruzado. Una regresión técnica adicional redujo el volumen cotizado de 9.000.000 a 800.000 en la misma trayectoria. Los once perfiles quedaron limitados a 7,99840031 unidades por activo, con exposición máxima 0,400032×, riesgo de 17,196561 USDT y neto de 34,365131 USDT. Esto permite variar exposición también en 1× y 2× conservando el límite de riesgo. La receta carece de perfiles ampliados para esos dos multiplicadores. Se preservó el resultado económico de cada campaña.

**Costo medido.** En el piloto se registraron 42.480 despachos en 12.296 eventos. Duración activa 1.328,01 s, CPU 1.999,36 s, máximo de RAM 616,95 MiB y diario de 30.846.976 bytes. La referencia hizo 28,94 ensayos por segundo de CPU de búsqueda y la variante 22,69. La instrumentación adicional costó entre 0,14 y 0,34 s de CPU por par pequeño en desarrollo. La traza por dirección corresponde a ventanas de ejemplo, sin almacenar una fila por vela de cada ensayo. El ZIP completo conserva los lotes. [Detalle y limitaciones de las mediciones](diagnostico-cal-032.md).

## Verificación en Windows y distribución local

[Pasos de compilación](quant-terminal-build.md) · [Arquitectura](discovery-lab-architecture.md) · [Recorrido del EXE](../qa/cal_window.py) · [Lectura desde Historial](../qa/cal_history.py)

- Windows 11 Pro x64, 16 procesadores lógicos, 32.690 MiB físicos. CPython 3.11.8 y PyInstaller 6.22.3 en entorno separado. Se comprobó el entorno con `pip check`. PyInstaller avisó de tres módulos ausentes también en el entorno fuente, `pycparser.lextab`, `pycparser.yacctab` y `scipy.special._cdflib`. Las rutas de cálculo, estadística, auditoría y exportación probadas funcionaron en el portable.
- En la primera compilación la lista de filtros aparecía en orden alfabético tras serializar el JSON. La vista ahora sigue el orden causal de la regla. El cierre con el diario grande también excedió el tiempo de QA. Se evitó recargar los diarios sellados al cerrar, se liberaron cachés y se mantuvo el aviso para trabajos activos.
- La revisión independiente detectó dos fallos adicionales. Se reprodujo un `KeyError` del ZIP de una práctica con tres abstenciones. La auditoría ahora inicia cada importe en cero y lo contrasta con la cuenta. Se comprobó el circuito en el EXE, con 3/3 cortes en efectivo, 0,00 USDT y un ZIP válido. La regla mixta se mostraba solo por su primera moneda. Al filtrar por ETH, la configuración 18 de 0.32 en el tercer corte del ejemplo de interacción ahora indica **BTC + cruce EMA en 5 activos**. La auditoría desglosa los 18.621 ensayos generalistas, 42.297 exclusivamente especialistas y 40.182 mixtos. Ningún cambio modifica el selector ni las decisiones del piloto.
- Desde el ZIP verificado y extraído en una carpeta nueva, con un perfil aislado y sin Python en PATH, se probó WebView2 en Simple oscuro y Avanzado claro. Las vistas principales se verificaron a 1366 × 768 y 1920 × 1080 con escalas de 100, 125 y 150 %. No se detectaron desbordes, etiquetas ausentes o controles recortados. Contraste mínimo entre las muestras medidas 4,95 a 1. Las capturas reales se conservan localmente fuera del repositorio y de OneDrive.
- La prueba continua terminó en 14,50 s. La pausada volvió desde Historial y terminó en 16,73 s activos. Ambas dieron `9e6338de7d49d181b047609525f0e333f0b630d291b3aa889c727cdfcb952e33`. La cancelada quedó sin informe. Se comprobó el cierre de los procesos de las tres pruebas. La verificación local de ASD-05 desde Historial tomó 31,53 s incluida la navegación, con copias temporales verificadas.
- Se revisaron los tres cortes de los 17 ejemplos incluidos. En las 51 vistas se contrastaron ambas rutas con las decisiones guardadas, incluida la primera etapa marcada para cada mecanismo observable. Navegar entre ellas no creó campañas.
- El portable limpio incluye 17 ejemplos y todas las estadísticas del piloto. Con una copia verificada del diario local se accedió al par 354 y se exportó el piloto completo en 16,62 s. Se verificaron sumas internas y ausencia de rutas privadas en los informes. Las preferencias, bases de datos y capturas quedan fuera del paquete.
- Se preservaron las siete carpetas y ZIP de 0.25.0 a 0.31.0. Antes y después de instalar la nueva carpeta en `dist` se verificaron los SHA-256, CRC y la coincidencia de cada archivo de las ocho distribuciones con su ZIP. El inicio normal desde el Explorador abrió la ventana en 1,52 s. El proceso principal usó 198,1 MiB. Sin puertos TCP en escucha ni procesos hijos tras el cierre.

| Archivo local | SHA-256 |
|---|---|
| `dist\QuantTerminal\QuantTerminal.exe` · versión de archivo y producto 0.32.0 | `a9e088f7a23802aec1365ea1cac2df485a369ca701ecad83a0df05e6fa70367e` |
| `dist\QuantTerminal-0.32.0-windows-x64.zip` · 73.868.081 bytes, 1.066 archivos | `f35c801e3473093d7ca1ea899a0aa9c8f8fac1e852ee6f016401784e9093cc21` |

El archivo `.zip.sha256` acompaña al portable. Los hashes identifican esta compilación local sin firma Authenticode. Se requieren WebView2 y .NET Framework del sistema. No se probaron otras versiones de Windows ni se modificaron servicios, energía o configuración del equipo.

No se descargaron ni revaluaron precios históricos. No se consultaron retornos de descartes. Se preservaron 2025, OI, L2 y todos los protocolos y resultados previos. El resultado de CAL-032 evalúa la capacidad de descubrimiento en paneles ficticios. La rentabilidad de una estrategia futura sigue sin determinarse.
