# Alpha Discovery V2 · Guía de uso de Quant Terminal 0.30.0

## Preparar la noche

1. Si recibiste el ZIP, extraé **toda la carpeta**. Abrí `QuantTerminal.exe` con `_internal` a su lado. En la bienvenida podés elegir **Simple** y **Omitir**.
2. Entrá en **Discovery Lab → Alpha Discovery V2**. Elegí **Investigación histórica exploratoria ASD-04** y **Deep Research nocturno · 8 h**. Si la ventana ya muestra ese plan, revisá la columna **Antes de iniciar**. Abrir la vista no inicia la campaña.
3. Esperá la verificación de los **360 registros mensuales**. Se reutilizan los cinco perpetuos lineales BTC, ETH, NEAR, AVAX y LINK de enero de 2021 a diciembre de 2022 UTC. La aplicación comprueba los precios negociados, el volumen, las marcas y la financiación. No descarga precios ni pide credenciales.
4. Leé el objetivo registrado, la proyección y la cuota con las exportaciones. El programa exige además **8 GiB libres de reserva**. Si la cuota supera 4 GiB, marcá la aceptación explícita antes de iniciar. Los límites de RAM, CPU y disco se aplican durante la ejecución.
5. Pulsá **Iniciar Deep Research** una sola vez. El clic acepta el presupuesto visible e inicia la comprobación definitiva. Esperá a ver el identificador y el primer avance. La PC debe permanecer encendida y sin suspensión. Quant Terminal funciona sin Internet ni Codex y deja intactos los ajustes de energía.

También podés abrir directamente el plan con `QuantTerminal.exe --alpha`. Este acceso deja el inicio pendiente de tu clic.

### Perfiles

| Perfil | Tiempo activo máximo | CPU acumulada máxima | Disco con ZIP y reserva libre | Para qué sirve |
|---|---|---|---|---|
| Prueba rápida | 15 min | 45 min | 1 + 8 GiB | Demostración de 60 ensayos o diagnóstico de calibración con nueve campañas ficticias. |
| Equilibrado | 2 h | 6 h | 2 + 8 GiB | Demostración de hasta 25.200 ensayos o calibración reducida. |
| Deep Research nocturno | 8 h | 24 h | 4 + 8 GiB | Primaria exploratoria o demostración de hasta 108.000 ensayos. También admite calibración reducida. |
| Intensivo | 24 h | 72 h | 4 + 8 GiB | Sesión opcional de hasta 119.700 ensayos con confirmación propia. Tiene el mismo techo histórico de 120.000 intentos. |

Elegí el perfil en **Perfil de trabajo**. Para aprender sin consumir la primaria, elegí **Demostración sintética → Prueba rápida** y un escenario. Para medir falsos positivos, elegí **Calibración estadística local**. Cada ejercicio de calibración compara reglas con cinco contratos simulados. Bajo las nulas no se espera una ventaja económica. En las alternativas hay una señal implantada. Se registra una o dos repeticiones por escenario según duración. Es un diagnóstico reducido, insuficiente para estimar el error de la campaña profunda.

El techo de **120.000** es compartido por tres cortes. Un ensayo evalúa una configuración en un corte. Una poda, una interrupción y un reintento también consumen presupuesto. Una misma regla puede repetirse en otros cortes y varias reglas pueden dar operaciones idénticas. El objetivo registrado distribuye el trabajo útil entre estas ventanas. La estimación depende de la velocidad de la PC y no garantiza terminar. El plan puede cerrar temprano al completar las tareas registradas o al alcanzar un límite.

Los objetivos de la tabla corresponden a cuatro trabajadores. En los perfiles de 2, 8 y 24 horas se ajustan al número de trabajadores disponibles antes del inicio, a excepción de la calibración reducida. Si cambian los recursos y el objetivo, revisá la nueva comprobación. La misma investigación conserva su objetivo al reanudarse. En los perfiles nocturno e intensivo el tiempo sobrante puede dedicarse a calibraciones adicionales con precios inventados. Sus resultados no modifican la selección ya cerrada.

## Pausar, cerrar y recuperar

