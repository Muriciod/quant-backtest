# Quant Terminal 0.33.0 · Informe de entrega

23 de diciembre de 2026 UTC · Windows 11 x64 · [Guía de uso](guia-asd-06.md) · [Evidencia](../results/discovery-0.33.0/README.md) · [Arquitectura](discovery-lab-architecture.md)

> Acta de entrega anterior al inicio personal. La [auditoría posterior de la primaria](auditoria-asd-06.md) registra el cierre desfavorable con 10.660 cargos y cero candidatas exteriores.

**ASD-06 queda disponible en la aplicación con los históricos verificados en este equipo.** Se puede iniciar con un clic de confirmación tras revisar la configuración. La noche de ocho horas no se inició durante la entrega. El modo recomendado es **Local**. La CLI detectada no acredita el aislamiento exigido. Todavía no hay candidatas de la investigación completa ni evidencia independiente de una ventaja.

## Investigación histórica

**1. Inicio real.** El módulo Research Lab procesa perpetuos USDⓈ-M con capital ficticio. Tras la confirmación, genera reglas, evalúa, compara, propone modificaciones, congela y cierra sin que el operador deba intervenir. No envía órdenes ni accede a cuentas. Se mantiene separado del agente. También puede terminar sin ninguna regla seleccionada.

**6. Datos.** BTCUSDT, ETHUSDT, NEARUSDT, AVAXUSDT y LINKUSDT. Las 30 combinaciones de contrato e intervalo están parcialmente disponibles en 1, 5 y 15 min, 1 h, 4 h y 1 día. Se verificaron 1.920 archivos mensuales, 170 diarios, 60 paneles de trabajo y 21.915 pagos. El [inventario](preflight-asd-06.md) identifica las interrupciones. Se aceptan tramos continuos y se reinicia el cálculo en cada interrupción. No se inventó la marca de ETH de 5 min del 12 de julio de 2022. La cuenta común exige calendario conjunto.

| Período UTC | Uso autorizado |
|---|---|
| 2021–2022 | Desarrollo y ajuste inicial |
| 2023 | Dos semestres interiores con entrenamiento previo, ampliado y purgado |
| 2024 | Solo cobertura durante QA. En la noche, hasta tres evaluaciones exploratorias de reglas ya congeladas. Sin selección posterior |
| 2025 y 2026 | Excluidos de todo uso de datos de mercado |
| 2027 | Posibilidad prospectiva sin autorización de ejecución |

**7. Búsqueda.** Las catorce [plantillas editables](reglas-asd-06.md) incluyen retroceso y reversión VWAP, barridos, Silver Bullet, bloques y estructura, rango de apertura, Donchian con ATR, tendencia de varios días, compresión, impulso multitemporal, ruptura fallida, flujo y actividad, reacción a niveles y continuación tras consolidación. VWAP ANASHEI V.2 conserva una ficha privada sin reglas operativas inventadas. Se pueden comparar hasta diez reglas humanas.

La agenda inicial prueba parejas simultáneas y secuenciales antes de seleccionar padres. Compara confirmaciones, desfases, sensibilidad de costos y salidas, especialistas por activo, lado y régimen, y la estrategia sin filtro frente a logística, Ridge, árbol y dos variantes de boosting. Los ajustes usan únicamente el entrenamiento previo. Los cierres de las velas superiores se incorporan una vez completados. Un modelo sin suficientes observaciones después de un corte se abstiene. Las comparaciones a frecuencia o exposición igualada son cálculos descriptivos posteriores. No representan ejecuciones adicionales.

**8. Swing.** Se pueden mantener posiciones entre uno y siete días en velas de 1 h, 4 h y 1 día, atravesando sesiones, pagos y fines de semana sin cierre diario obligatorio. La aplicación admite stops por estructura o ATR, objetivos, seguimiento, salida parcial, equilibrio, invalidación y vencimiento. El scalping con velas tiene precisión limitada. Las posiciones de plazo superior quedan para una ampliación futura.

**9. Cuenta.** Un saldo de 10.000 USDT por estrategia y una sola posición simultánea. Long, Short o ambos, margen aislado o cruzado y 1×, 2×, 3×, 5× o 10×. Al calcular el tamaño se reserva como máximo el 0,25 % del saldo para el riesgo previsto por entrada. Un salto puede causar una pérdida mayor. Se separan nominal, margen, riesgo y exposición. Las pruebas usan topes de nominal fijo y variable. Una señal completada en la vela i puede entrar desde la apertura i+2. Se aplican comisión, spread, deslizamiento, cada pago de funding y liquidación aproximada. Las velas de apertura sin transacciones invalidan la candidatura. El margen se reevalúa después de cada pago, incluso si hay varios en una misma vela. [Convenciones de ejecución](protocolo-asd-06.md).

