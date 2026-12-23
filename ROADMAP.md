# Hoja de ruta

El objetivo de largo plazo es validar ventajas económicas sostenibles exclusivamente en criptomonedas. BTC, ETH, NEAR, AVAX y LINK reciben prioridad de cobertura bajo criterios objetivos comunes. La dirección se mantiene abierta a varias escalas temporales.

- **Principal · Systematic Day Trading.** Estructura de mercado, VWAP, acción del precio, flujo de órdenes, CVD, footprint, mapas de liquidez, interés abierto, liquidaciones y contexto de varias temporalidades. Evaluar entradas long y short junto con sus riesgos y costos.
- **Complementaria · Quantitative Crypto Trading.** Carry, futuros con vencimiento, arbitraje estadístico, coberturas de delta, fuerza relativa, ineficiencias y carteras sistemáticas. Las preguntas futuras deben ser independientes de las hipótesis archivadas.

## 0.1.0 · Base de simulación

- Motor de una serie OHLCV, posición long spot, costos y valuación al cierre.
- Pruebas con resultados analíticos y reportes auditables.

## 0.2.0 · Historical Market Data

- Incorporar históricos públicos de Binance Vision, caché de originales, manifiestos y control de cobertura por rango.
- Comparar ejecuciones y estados de cuenta con un cálculo independiente sobre datos reales. Ejecutar escenarios fijos de costos con las estrategias de referencia.
- Reservar 2025 como ventana fuera de muestra. Mantener documentadas las anomalías del histórico de menor granularidad.

## 0.3.0 · Quantitative Strategy Lab

- Seis hipótesis long spot, escenarios fijos de costos y registro completo de experimentos.
- Desarrollo en dos tramos de 2022 y 2023, validación interna semestral en 2024 y reserva de 2025.
- Comparación con efectivo y compras pasivas, concentración de ganancias y análisis de sensibilidad.

## 0.4.0 · Statistical Robustness & Validation

- [Auditoría y conciliación](docs/sizing-0.4.0.md) de las entradas repetidas y del bloqueo por saldo. Comparar nominal fijo, porcentaje del equity y presupuesto con costos.
- [Evaluación de robustez](docs/informe-0.4.0.md) con bloques móviles conjuntos, comparación múltiple, concentración y walk-forward. Mantener los filtros de 0.3.0 e informar las alternativas negativas.
- [Protocolo futuro](docs/protocolo-futuro-2025.md) con lista vacía. Todo 2025 continúa reservado.

## 0.4.1 · Market Regime Analysis & Statistical Calibration

- Ampliación de 2017 a 2021, estados observables al inicio del día y comparación de las dos candidatas con las ventanas conocidas.
- Calibración mediante procesos sintéticos. El [informe](docs/informe-0.4.1.md) documenta baja potencia y exceso de falsos positivos con dependencia persistente.
- Archivar EMA y Donchian con evidencia insuficiente. Mantener 2025 cerrado y conservar los umbrales anteriores.

## 0.5.0 · Order Flow Research

- Cierre formal de las seis estrategias anteriores. Conservación de datos originales y resultados negativos.
- Estudio de presión vendedora extrema con campos agregados de Binance Spot, controles comparables y simulación de potencia previa. [Conclusión](docs/informe-0.5.0.md) de evidencia insuficiente. Hipótesis archivada sin construir una estrategia.
- Mantener 2025 fuera de muestra. No relajar el umbral, buscar otros horizontes ni descargar masivamente transacciones para rescatar esta hipótesis.

## 0.6.0 · Research Feasibility Engine

- Registrar hipótesis y ejecutar el preflight de frecuencia, costos y potencia sin consultar sus resultados futuros. Conservar 2025 como reserva.
- La auditoría de 2017 y la comparación quedaron publicadas. Ninguna de las tres definiciones pasó los criterios registrados. [Informe](docs/informe-0.6.0.md)

## 0.7.0 · Systematic Trading Lab

- Orientar el proyecto al day trading sistemático. Convertir estructura, VWAP, barridos y acción del precio en decisiones causales reproducibles. Mantener volumen y flujo como diagnóstico hasta registrar hipótesis adicionales.
- Hito A completado con riesgo monetario, stops, objetivos, vencimiento, ambigüedad intravela y contexto de varias temporalidades. Hito B completado con tres reglas exploratorias y escenarios de costos. [Informe](docs/informe-0.7.0.md).
- Las tres definiciones quedan sin promoción. Conservar los filtros y resultados históricos y mantener todo 2025 reservado.

