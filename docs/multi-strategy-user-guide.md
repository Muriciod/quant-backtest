# Multi-Strategy Alpha Discovery · Guía de uso

## Cómo iniciar

1. Extraé la distribución 0.31.0 para Windows x64. Abrí QuantTerminal.exe junto a la carpeta _internal. En Discovery Lab elegí **Multi-Strategy Alpha Discovery** y la modalidad **Histórica exploratoria ASD-05**.
2. Elegí **Deep Research nocturno · 8 h**. Comprobá los 600 registros mensuales verificados de negociación, marca y financiación. Los originales privados se leen en las carpetas ASD-02 y ASD-05 de QuantBacktest dentro de tu perfil de Windows. La aplicación no descarga datos. Si aparece un faltante, conservá la campaña y restaurá la copia verificada.
3. Revisá los recursos disponibles. Con dos trabajadores el objetivo es 101.100 ensayos. Con uno se fija en 50.400. Se necesitan 12 GiB libres para la cuota inicial y la reserva. La cuota puede ampliarse al preparar una sesión nueva. **Iniciar Deep Research** reserva la primaria y acepta el presupuesto. El equipo debe permanecer encendido y sin suspensión. No hacen falta Internet, ChatGPT, cuentas ni instalación de Python.
4. Si preferís practicar, usá **Demostración sintética → Prueba rápida**. Los ejercicios con precios inventados permiten repetir el flujo. Equilibrado dura hasta dos horas. Intensivo requiere otra confirmación y no amplía una primaria. En Calibración de especialistas, Prueba recorre hasta 17 casos, Equilibrado hasta 34 y los perfiles largos hasta 3.400. El límite de tiempo prevalece y la calibración sigue siendo de escala reducida.

## Durante el cálculo

El investigador evalúa reglas simples y combinaciones de 12 familias en tres cortes. Cada ensayo es una configuración en un corte. No confundas propuestas, duplicados, podas, intentos e interiores elegibles. Se registran todas las decisiones antes de evaluar las tres cuentas exteriores. Una vez finalizada la búsqueda, el programa puede dedicar tiempo sobrante a la calibración ficticia. La barra de esta fase tiene su propio denominador y los resultados se revelan al cerrar el informe.

Podés minimizar o elegir **Cerrar ventana y seguir**. Al volver a entrar en Multi-Strategy verás el progreso. **Pausar** termina el trabajo en curso y conserva los cargos. Abrí **Historial ASD-05**, elegí el ID y pulsá **Reanudar**. Una interrupción requiere verificar el prefijo guardado antes de continuar. **Detener** es definitivo. Un intento incompleto no elige candidato. Desde el historial se puede reproducir una primaria completa una sola vez en otro diario, con la misma receta. Compará las huellas. Esta réplica no suma evidencia independiente.

## Cómo interpretar el informe

Elegí el corte y revisá su patrimonio, costos, peor caída y estrés. Son tres cuentas separadas de 10.000 USDT. La referencia principal es efectivo. Una cuenta perdedora no se rescata superando una referencia peor. El perfil ilustrativo de fondeo no decide candidaturas.

- **Estrategia** muestra contexto, preparación, disparador, confirmaciones, estimador y salida. El selector conjunto se abstiene ante desacuerdo de signo. La cifra de margen no es exposición. A nominal fijo de 1.000 USDT, 10× reserva 100 y deja exposición de 0,10× de una cuenta de 10.000.
- **Operaciones** permite recorrer las entradas de la política elegida y ver precio, indicadores, zonas conocidas al cierre, niveles y margen. Se requieren los originales para reconstruir el gráfico. Los horarios se expresan en UTC. Los toques de zona no garantizan ejecución. Si la cuenta quedó en efectivo no hay operaciones para inspeccionar.
- **Configuraciones** lista el ranking interior y la situación de cada propuesta evaluada. Seleccioná el identificador de una regla para revisar las ventanas y motivos de rechazo. Un descarte no tiene rentabilidad exterior.
- **Calibración y auditoría** presenta tasas de campañas ficticias, intervalos y denominadores. Dos semillas por caso en QA no acreditan potencia ni control de falsos candidatos. El régimen y los diagnósticos de operaciones son descriptivos.

## Evidencia privada

**Exportar informe ZIP** guarda el resumen Markdown, JSON, CSV de ensayos, reglas de los finalistas, cierres base y huellas. **Exportación completa** incluye las cargas interiores, propuestas, auditorías, cuentas detalladas y secuencia pública de eventos. **Abrir carpeta** muestra la ubicación de ambos dentro de %LOCALAPPDATA%/QuantTerminal/discovery/multi. El tamaño depende de la sesión. Conservá el diario, el programa y los originales por separado. Revisá el contenido antes de compartirlo.

El histórico de 2021 y 2022 ya fue estudiado. Se admiten 15 min, 1 h y 4 h. Falta una marca en 5 min. Las ejecuciones y liquidaciones son hipotéticas. No se puede acreditar scalping real, prioridad de cola ni liquidez efectiva. La reserva y la confirmación permanecen cerradas. No se envían órdenes reales.
