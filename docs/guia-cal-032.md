# Diagnóstico del investigador · CAL-032

Abrí **QuantTerminal.exe → Discovery Lab → Diagnóstico del investigador → Abrir diagnóstico**. Funciona sin conexión. La primera pantalla compara dos buscadores de reglas para futuros perpetuos de BTC, ETH, NEAR, AVAX y LINK en mercados ficticios. Abrir una pantalla, elegir un ejemplo o exportarlo no inicia una búsqueda.

## Leer la comparación

1. Mirá cuántas campañas recuperaron la señal correcta y cuántas propusieron algo por error en los mercados sin señal. Cada par usa los mismos precios ficticios, cortes, costos y presupuesto en 0.31.0 y 0.32.0. El piloto contiene 354 pares. Los dos gráficos cuentan 170 positivos y 170 nulos por separado. Hay otros 14 pares de diagnóstico.
2. Pulsá **Seguir una señal**. Probá *Flujo en ambos sentidos* y después *Interacción de flujo y volumen*. Cambiá de corte. En cada versión, la primera etapa destacada en ámbar explica dónde se perdió el mecanismo. Una regla distinta puede ganar dinero sin haberlo encontrado. El verde de un corte tampoco garantiza superar los tres.
3. Abrí **Cómo interpretar estos datos**. El oráculo conoce la ventaja plantada. La regla causal solo ve lo disponible al decidir. La inyección permite comprobar qué haría el selector si alguien le presentara la regla. Solo cuenta el descubrimiento autónomo. Un falso positivo es una candidatura en un mercado sin señal. Potencia es la probabilidad de recuperar el mecanismo y pasar los controles. Abstenerse equivale a elegir efectivo.
4. Consultá **Criterios registrados** y las tablas por escenario. La tasa cuenta campañas, nunca operaciones individuales. Los intervalos del 95 % describen incertidumbre. Los límites simultáneos que deciden son más exigentes. En el piloto, incluso 0 errores en 34 oportunidades por nulo deja abierto un máximo de 19,51 %. Leé la [comparación estadística](validacion-cal-032.md).

En **Avanzado → Señal paso a paso**, elegí escenario, par, motor y corte. Filtrá configuraciones por sentido, activo, reloj, familia, modelo, confirmaciones y etapa. **Inspeccionar** muestra la regla y los componentes del puntaje. Los filtros operan sobre el alcance de la regla. Los recuentos de cierres de la fila corresponden a toda su cartera. Las operaciones se desglosan aparte por moneda y dirección. En **Señales y ejecución por lado** desplegá un activo para ver los horarios UTC, aprobaciones, vetos, exposición y un ejemplo de umbral. La muestra detalla la primera ventana interior de la elección o un ejemplo de abstención y el exterior del control causal. En la escala completa la vista individual conserva las primeras 20 reglas y la elegida por corte. El ZIP completo incluye todos los lotes.

Una regla como **BTC + cruce EMA en 5 activos** tiene una primera rama especialista y una segunda generalista. Por eso también aparece al filtrar por ETH. En la auditoría, **Rama principal** cuenta solo la primera y **Alcance conjunto** permite separar a los especialistas puros de los que tienen una segunda rama generalista.

Un cero indica que se observó una etapa sin aciertos. Si los tres cortes eligieron efectivo, los importes y costos son cero. *Sin datos* indica que no hay medición para el filtro. *No aplica* indica que la prueba carece de sentido en ese caso, por ejemplo una regla causal para el control oculto. Una tarea incompleta sigue sin dictamen favorable. Si falla la integridad de una fuente se bloquea su lectura.

## Auditar los resultados ya guardados

**Historial → Historial ASD-05 → Auditar** verifica el diario y el informe compacto asociado en el perfil de Windows. Usá la fila que empieza por **773777B1** para la primaria. No elijas Reproducir. Si no está el informe, el archivo está alterado o no se puede verificar el diario, verás el motivo del bloqueo. **Auditoría ASD-05** permite consultar por separado el resumen publicado, aun en una PC sin los originales. Mirá la etiqueta para distinguir las dos fuentes.

La suma de USDT corresponde a tres cuentas separadas. El porcentaje es su media. Los costos de spread y deslizamiento están dentro de los precios ejecutados. Los filtros históricos por lado que no se guardaron siguen desconocidos. Consultá la [auditoría](auditoria-asd-05.md) y el [diagnóstico de causas](diagnostico-cal-032.md).

## Iniciar un trabajo local

En **Nueva comprobación** revisá procesadores, RAM, disco libre, cuota, límite de tiempo y trabajadores. Se respeta una reserva de 8 GiB. La aplicación limita los recursos según el equipo actual. No borra investigaciones anteriores ni cambia la energía de Windows.

- **Comprobación breve** usa tres paneles ficticios, 180 ensayos por versión. Con dos trabajadores se estiman entre 15 y 45 segundos y el tope predeterminado es de tres minutos. Es repetible y sirve para comprobar esta instalación. Podés volver al piloto al terminar.
- **Calibración nocturna** consume una reserva independiente de uso único en el EXE al confirmar el inicio. Proyecta entre tres y seis horas con dos trabajadores, con un máximo de ocho horas activas. Incluye 200 repeticiones por escenario principal y un mercado de 730 días con tres presupuestos. Sirve para precisar los límites reducidos y contrastar el efecto del tamaño de la búsqueda. Solo un par llega a 101.100 ensayos por motor. Es insuficiente para certificar esa escala. Revisá el [protocolo](protocolo-cal-032.md) antes de confirmar. Dejá la computadora encendida, sin suspensión y con espacio disponible.

Cada contador tiene su propio total. La búsqueda puede estar terminada mientras se verifican pares o el diario. Si se completa el plan antes del tope, el trabajo finaliza. **Pausar** permite continuar desde Historial. Ante un cierre imprevisto, volvé a abrir el mismo diario y elegí **Reanudar**. Se preservan los cargos y el orden. **Cerrar ventana y seguir** mantiene el cálculo local en segundo plano. **Detener** y el agotamiento del presupuesto son definitivos. Ningún resultado habilita operaciones, otra investigación histórica o confirmación.

## Compartir

Usá **Exportar ZIP compacto** y después **Abrir carpeta**. Compartí el archivo `CAL-032-…-resumen-….zip` para diagnóstico o `ASD-05-…-resumen-….zip` para auditoría. La ventana indica el tamaño. Adentro están `resumen.md`, decisión, configuración, tablas CSV, protocolo, manifiesto y sumas SHA-256. El de CAL-032 agrega receta, pares y ejemplos con sus huellas.

**Exportación completa** agrega los lotes y controles de cada par, además de los despachos. Está disponible para los trabajos terminados de esta PC y para el piloto si se conserva su diario original verificado. Un portable limpio lleva los resultados y un ejemplo por escenario. Los diarios personales y el piloto completo permanecen fuera de la distribución. No envíes la base SQLite, el perfil ni los originales. Los informes se guardan en `%LOCALAPPDATA%\QuantTerminal\discovery\diagnosis`.