## 0.8.0 · Economía de las operaciones

- Auditar costos y riesgo monetario, agregar filtros previos opcionales y medir MFE y MAE solo después del cierre.
- Concluir la exploración de Higher-Timeframe Trend Continuation. La fricción bajó pero la expectativa neta permaneció negativa en los dos activos y los tres escenarios. Archivar D y su control. [Informe](docs/informe-0.8.0.md).

## 0.9.0 · Entry Quality & Exit Management

- Comparar cinco horizontes con controles e investigar gestión de salidas con entradas idénticas y en cuentas completas.
- Archivar D tras fallar el criterio exploratorio de entrada. La salida por estructura mejoró ETH, con resultados negativos tras costos. Conservar 2025 reservado. [Informe](docs/informe-0.9.0.md).

## 0.10.0 · Perpetuos USDⓈ-M

- [Auditoría y estudio de eventos](docs/informe-0.10.0.md) de BTC y ETH con tasas realizadas, posiciones long y short, valoración por marca, comparación pareada y potencia. La muestra de interés abierto se limita a auditar disponibilidad.
- Cerrar FRC-01 sin promoción. Mantener las estrategias anteriores archivadas. No reajustar umbrales ni abrir 2025 para aumentar la muestra.

## 0.11.0 · Funding continuo

- [FRC-02](docs/informe-0.11.0.md) midió la magnitud del funding sobre todo el calendario válido de 2023–2024 a 8 h, con diagnósticos causales, pronóstico mensual y comparación económica.
- Archivar la investigación de funding. La pendiente agregada fue negativa, el pronóstico empeoró frente a la media histórica y el neto fue negativo en ambos activos. Mantener 2025 reservado y cerrar la búsqueda de umbrales de funding.

## 0.12.0 · Fuerza relativa transversal

- [CSM-01](docs/informe-0.12.0.md) archivada. El ranking de siete días tuvo una correlación media negativa con el retorno de las siguientes 24 h. El neto fue positivo en dos de cinco años. El intervalo de la media global abarca cero.
- Preservar los [395 episodios históricos](results/momentum-0.12.0/episodes.csv), las fuentes de bajas y los filtros diarios para otros estudios registrados. Las [cinco fichas](docs/activos-0.12.0.md) documentan disponibilidad y liquidez bajo las mismas reglas.
- Mantener cerrado el estudio predictivo del funding. En esta versión solo interviene en los flujos económicos. Conservar la reserva de 2025. No avanzar con un motor multiactivo a partir de CSM-01.

## 0.13.0 · Carry de financiación

- [CAR-01 archivada con evidencia insuficiente](docs/informe-0.13.0.md). Las dos series principales quedaron por debajo de la referencia anual y fallaron las pruebas de sensibilidad y cobertura 1×. Conservar las cuentas segregadas y la auditoría de flujos. Mantener cerradas las líneas predictivas archivadas.

## 0.14.0 · Crypto Market Microstructure

- [Piloto técnico completado](docs/informe-0.14.0.md). Las operaciones individuales reprodujeron el volumen de los 14.400 minutos del piloto. Mantener el [visor de flujo](docs/flujo-0.14.0.html), los controles de interés abierto y la separación del spread posterior al cierre.
- Preservar la distinción entre ejecuciones, bandas de profundidad, libro L2 y liquidaciones. El [inventario anterior](docs/microestructura-0.14.0.md) resume requisitos y costos. No inferir cancelaciones ni construir mapas históricos de órdenes con transacciones.

## 0.15.0 · Factibilidad de reversión por flujo agresor

- [OFA-01](docs/informe-0.15.0.md) queda con **evidencia insuficiente**. En 92 fechas UTC hubo cuatro candidatas, un long sin control y ningún short confirmado. Se conserva la pérdida descriptiva y el [visor de casos](docs/ofa-0.15.0.html).
- El archivo público de puntas disponible para los cinco activos deja 228 fechas fuera del tramo. La frecuencia observada no justifica recuperar el resto en bloque. Faltan 100 pares por sentido y la verificación de 60 sesiones comunes.

## 0.16.0 · Señales continuas de microestructura

- OFA-01 se archiva inconclusa. [FPR-01](docs/informe-0.16.0.md) se archiva por economía desfavorable con costos supuestos. La pequeña asociación observada no acreditó valor incremental ni viabilidad operativa.
- La evaluación usa 62 fechas ya estudiadas fuera del ajuste mensual. El histórico de noviembre de 2023 a enero de 2024 sigue siendo exploratorio.

