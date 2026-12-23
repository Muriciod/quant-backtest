# Research Lab · Quant Terminal 0.34.0

## Dejar lista una noche de ASD-07

1. Extraé la carpeta completa en Windows y abrí **QuantTerminal.exe**. Entrá en **Research Lab → Investigación**. El argumento opcional `--research` abre esta misma pantalla. La aplicación espera tu confirmación.
2. Elegí **Futuros reales · ASD-07**, **Procesamiento local** y **Deep Research · 8 h**. Conservá BTC, ETH, NEAR, AVAX y LINK, Long y Short. Los datos locales se leen desde `%USERPROFILE%\QuantBacktest\ASD-06\frames`. No se descargan desde el programa. La tabla de cobertura marca las velas excluidas y los archivos ausentes. El motor comprueba sus huellas cuando los abre.
3. Usá **Swing Trading** en 1 h, 4 h y 1 día y **Day Trading** en 15 min, 1 h y 4 h. Los pesos iniciales son 45, 40 y 15 por ciento. Al faltar datos de ejecución para Scalping, pasa su 15 % a Swing, por lo que vas a ver 60 % y 40 %. Se reparten propuestas principales. Los controles, modelos y reintentos también consumen presupuesto.
4. Revisá los recursos de esta PC. **RAM · Disco** indica la unidad en la que se guardará el diario. Verificá esa letra también al confirmar. La sugerencia compara ensayos ficticios en uno, dos y cuatro procesos. Si el diario queda en otra unidad usa como referencia el HDD secundario medido. Si comparte unidad con el perfil usa el SSD local medido. En el equipo probado, con memoria suficiente, se recomiendan dos procesos en el HDD y cuatro en el SSD. El programa no mide la velocidad de un disco desconocido. El perfil local exige una reserva de 10 GiB de disco y 1 GiB de RAM, además de la cuota. **Presupuesto, recursos y filtros** permite elegir procesos, cuotas, modelos y porcentajes. Un inicio requiere que los archivos y las cuotas estén disponibles. La opción local hace cero llamadas de investigación a Codex.
5. Pulsá **INICIAR INVESTIGACIÓN ADAPTATIVA**. Revisá el resumen y elegí **Confirmar e iniciar ASD-07** únicamente cuando quieras comenzar. Dejá el equipo encendido y evitá que se suspenda. El programa no cambia la configuración de Windows.

## Durante el cálculo

La prueba rápida admite 15 minutos y la exploración 2 horas. El perfil Deep admite 8 horas y hasta 120.000 cargos. Intensivo admite 24 horas con confirmación adicional y conserva el mismo tope. Personalizado también exige esa confirmación al superar 8 horas. Todos pueden terminar antes por presupuesto, recursos, falta de nuevas hipótesis, estancamiento o decisión del titular.

El panel explica la hipótesis actual y su contraste. Muestra el tiempo activo, los procesos, las cuotas y el último guardado. La barra mide la fase o el lote indicado. Un nuevo lote puede cambiar el trabajo pendiente. Una regla puede servir a la vez como propuesta principal y control. Se cobra una sola evaluación de cada identidad terminada. Las trayectorias repetidas pueden provenir de reglas distintas.

**Minimizar y continuar** mantiene vivo el proceso. **Pausar** permite seguir desde **Historial** con el mismo diario. Cerrá la ventana normalmente para conservar el avance. Una interrupción brusca conserva los cargos, incluso si faltan resultados. El programa nunca sustituye una finalista interrumpida ni vuelve a abrir su exterior. **Cancelar** cierra definitivamente la investigación. Los registros anteriores se conservan para consulta.

## Leer los resultados

En **Resultados**, abrí un informe y filtrá por período, modelo, modalidad, estado o activo. **Evidencia económica** separa motivos de descarte y compara variables con controles. **Economic Edge Analyzer** en cada regla muestra la expectativa, el costo, el riesgo y la viabilidad de los ajustes. Un guion identifica una métrica sin soporte. La expectativa en R divide el resultado neto de cada operación por su riesgo inicial, incluidos distancia al stop y reserva adversa.

Pulsá una operación o usá las flechas y Enter en la curva de saldo para ver las velas de ese tramo, la condición, el stop y objetivo originales, las salidas, costos y pagos. Una marca de fondeo y una liquidación son aproximaciones. El gráfico requiere los datos de la campaña actual. El historial anterior permanece legible sin recalcular mercados.

Los ajustes emplean prefijos de entrenamiento desde 2021. Los semestres interiores de 2023 alimentan la adaptación. Hasta tres políticas congeladas, diferentes por familia y actividad, pueden llegar a 2024. El período ya se utilizó en ASD-06. Una candidatura nueva seguiría siendo exploratoria. Si ninguna supera el interior, el exterior queda cerrado. No se procesan datos de 2025 o 2026. No hay órdenes reales, cuentas ni autorización prospectiva.

## Compartir el informe

**Abrir carpeta de resultados** abre la ubicación de la investigación elegida. Con un destino privado configurado, los diarios y ZIP nuevos de ASD-07 van a la carpeta `QuantTerminal-ASD-07` de la unidad indicada. Sin esa configuración se usa `%LOCALAPPDATA%\QuantTerminal\discovery\lab`. El historial reúne las dos ubicaciones. Las campañas anteriores, las reglas exportadas y CAL-034 se conservan en la carpeta local. Si el destino configurado deja de estar disponible, reconectá la unidad y volvé a abrir la aplicación. Conservá la marca `.profile` de la carpeta.

El ZIP que conviene compartir es **ASD-07-…-resumen-….zip**. Incluye informe, contratos sin texto privado, configuración, protocolo, comparaciones, resultados y huellas. Revisalo antes de enviarlo. El ZIP marcado **privado** conserva textos y detalles de todos los cargos completados. Guardá ese archivo y el SQLite localmente. Las operaciones diarias y las variantes no son observaciones independientes.

## Otras opciones

- **Simulación sintética** usa precios ficticios. Permite Scalping de 1, 5 y 15 minutos con tenencias de hasta 30 minutos. No estima la posición en cola.
- **Human Strategy Lab** abre el editor. Elegí una plantilla o ingresá una regla estructurada. Guardá una versión y agregala a la comparación. La casilla de reglas elegidas limita la búsqueda a esas reglas y sus controles. Una regla de Scalping se prepara solo en sintéticos.
- **Intercambio manual** permite copiar una idea o el paquete interior del informe y validar una respuesta localmente. Nunca incluyas información privada. La automatización externa permanece bloqueada mientras falte acreditar aislamiento y gasto adicional cero. Ver [estado de Codex](codex-cli-034.md).
- **Diagnóstico** permite ver los pilotos publicados de CAL-033 y CAL-034. **Calibración** en Investigación permite probar 18 mercados ficticios de desarrollo. La reserva de 2.008 paneles es única, utiliza 361.440 cargos puramente sintéticos y requiere confirmación independiente. No es necesaria para iniciar ASD-07. [Límites del piloto](validacion-cal-034.md).