## Estado científico

**10. Cambio demostrado.** En la [noche CAL-032](auditoria-cal-032.md) la interacción no llegó a proponerse en 600 de 600 cortes. La comparación sintética [CAL-033](validacion-cal-033.md) mantuvo la gramática y la cuenta anteriores para aislar el cambio de propuestas. En los cinco casos fuertes, el comparador recuperó dos mecanismos y el buscador con pares recuperó tres, igual que la referencia humana. La diferencia fue una interacción conocida. No mejoró la interacción desconocida ni la señal localizada. Los cinco casos nulos no produjeron falsas candidaturas. Se evaluaron 18 mercados ficticios y 2.430 ensayos. El brazo asistido quedó sin medición.

**11. Alcance.** Un mercado por escenario no acredita los umbrales de detección y falsos positivos. CAL-032 sigue desfavorable. En [QA histórico](qa-asd-06.md), las ocho configuraciones tuvieron pérdidas después de costos en ambos escenarios. Las correcciones y la reproducción acumularon 33 cargos sobre un techo de 100. Se mantuvieron las versiones y pérdidas anteriores, sin reajustar reglas por su desempeño.

Para pasar al exterior se requieren 30 cierres interiores, diez por semestre, neto positivo en ambas mitades y bajo costos adversos agregados, caída máxima de 15 %, ninguna liquidación ni ejecución incierta y neto positivo sin la mejor operación. Se congelan hasta tres trayectorias distintas. Si ninguna cumple, 2024 queda sin abrir. Los intervalos por bloques y el ajuste por multiplicidad son descriptivos. El universo seleccionado, los años ya vistos, los huecos, la dependencia entre estrategias y las aproximaciones de margen, prioridad intravela y marca impiden una interpretación confirmatoria. La fase C permanece cerrada.

## Integración con Codex

**2 y 3. Disponibilidad y cuenta.** Se detectó codex-cli 0.173.0 autenticado con ChatGPT. La [prueba de capacidades](codex-cli-033.md) encontró herramientas aún disponibles bajo restricciones. El modo automático y la llamada mínima permanecieron bloqueados. Las pruebas del transporte usaron un proveedor simulado. El modo local no necesita API ni usa la suscripción. El intercambio manual admite texto y JSON revisados por el usuario.

**4 y 5. Gasto y perfiles.** No se verificó una opción oficial en la CLI instalada que limite el gasto a la cuota incluida. La protección estricta evita las consultas. El consentimiento sobre créditos no sustituye el aislamiento. Si en el futuro se verifica el aislamiento y se autoriza el posible consumo de créditos, cada solicitud se carga antes de enviarla, incluso si falla. Se limitan bytes de contexto y se separan tokens observados y estimados. Un error detiene las llamadas y conserva el trabajo local. No hay compras, ajustes de facturación ni reintentos indefinidos.

| Perfil | Límite nominal por campaña | Disponible para esta noche |
|---|---:|---:|
| Local | 0 | 0 |
| Económico | 5 | 0 |
| Equilibrado | 12 | 0 |
| Deep Research | 25 | 0 |
| Personalizado | 0 a 25 | 0 |

## Operación en este equipo

**12. Almacenamiento.** Los originales adicionales y el registro ocupan unos 830 MB y los paneles derivados otros 639 MB, fuera del repositorio y OneDrive. El perfil Local de fábrica pide 12 GiB libres, incluidos 2 GiB para el diario y los dos ZIP y una reserva de 10 GiB. Para esta noche recomiendo **8.192 MiB en Disco y al menos 18 GiB libres**, manteniendo esos 10 GiB en reserva. Es un límite de consumo, sin preasignación de todo el espacio. Se requieren 5 GiB de RAM disponible. La carpeta portable ocupa unos 174 MB y no contiene los históricos.

El motivo para elevar el límite en este equipo es la cantidad de operaciones que hay que conservar. La búsqueda reserva espacio para los ZIP y deja de incorporar lotes al 40 % de la cuota. Los 2 GiB iniciales permiten unos 81.653 bytes por firma para recorrer las 10.520 de la agenda base. Los seis detalles históricos de Day y Swing ya guardados necesitaron de 5.567 a 281.680 bytes comprimidos, media de 98.104 sin contar el resto del registro. Con 8 GiB hay unos 326.613 bytes por firma antes de ese corte. No se amplía el límite de una campaña iniciada ni se usan rendimientos para elegir el presupuesto.