## 0.17.0 · Libro histórico L2

- [Piloto técnico](docs/informe-0.17.0.md) con prefijos reales de BTC y ETH. Reconstrucción por recepción, conciliación de puntas, profundidad, OBI y mapa con huecos. Sin retornos por cobertura insuficiente según [L2I-01](docs/protocolo-0.17.0.md). FPR-01 y OFA-01 siguen archivadas.

## 0.18.0 · Captura pública independiente

- [Recopilador y pilotos](docs/informe-0.18.0.md) con secuencias USDⓈ-M, panel local, almacenamiento externo y [calendario prospectivo](docs/protocolo-0.18.0.md). El desfase horario y la cobertura a 10 pb impiden usar el piloto para inferencia. Todo 2025 permanece cerrado.

## 0.19.0 · Almacenamiento y confiabilidad

- [Perfiles y pilotos limitados](docs/informe-0.19.0.md). RESEARCH redujo 75,62 % el archivo del mismo piloto de referencia. Se conservaron secuencias y métricas y se perdió granularidad de bookTicker. Se corrigieron empates UTC con secuencia nativa. El reloj sigue fuera de tolerancia.

<a id="0200--factibilidad-antes-de-inferencia"></a>

## 0.20.0 · Market Data Reliability

- [Preflight, auditoría y pruebas breves](docs/informe-0.20.0.md) implementados. El preflight aprobó tras la corrección autorizada del reloj. El arranque de 24 horas quedó bloqueado por una muestra de Binance fuera de tolerancia.