- **Minimizar** deja la ventana disponible. **Cerrar ventana y seguir** deja al investigador trabajando localmente. Abrí el mismo programa y entrá de nuevo en **Discovery Lab → Alpha Discovery V2** para verlo.
- **Pausar** o **Pausar y salir** conserva el avance. Esperá el estado de pausa antes de apagar la PC.
- Si la sesión se interrumpió, abrí **Historial V2**, elegí el identificador y pulsá **Reanudar**. Se comprueban el contrato y el registro. Se conservan los cargos anteriores.
- **Detener** o **Detener y salir** es definitivo. Una primaria detenida no se puede reiniciar. Un error o un límite pueden dejar una campaña incompleta sin veredicto económico. Conservá el diario.
- Los archivos quedan en `%LOCALAPPDATA%\QuantTerminal\discovery\alpha`. La pantalla muestra la ruta efectiva. **Abrir carpeta de la investigación** permite ubicar el diario. No lo muevas ni lo borres mientras se usa. La aplicación no elimina otros diarios para liberar espacio.

Si no se habilita Iniciar, revisá el aviso. Los originales y sus comprobantes deben estar en `%USERPROFILE%\QuantBacktest\ASD-02\data`. Restaurá únicamente la copia verificada si falta un archivo. Cerrá aplicaciones si falta memoria y comprobá el espacio disponible. Pulsá **Volver a comprobar**. Si ya existe una primaria, volvé a su diario. La elegibilidad técnica no acredita un resultado histórico.

## Leer el informe

Volvé a **Discovery Lab → Historial V2** y elegí el identificador. Para ver resultados de 0.29.0, usá **Historial ASD-03**. Las pestañas de ASD-04 se abren únicamente después del cierre completo.

- **Resumen** compara los tres cortes con cuentas independientes de 10.000 USDT. Mirá el neto, los gastos, la financiación, los supuestos adversos y las alternativas. Cambiá entre capital y caída. Esta caída se mide desde un máximo previo. Ningún importe corresponde a dinero real.
- **Selección** muestra cobertura, reglas parecidas y motivos de veto. La puntuación parte de la menor media neta entre costos base y adversos. Resta penalizaciones por caída, dispersión y complejidad. Superar una referencia perdedora no mejora el puntaje. Si ninguna regla califica, la selección conserva efectivo.
- **Configuraciones** filtra por familia, contexto, modelo y estado. Abrí el número de regla para ver sus ventanas, variables y motivos. Una regla descartada tiene exterior **No evaluado**.
- **Decisiones** permite recorrer el finalista interior y la elección exterior, con sus abstenciones y costos. La vista inicial muestra lo conocido al cierre de la vela. **Revelar desenlace** muestra lo ocurrido después. Una vela superior se usa solo al completar cuatro horas. La entrada se intenta una hora después de la decisión. Un salto puede superar un stop.
- **Fondeo** aplica un ejemplo ficticio posterior a la selección. Exige +8 % al cierre diario, cinco días con ejecuciones, piso estático de 9.200 USDT y una pérdida diaria inferior a 400 USDT respecto del inicio UTC. El cálculo incluye posiciones abiertas y gastos. Si la secuencia intrahoraria es ambigua puede quedar indeterminado. No operar deja el objetivo pendiente. No hay una firma asociada.
- **Calibración** muestra cuántas campañas ficticias generaron candidaturas y cuánto error admiten esas cifras. El intervalo de retornos en **Resumen** describe la elección ya hecha. Si incluye cero, el signo sigue siendo incierto. Los activos comparten fechas y riesgos.
- **Avanzado** muestra la receta cerrada y sus parámetros. **Ficha técnica** permite verificar el diario y consultar las huellas. **¿Cómo funciona?** abre el glosario.

Una candidatura exploratoria exige los tres cortes completos, neto base positivo en cada uno, promedio adverso positivo, concentración acotada, actividad y riesgo admisibles. Las elecciones pueden cambiar entre cortes. El procedimiento reutiliza fechas ya estudiadas y supervivientes conocidos. Antes de confirmar una ventaja harían falta código y decisión congelados, datos independientes, calibración suficiente, un protocolo nuevo y autorización expresa. Ningún resultado habilita enviar órdenes.

## Exportar y reproducir

En el informe elegí **Exportar → Exportar ZIP de informe para compartir**. Revisá el contenido antes de enviarlo. Abrí `informe.html` o `informe.md` después de extraer el archivo. El paquete resume todos los ensayos. **Exportar archivo completo auditable** agrega el detalle conservado y requiere espacio adicional dentro de la cuota. El diario SQLite y los originales permanecen privados. Reconstruir descartes requiere el código, la receta y las entradas originales con sus huellas. Ningún archivo se transmite automáticamente.

**Reproducir campaña** utiliza la misma receta y entradas en otro diario, con presupuesto nuevo y confirmación explícita. Una réplica verifica reproducibilidad. Si difiere, conservá ambos resultados para revisión. Repetir las mismas fechas no aumenta la evidencia independiente.