**13 y 14. Duración recomendada.** Local, 28.800 segundos activos, un trabajador, 57.600 segundos de CPU, 4 GiB de RAM y hasta 120.000 cargos. La agenda base tiene 10.701 propuestas, 10.520 firmas distintas antes de la adaptación. Se probaron uno y dos trabajadores con 72 cargos ficticios por ejecución. La huella económica coincidió y un trabajador fue más rápido en esa prueba. En mezclas de ocho casos históricos el cálculo tardó 7,56 a 11,34 segundos. Equivale a unos 20.300 a 30.500 ensayos en ocho horas al mismo ritmo, sin otras tareas ni gastos de coordinación. Solo recorrer 10.520 al ritmo medio de esas mezclas llevaría de 2,8 a 4,1 horas de simulación. Cambian las cargas según modelo, intervalo, operaciones, competencia por CPU, escritura y controles. La búsqueda puede terminar antes por agenda, almacenamiento u otros límites. La verificación y empaquetado final pueden prolongar el cierre.

**15. Inicio.** Abrí `dist\QuantTerminal\QuantTerminal.exe` y elegí **Research Lab → Investigación → Futuros reales → Procesamiento local**. Conservá Day Trading y Swing Trading, 15 min, 1 h, 4 h y 1 día, ambos lados y los cinco contratos. En **Presupuesto**, elegí **Local**. En **Descubrimiento automático y recursos → Disco (MiB)**, escribí **8192** si contás con al menos 18 GiB libres. Pulsá **INICIAR INVESTIGACIÓN HISTÓRICA** y revisá el resumen. Solo **Confirmar e iniciar ASD-06** arranca la búsqueda. Después podés minimizar la ventana. Evitá que Windows se suspenda. La aplicación no modifica la configuración de energía. En la revisión local, `powercfg /query` mostró `STANDBYIDLE` en cero tanto con batería como con alimentación externa. Según [Microsoft](https://learn.microsoft.com/en-us/windows-hardware/customize/power-settings/sleep-settings-sleep-idle-timeout), ese valor desactiva la suspensión por inactividad. `powercfg /a` indicó que la hibernación estaba deshabilitada. Un reinicio, un corte de energía o la suspensión manual pueden interrumpir la ejecución.

**16 y 17. Entrega para análisis.** En **Historial → Informe → ZIP compacto** o desde **Resultados**, elegí **Abrir carpeta**. La ubicación es `%LOCALAPPDATA%\QuantTerminal\discovery\lab`. El resumen automático se llama `ASD-06-<identificador>-resumen-<huella>.zip`. Compartí únicamente el resumen de la campaña histórica después de revisarlo. Contiene reglas ejecutables, resultados, motivos de descarte, comparaciones, evidencia de finalistas y archivos CSV, JSON, Markdown y HTML. Reservá el ZIP `-privado-`, el diario, las fichas y los históricos en el equipo.

## Estado técnico

**18. Regresión.** La base de 0.32.0 aprobó 1.526 pruebas. La ejecución completa posterior con Python 3.11.8 y `python -m pytest --tb=short --durations=12` aprobó las **1.748 pruebas en 825,54 segundos**, sin exclusiones. Se conservan las anteriores y se incorporan 222. El grupo de laboratorio aprobó 234, incluidas doce existentes. Estas cifras se superponen.

En las primeras pasadas hubo discrepancias de recursos de empaquetado y de reproducción mientras se integraban cambios. Se ajustaron los recursos de la prueba y se verificó el cotejo de detalles sin incluir duraciones. Dos pruebas de procesos anteriores agotaron su plazo en un equipo muy ocupado. Pasaron aisladas y juntas en la ejecución completa sin cambiar sus tiempos máximos. Los tiempos de esta máquina dependen de otras aplicaciones en ejecución.

### Tres ciclos de revisión

1. **Motor y aislamiento.** Se revisaron cronología, gramática, firma de reglas, solvencia en cada pago, extremos de marca, órdenes con volumen nulo, control de propuestas repetidas, duración y cierre. La reproducción de un ensayo real coincidió con el detalle guardado. Una prueba separada forzó exclusivamente la identidad elegida en un mercado ficticio para comprobar una sola salida exterior y la prohibición de repetirla. No se cuenta como recuperación científica.
2. **Ventana.** Se revisaron teclado, temas, modos, gráficos, editor y cambio de perfil. El guardado de tema reemplazaba el botón al que acababa de llegar el foco. Una prueba reprodujo la pérdida de foco antes de corregirla. La barra conserva los botones al actualizar sus atributos. Se siguió una regla humana desde el editor hasta la operación y los motivos del descarte.
3. **Distribución.** Se verificó la compilación fuera de la carpeta activa y con perfiles de QA independientes. La ruta histórica se revisó hasta su cuadro de confirmación. El inicio de campañas para verificar la ventana utilizó solo mercados ficticios. Los informes históricos privados, diarios, datos y capturas no se incluyen en Git.

**19. Ejecución en Windows.** Se abrió la carpeta portable extraída en una ubicación externa con la acción de apertura del Explorador, equivalente al doble clic, sin depuración ni Python en PATH. En esta prueba la ventana apareció a los 3,52 s y el proceso principal ocupó 196,9 MiB. Sin puertos TCP en escucha ni procesos hijos al cerrar. Es una medición de apertura, no una estimación de memoria durante la noche. Se requiere WebView2 y .NET Framework. La compilación personal no lleva firma Authenticode.

Se ejecutaron 51 comprobaciones de ventana por perfil, uno con los recursos instalados y otro sin históricos ni CLI. Resoluciones 1366 × 768 y 1920 × 1080 con escala emulada en WebView2 de 100 %, 125 % y 150 %, sin cambiar el escritorio de Windows. Se verificaron texto visible, controles, contraste, navegación, persistencia, modos Simple y Avanzado, temas y gráficos. Se conservaron capturas locales. Las 69 hojas de estilo y scripts del paquete y la extracción coincidieron con los archivos fuente.

Los dos recorridos completaron 12 ensayos ficticios cada uno, sin consultas de IA y con huella económica idéntica `2c25d341aca74c8f045384bc959b529256047410e45da3c6cc90a45c02363de1`. Se comprobaron los cuatro ZIP y se verificó que los compactos excluyeran la descripción privada y los detalles interiores. Tras un corte provocado con dos cargos y un resultado, la recuperación terminó con 12 cargos y 11 resultados únicos. Se verificaron además la cancelación y la confirmación de cierre que guarda la pausa. [Procedimiento](quant-terminal-build.md).

En la comprobación de CAL-033 del EXE se limitó el presupuesto a 135 cargos. El informe mostró 1 de 18 paneles de desarrollo, cero cargos sin resultado y cierre por límite. No se repitió la ronda de evaluación.

### Archivos locales de Windows x64

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| `dist/QuantTerminal/QuantTerminal.exe` | 19.542.365 | `90c1cfe21c912b95a7875489bfb73251e1e006d5ad7ccdeb9d0af277a663ccb0` |
| `dist/QuantTerminal-0.33.0-windows-x64.zip` | 74.097.429 | `16ca1647b9651d8b7e6dfa95574c53dcddd4a59994e640f013d381981af681f3` |

La carpeta completa suma 174.134.087 bytes en 1.078 archivos. Para usarla en otro equipo se necesita todo el contenido del ZIP y el entorno indicado en la [guía de compilación](quant-terminal-build.md). Se comprobaron el inventario, CRC y SHA-256 de las versiones 0.25.0 a 0.32.0 antes de sustituir la carpeta activa. Se cotejó cada archivo extraído con el miembro correspondiente, incluidos los de 0.33.0. Estas huellas identifican esta compilación concreta. Después del cambio se volvieron a verificar los nueve ZIP y los 9.018 archivos de sus carpetas con CRC, inventario y SHA-256. No hubo diferencias, faltantes ni archivos adicionales. La copia anterior sigue en `dist/QuantTerminal-0.32.0`.

### Prueba amplia del EXE minimizado

Se lanzó una simulación independiente en un perfil sin históricos ni CLI. Las observaciones de enero a abril de 2019 se generaron artificialmente. Day y Swing, los cinco símbolos, 15 min, 1 h, 4 h y 1 día. Un proceso, hasta 12.000 ensayos, 6.300 s activos, 7.200 s de CPU, 4.096 MiB de RAM y 2.048 MiB de disco. La ejecución quedó minimizada hasta el cierre. La ventana volvió a abrir el diario desde Historial y permitió examinar y exportar los resultados. Estas cifras prueban el recorrido técnico del programa. No miden una ventaja económica ni estiman el rendimiento en históricos.

- Se registraron 16.381 propuestas, 7.144 duplicados y 9.237 variantes distintas. Ocho variantes quedaron sin despachar al reservar disco. Se completaron los 9.232 cargos. Hubo 9.229 resultados interiores y tres exteriores. Se concilian los 7.832 ensayos principales y los 1.440 controles al descontar los 43 compartidos. Hubo 3.906 especialistas y cero consultas externas.
- De los ensayos principales, 2.800 dieron positivo antes de costos y 934 después. Pasaron los filtros 103. Se congelaron tres reglas y cada una recibió un solo exterior ficticio. Ninguna llegó a los 30 cierres exigidos. Las tres tuvieron respectivamente 11, 13 y 16. Se preservaron los descartes.
- La búsqueda reservó disco para las salidas al alcanzar el 40 % del límite. Registró 1.209,42 s activos y 975,42 s de CPU. El panel mostró el cierre unos 1.252 s después de la confirmación. No se extrapola este tiempo al procesamiento anual.
- Un verificador independiente leyó el ZIP compacto y comprobó las 13 huellas del inventario, los 203.104 campos del CSV contra JSON, los 15.626 contrastes entre resultados interiores y los 8.483 ajustes de multiplicidad con valor calculable.
- Tras reabrir el perfil, el ZIP privado estuvo disponible a los 1.526 s desde el inicio. El diario de 859.176.960 bytes, el resumen de 7.061.225 bytes y el ZIP privado de 799.957.773 bytes sumaron 1,55 GiB. El límite de 2 GiB se respetó. Los tamaños de un estudio histórico variarán con las estrategias y las operaciones que generen.
- Un segundo cotejo, realizado con la biblioteca estándar y sin importar el simulador, reconstruyó las cuentas desde el ZIP privado. Sobre 1.015.277 operaciones base y 836.140 adversas se conciliaron cantidades, sentido, exposición, margen, costos, 1.129.568 pagos de funding, saldos y agregados mensuales. Hubo 4.157 posiciones con varias salidas y 57.985 con duración de al menos un día. El recuento combina los dos escenarios de costos, por lo que incluye trayectorias repetidas.
- Se comprobaron las fechas de 5.910 ajustes con límites de entrenamiento y prueba, el orden entre la congelación y los cargos exteriores, la unicidad del cierre de selección y la ausencia de propuestas posteriores. El recálculo de filtros, puntuación y deduplicación obtuvo los mismos ordinales 6.995, 4.078 y 3.058 en el orden registrado. La huella de los 9.232 detalles sin duración coincidió con la del informe y del diario, `fbbb137695da46b2222987da59022e4201794737d3decbdbaa5d0215bb4200a8`.

### Preparación del inicio personal

Una vez actualizada la distribución, se comprobó la huella del inventario empaquetado y se repitió `python -m qa.lab_manifest` sin etiquetas. Coincidieron los 2.090 originales y sus comprobantes, los 60 archivos anuales y las 30 combinaciones de contrato y temporalidad. El control previo del perfil histórico local con 8.192 MiB de disco pasó con ocho núcleos, 16 hilos, 9.427 MiB de RAM disponibles y 29.684 MiB de disco libres en ese momento. No se creó ningún diario histórico en el perfil del titular.

## Estado de GitHub

**20. Publicación.** La implementación compilada y verificada en `main` corresponde a [`1df7f19b148bfcca9abb353663c8be0ded73aaf7`](https://github.com/Muriciod/quant-backtest/commit/1df7f19b148bfcca9abb353663c8be0ded73aaf7). Se verificó que el remoto apuntaba a esa revisión. El [historial del acta](https://github.com/Muriciod/quant-backtest/commits/main/docs/informe-0.33.0.md) identifica el commit documental posterior, sin cambios en el ejecutable.

El punto de partida fue [0.32.0](https://github.com/Muriciod/quant-backtest/commit/6457e4c7e6ea84c4d6a73a8c2aedcefcb4bf5ead). El [registro previo](https://github.com/Muriciod/quant-backtest/commit/eedd6501a997d1b6f515a3709493fbff31db05f1) y la [publicación de cobertura y calibración](https://github.com/Muriciod/quant-backtest/commit/c19bdc2b083c3088bb6cb9eebd49c077a564ebe1) preceden a las pruebas económicas con históricos. Se conservaron las versiones anteriores, las pérdidas y los protocolos. Los originales, preferencias, diarios, capturas y binarios de distribución permanecen fuera del repositorio.