- Confirmar la estabilidad de la comprobación temporal de Binance para el [piloto de 24 horas](TECHNICAL_GUIDE.md#reloj-de-windows-y-piloto-de-24-horas-pendiente). Medir renovaciones, errores de red, financiación y recursos bajo actividad variable. Evaluar derivados columnares cuando haya una consulta recurrente con costo integral medible. [Auditoría de herramientas](docs/tooling-audit.md).

- La campaña de 181 días queda pendiente de estabilidad, [capacidad y copias](docs/almacenamiento-0.20.0.md). El calendario conserva los días ausentes y el mínimo de 90 días comunes completos con cobertura y potencia registradas. NEAR, AVAX y LINK siguen como prioridades para futuras ampliaciones. [Registro prospectivo](docs/protocolo-0.18.0.md).

## 0.21.0 · Cross-Market Lead-Lag Research

- [CML-01](docs/informe-0.21.0.md) terminó en C tras pasar el preflight. En 2.243 eventos comunes de 2024, la continuación horaria de BTC dio −14,32 pb netos base por evento en los cuatro destinos equiponderados. El control ampliado no acreditó una mejora predictiva.
- Conservar [registro](docs/protocolo-0.21.0.md) y resultados. No invertir la dirección ni elegir activos u horizontes retrospectivamente. Una investigación distinta requerirá mecanismo independiente, preflight y datos adecuados. Mantener 2025 reservado.
- L2I-01 sigue pendiente de factibilidad con sus condiciones originales. Permanecen pendientes la estabilidad temporal y la capacidad de almacenamiento del piloto.

## 0.22.0 · Open Interest Shock & Recovery

- [OI-01](docs/informe-0.22.0.md) se detuvo en el preflight con clasificación B. Los 233 grupos superaron el mínimo de frecuencia. El [efecto mínimo detectable](docs/factibilidad-0.22.0.md) fue 68,42 pb con dependencia, por encima de la meta de 20 pb. Sin retornos posteriores.
- Antes de una réplica, acreditar disponibilidad temporal y proyectar potencia sobre una muestra independiente. Preservar el [registro](docs/protocolo-0.22.0.md), los eventos sin control, la reserva de 2025 y la separación de L2I-01.

## 0.23.0 · Auditoría y calibración

- [Registro y auditoría del programa](docs/research-audit.md), [calibración externa sintética](docs/statistical-calibration.md) y [política propuesta](docs/research-policy.md). Mantener la pausa de nuevas evaluaciones económicas hasta que una propuesta supere las condiciones científicas y de recursos.

## 0.24.0 · Factibilidad y decisión estratégica

- [Revisión documental](docs/feasibility-0.24.0.md) completada sin candidatos GO. [Pausar la búsqueda](docs/informe-0.24.0.md) y conservar el trabajo. Sin protocolo nuevo, calendario de backtests, adquisiciones ni campaña L2.
- DES-01 requiere restricciones de transferencia históricas versionadas. VEN-01 requiere contratos individuales, garantías y suficientes vencimientos. MON-01 requiere medición contemporánea de sorpresas y ejecución en noticias. Ver [matriz y condiciones de reapertura](results/feasibility-0.24.0/decision_matrix.csv).
- Reconsiderar solo ante evidencia nueva que permita cumplir la [política adoptada](docs/research-policy.md), incluida una reserva independiente. Mantener L2I-01 pendiente con su calendario original y OI-01 sin etiquetas. Aplazar simulación de fondeo hasta contar con evidencia independiente y supuestos de ejecución verificados.

## 0.25.0 · Quant Terminal

- [Aplicación personal de Windows](docs/quant-terminal-user-guide.md) con inicio local, perfiles simple y avanzado, velas y replay causal, Order Flow, simulaciones sintéticas, biblioteca y gestor de datos. [Compilación reproducible](docs/quant-terminal-build.md) y [pruebas de la entrega](docs/informe-0.25.0.md).
- Mantener la compatibilidad con los archivos originales y repetir las pruebas de la distribución al actualizar el motor, el puente o los recursos. Próximas comprobaciones de producto entre equipos con distintas escalas físicas de pantalla y tecnologías de asistencia. Considerar firma del ejecutable si se amplía su distribución.
- Mantener la pausa científica de 0.24.0. El uso cotidiano de la interfaz no habilita evaluaciones sobre históricos, una captura prolongada ni la campaña de L2I-01. OI-01 continúa sin retornos posteriores. Todo 2025 sigue reservado.

## 0.26.0 · Autonomous AI Paper Trader

- [Agente IA](docs/ai-trader-user-guide.md) con sesión local independiente de Codex, cinco mercados ficticios, seis escenarios, reglas de referencia y regresión logística sintética. El filtro de riesgo es obligatorio para los dos motores.
- [Diario y contabilidad](docs/ai-trader-architecture.md) por sesión, explicación al corte original, resultados brutos y netos, exportación y recuperación sin reanudación. [Pruebas y QA](docs/ai-trader-validation.md) e [informe de distribución](docs/informe-0.26.0.md).
- Mantener Observador descriptivo. Una evaluación prospectiva sobre mercados reales requiere una hipótesis elegible, protocolo y autorización previos, calidad, presupuesto y potencia suficientes. No hay candidato autorizado. Siguen vigentes la reserva de 2025, la pausa de OI-01 y la separación de L2I-01.
- Próximas comprobaciones de producto en otros equipos Windows, distintas densidades físicas de pantalla y tecnologías de asistencia. Antes de modelar límites o ejecuciones parciales, exigir evidencia de capacidad y cola. Mantener cualquier ampliación científica separada de la demostración.

## 0.27.0 · Automated Strategy Discovery

- [Discovery Lab](docs/discovery-lab-user-guide.md) integrado en Quant Terminal. Ajuste local, comparación en dos períodos interiores, una elección por exterior, costos, límites de riesgo y registro reproducible por campaña. Se puede detener o reanudar el cálculo sin abrir una sesión del agente.
- [ASD-01](docs/protocolo-asd-01.md) completada en el panel horario de contado de BTC y ETH de 2022. Cero candidatos, media exterior neta −0,161 %. Conservar la especificación y su rechazo. La [calibración](docs/discovery-lab-validation.md) detectó la señal artificial fuerte, con cobertura insuficiente y precisión limitada frente a falsos positivos raros.
- Como trabajo de ingeniería, contrastar arranque, límites y accesibilidad en otros equipos Windows. Antes de otra campaña, registrar un presupuesto separado y comprobar con simulaciones la cobertura bajo dependencia y la potencia de la decisión conjunta. Ampliar datos o gramática requiere una pregunta y un alcance aprobados previamente.
- Fase C bloqueada. Sin conexión con el agente, OI-01, pilotos L2 ni cuentas financieras. Mantener 2025 fuera de toda selección, visualización e inferencia. No convertir la réplica del piloto en evidencia independiente.

## 0.28.0 · Autonomous Futures Alpha Discovery

- [Perpetuos en Discovery Lab](docs/informe-0.28.0.md) con cuenta compartida, dos direcciones, abstención, financiación, control de exposición, recuperación de ensayos y diagnóstico hipotético de fondeo.
- [ASD-02](results/discovery-0.28.0/README.md) cerrada. Las 48 combinaciones de regla y corte tuvieron puntuación negativa. Tres exteriores en efectivo y cero candidatos. La réplica coincidió. No ampliar la búsqueda a partir de esos resultados ni presentar el ahorro relativo como rentabilidad.
- Próximo paso propuesto para un encargo separado, registrar y dimensionar una calibración sintética de la decisión completa con ventanas de duración histórica. Mantener cerrada C y conservar las reservas. La [factibilidad de scalping](docs/factibilidad-scalping-0.28.0.md) sigue sin evidencia de ejecución.

## 0.29.0 · Adaptive Alpha Discovery

- [Investigación nocturna](docs/guia-investigacion-nocturna.md) en Windows. Búsqueda por lotes adaptativos, riesgo monetario compartido, salidas temporales o por barreras, diario recuperable y revisión offline de decisiones y gastos.
- [ASD-03](docs/informe-0.29.0.md) habilitada para exploración A/B en 1 h y 4 h. Primaria histórica **pendiente de inicio por el titular**. Conservar sus tres elecciones, incluso efectivo, rechazos y errores. Si se reproduce, comparar los diarios por clave sin elegir por rendimiento.
- [Calibración](docs/validacion-asd-03.md) de 18 campañas completas con cinco activos ficticios. La precisión es insuficiente para confirmar. Para estudiar tasas bajas de error hará falta registrar más réplicas y capacidad de cálculo. Para frecuencias subhorarias faltan datos de ejecución. Mantener C y todo 2025 cerrados.

## 0.30.0 · Alpha Discovery V2

- La [auditoría posterior de ASD-03](docs/auditoria-asd-03.md) conserva el resultado desfavorable de la primaria privada. Se mantiene la versión 0.29.0.
- [ASD-04](docs/protocolo-asd-04.md) queda lista para el inicio del titular. Revisar integridad, actividad, controles, riesgos y abstenciones del procedimiento completo. Una eventual réplica exige otro ID y la misma receta. Sin selección por exteriores ni acceso a la reserva.
- La [calibración](results/discovery-0.30.0/calibration.md) solo alcanza al diagnóstico reducido. Para caracterizar el perfil profundo hacen falta campañas de igual tamaño y un presupuesto independiente. Una candidatura permitiría proponer un registro posterior sobre datos genuinamente independientes.

## 0.31.0 · Multi-Strategy Alpha Discovery

- La [auditoría de ASD-04](docs/auditoria-asd-04.md) preserva el cierre desfavorable de la primaria. [ASD-05](docs/protocolo-asd-05.md) prioriza combinaciones causales en perpetuos, controles simples, especialistas y una cuenta común con riesgo limitado.
- [Primaria auditada](docs/auditoria-asd-05.md). Tres pérdidas, 203 cierres, una liquidación de ETH y ninguna candidatura. Preservar los resultados, descartes y la [calibración previa](docs/specialist-calibration.md).
- Después del informe evaluar si hay fundamento para una validación independiente, una simulación prospectiva con cotizaciones públicas o un estudio de fondeo con reglas fechadas. Cada paso requiere protocolo y autorización propios. Kalshi queda pospuesto.

## 0.32.0 · Alpha Discovery Engine Repair

- [CAL-032](docs/validacion-cal-032.md) terminó con dictamen desfavorable. Mejoró el recuento de señales bidireccionales y localizadas. La propuesta de interacciones y la regresión de tendencias impiden recomendar otra exploración histórica.
- Conservar la variante, los seis cierres de selección por par y el piloto. La [noche del titular](docs/guia-cal-032.md) mide precisión en 200 campañas por escenario y contrasta tres presupuestos en un único mercado común. No sustituye los 2.000 pares a escala completa.
- Antes de cambiar la búsqueda, exigir otra hipótesis, protocolo y reserva independiente. Distinguir ampliar combinaciones observables de alterar el ranking por resultados ya conocidos. No relajar costos ni restricciones para recuperar los aciertos perdidos.

## 0.33.0 · Autonomous AI Research Lab

- [ASD-06](docs/protocolo-asd-06.md) habilita la exploración local de cinco perpetuos. La [prueba de integración](docs/qa-asd-06.md) no produce evidencia de rentabilidad. La [primaria histórica](docs/auditoria-asd-06.md) finalizó por agotamiento de agenda con 10.660 cargos y cero candidatas exteriores.
- Conservar sin cambios la [noche CAL-032](docs/auditoria-cal-032.md) y [CAL-033](docs/validacion-cal-033.md). El acceso directo a pares recuperó la interacción conocida en un panel. Faltan replicación independiente y precisión para certificar la decisión. Validar nuevas hipótesis sobre interacciones desconocidas solo tras otro registro.
- La auditoría de la primera noche concilia huellas, cargos, controles compartidos y selección congelada. Conservar su cierre sin candidatas. La suficiencia del entrenamiento tras huecos y la calibración son temas para un eventual protocolo nuevo. No repetir descartes ni usar el exterior para ajustar otra regla. Estudiar la factibilidad de una muestra independiente y una eventual evaluación prospectiva en 2027 solo con autorización. Sin usar 2025 o 2026. Mantener la integración automática con IA cerrada hasta demostrar aislamiento y resolver el mecanismo de gasto.

## 0.34.0 · Adaptive Alpha Research Engine

- [ASD-07](docs/protocolo-asd-07.md) incorpora tres mecanismos, memoria por lotes, especialistas, filtros de régimen, evaluación de modelos antes de elegir, carteras con capital común y diagnóstico económico. Los perfiles de recursos se verifican por equivalencia de resultados. El [preflight](docs/preflight-asd-07.md) excluye Scalping histórico.
- La [distribución verificada](docs/informe-0.34.0.md) queda preparada para el inicio personal de ASD-07 desde Research Lab. Al cerrar, conciliar el ZIP compacto y los cargos contra el diario. Conservar todos los resultados. Si no hay finalistas, dejar cerrado el exterior. Si las hay, respetar la selección previa y tratar 2024 como muestra reutilizada.
- [CAL-034](docs/validacion-cal-034.md) sigue sin certificación. La evaluación reservada de 2.008 paneles requiere una decisión aparte. Codex automático requiere garantías de aislamiento y gasto. Mantener operativos el camino local y el intercambio manual.
- Una validación prospectiva en 2027 requeriría protocolo, datos genuinamente independientes, calibración suficiente, evaluación de cobertura y costos y una nueva autorización. Mantener sin acceso 2025 y 2026. No conectar estas reglas con el agente, cuentas ni servicios.

## Hitos condicionales, sin implementación ni autorización de ejecución

| Versión | Línea | Condición previa |
|---|---|---|
| Pospuesto | Prediction Market Research | Estudiar factibilidad de fuentes, costos, reglas de resolución y alcance permitido |
| Sin versión asignada | AI Market Analyst | Investigación contextual separada del buscador y del agente |
| Sin versión asignada | Live Paper Trading | Autorización específica, candidato elegible y protocolo prospectivo aprobado |
| Sin versión asignada | Prop Firm Simulator | Reglas verificadas y candidatos que justifiquen evaluarlas |

## Criterios para investigaciones posteriores

- Para una hipótesis independiente, registrar primero el mecanismo, el calendario, la incertidumbre, los costos y la regla de decisión. El signo inverso de CSM-01 y los regímenes que rindieron mejor ya se observaron y no son pruebas independientes.
- Separar la exploración económica de la confirmación. Exigir preflight favorable, datos independientes y criterios congelados antes de un estudio confirmatorio.
- Registrar por separado cualquier regla de salida y su fundamento antes de medir retornos. Evitar ajustar vencimientos con el MFE observado.
- Antes de extender el panel a otras garantías, revisar duplicación de subyacentes, [compatibilidad de mercados](docs/mercados-0.8.0.md), fuentes de deslistados y [datos de microestructura](docs/datos-0.7.0.md). Mantener 2025 cerrado.
- Definir cómo representar ventanas sin datos para estudios de varios años manteniendo el reloj y la trazabilidad del motor.
- Incorporar escenarios adversos de liquidez sin tocar los parámetros de las estrategias de referencia.

## Extensiones de simulación

- Verificar supuestos de ejecución con datos de mayor resolución si una hipótesis justifica el costo. Para órdenes limitadas se necesitaría modelar cola y fills parciales.
- Antes de pasar de posiciones aisladas a una cartera de derivados, obtener escalones históricos de mantenimiento, reglas de garantía y trayectoria de marca de mayor resolución. Conciliar liquidaciones y gaps bajo reglas fechadas. Mantener el límite de nominal mientras falte esa evidencia.
- Conservar los límites diarios y totales ilustrativos incorporados en 0.28.0. Cualquier otra regla de fondeo requiere explicitar calendarios, valoración e incertidumbre sin seleccionar por cumplimiento.
