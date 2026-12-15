# Quant Backtest 0.24.0 · Factibilidad y decisión estratégica

## Resumen ejecutivo

**Recomiendo pausar el proyecto de búsqueda de ventajas cuantitativas.** Ninguna de las tres preguntas justifica preparar hoy un protocolo. Se conservan el motor, los datos, el registro científico y las pruebas. No se recomienda abrir otra versión de investigación por calendario.

[Análisis documental con fuentes y costos](feasibility-0.24.0.md) · [Matriz de decisión](../results/feasibility-0.24.0/decision_matrix.csv) · [Política vigente](research-policy.md)

| Línea y pregunta | Qué información nueva aportaría | Qué impide avanzar | Decisión |
|---|---|---|---|
| Swing · DES-01 | Cuándo los inversores de un proyecto pueden transferir por primera vez tokens bloqueados | Faltan calendarios versionados con cancelaciones, bajas y una cohorte futura independiente. La liberación no implica venta | NO-GO |
| No direccional · VEN-01 | Cuánto remunera la convergencia contractual al vencer un futuro de BTC | El panel local contiene perpetuos. Faltan contratos individuales, liquidación y garantías históricas. Cada trimestre añade como máximo una fecha común | NO-GO |
| Intradiario · MON-01 | Qué parte inesperada de una decisión monetaria aún queda por incorporar a BTC | Las 16 reuniones ordinarias previstas en 2023–2024 no proporcionan expectativas previas ni cotizaciones sincronizadas durante el anuncio | NO-GO |

**Qué significa la pausa.** Son decisiones de asignación de recursos. No se midió la rentabilidad de estas ideas. En los tres casos la potencia y la plausibilidad después de costos son indeterminadas. Verificar un anuncio, una ficha contractual o una fecha de reunión aislados dejaría sin resolver otros requisitos obligatorios. Por eso ninguna propuesta se clasificó como INDETERMINADA a nivel de decisión global.

Las fricciones de referencia serían 12/17 pb por vuelta de perpetuo antes del funding y 38/76 pb por nominal de una pata cubierta antes del riesgo de réplica y la remuneración del capital. Se eligieron ejemplos de siete días, 90 días y cuatro horas para dimensionar exposición y una vuelta base extra como margen material. Son supuestos ilustrativos. No se estimaron ganancias, frecuencia realizada ni potencia a partir de filas o resultados de estudios anteriores.

## Condición de reapertura

Reconsiderar la pausa únicamente si cambia una limitación documentada en la matriz y es viable resolver las demás dentro del presupuesto. Una propuesta deberá justificar una reserva realmente nueva, procedencia temporal, economía tras costos y posibilidad de calibrar la decisión completa antes de mirar etiquetas. No se recomienda ninguna línea nueva, adquisición ni captura.

- **L2I-01** sigue pendiente con su [protocolo](protocolo-0.17.0.md) y [calendario](protocolo-0.18.0.md) originales. Sin capturas nuevas, ajustes de reloj, cambios de cobertura ni desplazamientos de fechas.
- **OI-01** conserva B sin etiquetas posteriores. CML-01 conserva C. No se modificaron estudios archivados ni protocolos congelados. Se mantuvo todo 2025 fuera de la revisión y la selección.
- La [propuesta de 0.23.0](https://github.com/Muriciod/quant-backtest/blob/c2fcccf/docs/research-policy.md) pasó a ser obligatoria para preguntas nuevas en [AGENTS.md](../AGENTS.md) y en los skills [quant-research-audit](../.agents/skills/quant-research-audit/SKILL.md) y [l2-data-integrity](../.agents/skills/l2-data-integrity/SKILL.md). Sus límites iniciales por idea son 8 horas humanas, 2 horas de CPU, 1 GiB adicional y cero compras o descargas de mercado.

## Trazabilidad

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/96506db5df87211911446d502e41508cc376190b) · `96506db5df87211911446d502e41508cc376190b` · 528 pruebas aprobadas.

La revisión partió de main limpio y sincronizado en [c2fcccf](https://github.com/Muriciod/quant-backtest/commit/c2fcccf8a32eae39fcfaefbbdb501364b9bd8718). Las 528 pruebas pasaron antes y después de los cambios. Se verificaron los 20 campos de la matriz para cada propuesta, la aritmética de costos y espacio y los enlaces locales. Se usó la política de 0.23.0 sobre los inventarios del proyecto y publicaciones externas anteriores a 2025. Context7 se consultó para la lectura de la matriz CSV, sin usarlo como evidencia económica. Los costos de adquisición y el tamaño completo de los archivos faltantes son desconocidos. Las estimaciones de espacio solo dimensionan tablas normalizadas.

No se implementaron estrategias, herramientas, simuladores ni dependencias. El único cambio en el paquete es la versión. No hubo nuevos backtests, consultas de retornos posteriores, descargas de mercado, servicios pagos, aprendizaje automático ni operaciones reales.
