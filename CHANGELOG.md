# Changelog

## 0.34.0 · Adaptive Alpha Research Engine

[Implementación y empaquetado verificados en `main`](https://github.com/Muriciod/quant-backtest/commit/2813ef0f25592b453b19b198ff428b03dd706136) · `2813ef0f25592b453b19b198ff428b03dd706136`. **1.940 pruebas aprobadas**, 192 más que en la versión anterior. ASD-07 admite una unidad privada para sus diarios y exportaciones. El historial conserva los resultados previos en su ubicación original. [Informe de entrega](docs/informe-0.34.0.md) y [comprobantes](results/discovery-0.34.0/README.md).

- [ASD-07](docs/protocolo-asd-07.md) sustituye la agenda de ASD-06 por lotes con memoria de desarrollo. Se conservan las búsquedas anteriores en modo consulta. Los controles compartidos se cobran una vez. La selección cierra la generación antes del exterior exploratorio.
- [Entrenamiento por calendario](docs/preflight-asd-07.md) y por tramo con purga y elegibilidad según modelo, activo y corte. Pruebas de persistencia, residuo y recuperación entre 15 min y 1 día. Especialistas Long y Short, hasta siete días de permanencia, margen aislado o cruzado y carteras sobre un solo capital simulado.
- [Research Lab](docs/guia-asd-07.md) añade perfiles de duración, desglose de causas de descarte, seguimiento de propuestas, operaciones con velas, paquete interior, exportación compacta y copia privada. El inicio histórico espera confirmación del titular. La [CLI](docs/codex-cli-034.md) sigue bloqueada por dos garantías pendientes.
- [QA histórico de desarrollo](docs/qa-asd-07.md) cerrado con 36 cargos y 135 ajustes válidos, 13.685 operaciones simuladas y 23.735 pagos. En base hubo cuatro casos netos positivos y 32 negativos. El ejercicio no selecciona candidatas ni evalúa 2024.
- [CAL-034](docs/validacion-cal-034.md) conserva el piloto de verificación de 18 paneles. Sin certificación ni confirmación económica. No se abrió la evaluación reservada.

## 0.33.0 · Autonomous AI Research Lab

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/1df7f19b148bfcca9abb353663c8be0ded73aaf7) · `1df7f19b148bfcca9abb353663c8be0ded73aaf7` · 1.748 pruebas aprobadas, 222 más que en 0.32.0. [Informe de entrega](docs/informe-0.33.0.md) y [evidencia](results/discovery-0.33.0/README.md).

- [Research Lab](docs/guia-asd-06.md) para investigaciones A/B de desarrollo real o ficticio. Contrato v1 y editor por bloques, catorce plantillas, ficha privada pendiente, comparaciones y filtros de entrada por modelo y régimen. Publicación previa del [protocolo](docs/protocolo-asd-06.md) en eedd650.
- [Cobertura verificada](docs/preflight-asd-06.md) para los cinco perpetuos de 2021–2024, con segmentos discontinuos, seis temporalidades y exclusiones locales. Los cargos de QA no abrieron el exterior. Las [ocho integraciones](docs/qa-asd-06.md) fueron negativas.
- Cuenta simulada con margen, apalancamiento, liquidación aproximada, funding, salidas parciales y riesgo. Conservación de propuestas, controles y cargos, selección congelada, panel, explorador y exportaciones verificadas. El [canal automático de Codex](docs/codex-cli-033.md) permanece inactivo en la instalación revisada.
- [CAL-032](docs/auditoria-cal-032.md) se conserva desfavorable. [CAL-033](docs/validacion-cal-033.md) produjo tres recuperaciones en cinco casos fuertes frente a dos de la referencia. Alcance reducido, sin certificación ni promoción.
- 23/12/2026. [Auditoría de la primaria ASD-06](docs/auditoria-asd-06.md): 10.657 interiores y tres exteriores congelados, cero candidatas y cero consultas a Codex. Se conserva el cierre desfavorable.

## 0.32.0 · Alpha Discovery Engine Repair

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/40c2469c8a5d83150ce17fc27f783fca4ea19117) · `40c2469c8a5d83150ce17fc27f783fca4ea19117` · 1.526 pruebas aprobadas, 97 más que en 0.31.0.

- [Diagnóstico del investigador](docs/guia-cal-032.md) en Discovery Lab. Auditoría, comparación de motores, trazas por etapa y lado, comprobación breve, reserva nocturna manual y ZIP verificables. Conserva los diarios y distribuciones anteriores.
- [ASD-05](docs/auditoria-asd-05.md) cerró sin candidatura, con 203 cierres y −4,394 % medio por cuenta. La conciliación de solo lectura no abrió precios ni repitió ensayos históricos.
- [CAL-032](docs/validacion-cal-032.md) comparó la referencia y una variante con cobertura inicial por familia y diversificación de padres. Recuperaciones 59/170 y 105/170. Falsos 0/170 en ambos, sin acreditar el 5 % por escenario. Dictamen desfavorable por Long e interacción. La calibración nocturna sigue pendiente de inicio expreso en el EXE.
- [Informe de entrega y aceptación](docs/informe-0.32.0.md) · [Protocolo](docs/protocolo-cal-032.md) · [Evidencia](results/discovery-0.32.0/README.md).

## 0.31.0 · Multi-Strategy Alpha Discovery

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/9b5c41036607b759d0152a4ba7b0ba203ede6315) · `9b5c41036607b759d0152a4ba7b0ba203ede6315` · 1.429 pruebas aprobadas, 91 más que en 0.30.0. [Informe de entrega y QA de Windows](docs/informe-0.31.0.md).

- [ASD-05](docs/protocolo-asd-05.md) incorpora un [compositor de doce familias](docs/strategy-composer.md), especialistas por activo y sentido, selección causal con abstención y [margen aislado y cruzado](docs/futures-margin-engine.md) con niveles de hasta 10×. El informe conserva cuentas independientes, trazabilidad de operaciones, controles, desglose y dos ZIP.
- [Deep Research](docs/multi-strategy-user-guide.md) con objetivo nocturno de 101.100 ensayos para dos trabajadores, reanudación, verificación y avance separado de la calibración. [Cobertura](docs/data-eligibility-asd-05.md) de 600 registros en cinco perpetuos de 2021–2022. Se habilitan 15 min, 1 h y 4 h. Los 5 min quedan fuera por una marca ausente.
- [ASD-04](docs/auditoria-asd-04.md) terminó sin candidatos y con media de −2,28 %. La [calibración reducida de ASD-05](docs/specialist-calibration.md) dio 0/2 detecciones localizadas, igual que el comparador emparejado. Se conserva el resultado. La primaria histórica queda pendiente del titular. C, reserva de 2025, OI, L2 y operaciones reales siguen cerrados.

## 0.30.0 · Alpha Discovery V2

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/67e01fa99aa1057e704b090e257d7beb9cb31bd1) · `67e01fa99aa1057e704b090e257d7beb9cb31bd1` · 1.338 pruebas aprobadas, 61 más que la base.

- [ASD-04](docs/protocolo-asd-04.md) separa controles y rentabilidad absoluta. 50.400 configuraciones por corte, siete opciones de modelo, seis contextos, cinco familias y dos frecuencias. Todas las selecciones preceden a la evaluación exterior.
- [Deep Research local](docs/alpha-discovery-v2-user-guide.md) con plan por capacidad, diario compacto, pausa, recuperación, réplica, dos ZIP y revisión offline. Con cuatro trabajadores el objetivo N8 es 108.000, techo global de 120.000 intentos.
- [Auditoría de ASD-03](docs/auditoria-asd-03.md) sin reevaluar descartes. [Calibración reducida](results/discovery-0.30.0/calibration.md) sin falsas candidaturas en diez recorridos nulos y con dos omisiones de señal localizada. Sin precisión confirmatoria. Comprobados 360 registros de 2021–2022, sin nuevas etiquetas. Primaria y réplica pendientes del titular.
- [Validación](docs/alpha-discovery-v2-validation.md) e [informe de entrega](docs/informe-0.30.0.md). Fase C, OI, L2, reserva de 2025 y toda operación financiera siguen cerrados.

## 0.29.0 · Adaptive Alpha Discovery

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/c6e99a8bcb45c18bdbfa960070f01880b07e8054) · `c6e99a8bcb45c18bdbfa960070f01880b07e8054` · 1.277 pruebas aprobadas. 1.103 de la base y 174 casos adicionales.

- [Investigación nocturna](docs/guia-investigacion-nocturna.md) para Windows. Hasta ocho horas locales, inicio explícito, cuatro procesos de cálculo como máximo, cierre de ventana con o sin pausa, recuperación, historial y exportación privada. Se conservan la distribución 0.28.0 y las campañas anteriores.
- [ASD-03](docs/protocolo-asd-03.md) amplía el diseño a cinco familias, 1 h y 4 h, 5.600 configuraciones posibles y 720 ensayos interiores en tres cortes. Riesgo monetario conjunto, exposición con margen de seguridad, vencimiento o barreras, reglas simples, Ridge y dos métodos de árboles. Comparación con efectivo, regla direccional y referencia pasiva.
- [Evidencia](results/discovery-0.29.0/README.md) de 18 campañas de calibración ficticias. Cero candidaturas completas en diez recorridos de ruido, seis con algún corte favorable. Precisión insuficiente para confirmar. [Preflight](docs/preflight-asd-03.md) de 360 registros de 2021–2022 sin evaluar retornos. **Primaria y réplica históricas pendientes del titular**. Fase C cerrada.
- [Validación técnica](docs/validacion-tecnica-0.29.0.md) y [entrega](docs/informe-0.29.0.md). Próximo paso autorizado, iniciar la primaria desde el ejecutable y revisar los tres cortes antes de solicitar una réplica fiel. Las sesiones privadas no se publican automáticamente.

## 0.28.0 · Autonomous Futures Alpha Discovery

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/a2473816c9031c39d0409b5b8be0f9c546867dfa) · `a2473816c9031c39d0409b5b8be0f9c546867dfa` · 1.103 pruebas aprobadas.

- [Futuros perpetuos](docs/quant-terminal-user-guide.md) en Discovery Lab. Ejercicios ficticios, informe offline, reproducción fija, verificación y exportación privada. Se conservan contado, el agente de demostración y la biblioteca.
- [Cartera compartida](docs/discovery-lab-architecture.md) con largos, cortos, efectivo, riesgo por marca y financiación por instante. Ridge y boosting de regresión, tres cortes temporales, desglose económico, gráfico causal con revelación y diagnóstico de fondeo configurable.
- [ASD-02](results/discovery-0.28.0/README.md) concluyó con **cero candidatos** en cinco perpetuos de 2021–2022. Las 48 puntuaciones fueron negativas y los tres cortes posteriores permanecieron en efectivo. Las 51 huellas coincidieron entre diarios. La calibración es inconclusa y la fase C sigue cerrada.
- [Validación](docs/validacion-asd-02.md) en tres ciclos. 974 pruebas preservadas y 129 nuevas, 1.103 aprobadas. [Informe, límites y distribución de Windows](docs/informe-0.28.0.md). [Scalping](docs/factibilidad-scalping-0.28.0.md) limitado a factibilidad y costos. Sin órdenes reales ni nuevas reservas abiertas.

## 0.27.0 · Automated Strategy Discovery

[Implementación verificada en `cx/quant-0270`](https://github.com/Muriciod/quant-backtest/commit/7f5018bfea74d9dab8d063c646148299640939d8) · `7f5018bfea74d9dab8d063c646148299640939d8` · 974 pruebas aprobadas.

- [Discovery Lab](docs/discovery-lab-user-guide.md) en Quant Terminal. Investigación local con perfiles de recursos, progreso, pausa, recuperación, comparación y explicación de descartes. Historial SQLite, exportación y réplicas verificables.
- [Búsqueda acotada](docs/discovery-lab-architecture.md) con regresión logística y Ridge, árboles y boosting. Selección solo en ventanas interiores, purga temporal, costos, riesgo y evaluación cronológica exterior contra efectivo y compra pasiva.
- [ASD-01](docs/protocolo-asd-01.md) en contado horario de BTC y ETH de 2022. Cero candidatos de 48 ensayos internos. Dos exteriores en efectivo y un tercero con −0,483 % neto. Media exterior −0,161 %. Coincidieron los resultados del piloto y la réplica.
- [Validación](docs/discovery-lab-validation.md) con 256 trayectorias sintéticas, 136 pruebas nuevas, las 838 anteriores y tres ciclos de QA. [Informe, capturas y distribución para Windows](docs/informe-0.27.0.md).
- [Excepción prospectiva A/B](docs/research-policy.md) limitada al laboratorio. Confirmación independiente bloqueada, calibración insuficiente para promoción y 2025 reservado. Sin acceso de la búsqueda a OI-01, L2 ni cuentas. Se conservan las decisiones anteriores.
- Se corrigió una interrupción del reloj del agente sintético al pausar mientras se guardaba un corte. El agente sigue separado del laboratorio.

## 0.26.0 · Autonomous AI Paper Trader

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/507e375f05065a7a5bed3547f27041306e4006d9) · `507e375f05065a7a5bed3547f27041306e4006d9` · 838 pruebas aprobadas.

- [Agente IA](docs/ai-trader-user-guide.md) integrado en Quant Terminal. Demostración autónoma sin conexión, con cinco mercados, seis escenarios, velas en seis intervalos, controles de ritmo y explicación de cada decisión.
- [Dos políticas independientes](docs/ai-trader-architecture.md), una regla de referencia y una regresión logística calibrada exclusivamente con datos sintéticos. Cartera virtual con riesgos, costos, saltos, financiación, latencia y capacidad limitada. El observador describe BTC y ETH. Paper Trading sobre mercados reales sigue pendiente.
- Diario por sesión con lectura histórica al corte, comprobación SHA-256, CSV y JSON. Historial gráfico, desglose de costos y estadísticas que incluyen las pérdidas, los rechazos y las esperas. Recuperación de sesiones interrumpidas sin duplicar resultados.
- [Validación](docs/ai-trader-validation.md) con 838 pruebas aprobadas, incluidas las 660 originales. Se repitieron cinco escenarios y se probaron la ventana, el cierre inesperado y el ZIP portable. [Informe y capturas](docs/informe-0.26.0.md).
- Se mantuvieron la reserva de 2025 y la pausa científica. Sin nuevos estudios históricos, retornos posteriores de OI-01, campaña L2I-01 ni órdenes financieras.

## 0.25.0 · Quant Terminal

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/4461eec5e0a277759ed0ab273df69d82f5989121) · `4461eec5e0a277759ed0ab273df69d82f5989121` · 660 pruebas aprobadas.

- [Aplicación de escritorio para Windows x64](docs/quant-terminal-user-guide.md) con bienvenida, dos niveles de experiencia, modos claro y oscuro, preferencias locales, accesibilidad y glosario. [Compilación portable](docs/quant-terminal-build.md) sin servidor.
- Mercado histórico con seis intervalos, replay causal y capas según cobertura. Huella de operaciones y libro L2 de pilotos anteriores. Monitor público manual con cuota, reserva y parada segura. Gestor de fuentes con verificación de integridad.
- Dos demostraciones sintéticas con el motor original y siete reglas disponibles. Biblioteca de 37 fichas con decisiones, protocolos, informes y gráficos. Sin cambios científicos, campañas ni acceso a la reserva de 2025.
- [Informe de pruebas y limitaciones](docs/informe-0.25.0.md). 660 pruebas aprobadas, incluidas las 528 originales. Verificación visual del EXE, del ZIP extraído y del recopilador con transporte sintético.

## 0.24.0 · Research Feasibility & Strategic Decision

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/96506db5df87211911446d502e41508cc376190b) · `96506db5df87211911446d502e41508cc376190b` · 528 pruebas aprobadas.

- [Revisión documental](docs/feasibility-0.24.0.md) y [matriz](results/feasibility-0.24.0/decision_matrix.csv) sobre liberación de tokens, convergencia al vencimiento y sorpresas monetarias. Tres NO-GO por factibilidad actual. Potencia y rentabilidad indeterminadas.
- [Decisión de pausar](docs/informe-0.24.0.md) y [política prospectiva](docs/research-policy.md) incorporada en AGENTS.md y los dos skills propios. Se preservaron los protocolos, OI-01 sin etiquetas, L2I-01 pendiente y la reserva de 2025. Sin backtests nuevos.

## 0.23.0 · Research Program Audit & Statistical Calibration

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/ba7585b05a5e945feda76d7f64fae350f9b97ba0) · `ba7585b05a5e945feda76d7f64fae350f9b97ba0` · 528 pruebas aprobadas.

- [Auditoría histórica](docs/research-audit.md) de 0.1.0 a 0.22.0 con 34 entradas, 3.720 filas de detalle y matrices de reutilización y factibilidad.
- [Calibración registrada](docs/protocolo-0.23.0.md) de los métodos de planificación y remuestreo. [Resultados](docs/statistical-calibration.md) con incertidumbre Monte Carlo y validación del MDE del motor de factibilidad.
- [Informe ejecutivo](docs/informe-0.23.0.md) y [política propuesta](docs/research-policy.md). Pausa de nuevas evaluaciones económicas. Se mantienen las decisiones históricas, OI-01 sin etiquetas, L2I-01 pendiente y 2025 reservado.

## 0.22.0 · Open Interest Shock & Recovery

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/1fc5f19b17bcfdc59e8e33212d2f10b522831620) · `1fc5f19b17bcfdc59e8e33212d2f10b522831620`

- [Protocolo previo](docs/protocolo-0.22.0.md), [presupuesto](docs/presupuesto-0.22.0.md) e [inventario](results/oi-0.22.0/inventory.csv) de 3.654 ZIP de métricas verificadas. Se controlan unidades, huecos y disponibilidad temporal supuesta.
- [Preflight de OI-01](docs/factibilidad-0.22.0.md) con controles históricos, bloques conjuntos y [gráficos](docs/oi-0.22.0.svg). Los 330 pares representan 233 grupos. Potencia insuficiente para 20 pb, clasificación B sin medir retornos posteriores.
- [Informe](docs/informe-0.22.0.md) con limitaciones y próximos pasos. Pasaron 522 pruebas y coincidieron las réplicas. Se conservaron CML-01, L2I-01 y la reserva de 2025.

## 0.21.0 · Cross-Market Lead-Lag Research

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/491a361020d6473bc846ddabc3c3d1d343e104fc) · `491a361020d6473bc846ddabc3c3d1d343e104fc` · 496 pruebas aprobadas.

- [Registro previo de CML-01](docs/protocolo-0.21.0.md) y [auditoría](docs/informe-0.21.0.md) de perpetuos USDT en 15 min, 1 h y 4 h. Preflight horario aprobado con cota de potencia conjunta de 86,27 %.
- Evaluación exploratoria con controles cronológicos y bootstrap conjunto. En 2.243 eventos la mejora del MSE fue −31,67 pb². [Economía](docs/economia-0.21.0.md) de −14,32 pb netos base y −19,32 pb adversos por evento. Clasificación C.
- [Gráficos reproducibles](docs/leadlag-0.21.0.svg) y [resúmenes](results/leadlag-0.21.0/). Se preservan la reserva de 2025, las líneas archivadas y L2I-01 pendiente de factibilidad.
- Pasaron 496 pruebas, incluidas las 478 originales. Coincidieron byte por byte los ocho archivos de dos corridas y el gráfico.

## 0.20.0 · Market Data Reliability

[Commit de la versión verificado en main](https://github.com/Muriciod/quant-backtest/commit/fd2b8f3ea73b29a07b07257ca7d60851b6812854) · `fd2b8f3ea73b29a07b07257ca7d60851b6812854`

- [Auditoría de herramientas](docs/tooling-audit.md) con benchmarks reproducibles de Parquet y replay, y dos skills locales de auditoría científica e integridad L2.
- [Informe de la versión](docs/informe-0.20.0.md). Preflight Windows con prueba breve, reloj, conexión, almacenamiento y energía. Lanzamiento independiente con autorización expresa para BTCUSDT y ETHUSDT durante 86.400 s.
- Auditoría de cobertura bilateral, intervalos ausentes, recursos, inventario y doble replay. La primera prueba falló por reloj. Tras corregirlo, el preflight aprobó y la prueba breve registró 32/60 cortes válidos para BTC y 52/60 para ETH.
- El arranque autorizado del piloto terminó antes de capturar porque una muestra de Binance superó los límites de RTT y desfase.
- Presupuesto hasta 181 días con margen y copia independiente. La capacidad y la evidencia de cobertura disponibles son insuficientes para aprobar la campaña de 2027.
- Pasaron 478 pruebas. Los protocolos L2I-01 conservaron sus hashes.

## 0.19.0 · Almacenamiento y confiabilidad de la captura L2

[Commit de la versión verificado en main](https://github.com/Muriciod/quant-backtest/commit/14b9159b3535118db8f98c44e4246a6e78caf8f9) · `14b9159b3535118db8f98c44e4246a6e78caf8f9`

- [Informe de la versión](docs/informe-0.19.0.md). Sobre los mismos 90 segundos, 8.055.316 bytes originales, 5.125.967 FULL y 1.963.936 RESEARCH. Solo RESEARCH reduce bookTicker. L2, relojes, flujo y controles conservan su granularidad.
- Incorporó Zstandard, encadenamiento de segmentos, exportación por segundo, reserva de disco, controles horarios y comprobación obligatoria para capturas prolongadas. Añadió consulta separada de financiación efectiva.
- Corrigió los empates de recepción con secuencia nativa y el cierre tras una escritura parcial. Adelantó la renovación ante pérdida de alcance sin modificar la banda de 10 pb.
- Pasaron 475 pruebas, incluidas las 453 originales. Tres pilotos de 60 s. Reloj no apto, sin captura de 24 h, sin evaluación de retornos y con 2025 reservado.

## 0.18.0 · Recopilador público de microestructura

[Commit de la versión verificado en main](https://github.com/Muriciod/quant-backtest/commit/744f62ffcc35058d682ed955a0058f682e6a9880) · `744f62ffcc35058d682ed955a0058f682e6a9880`

- Registró el [calendario prospectivo de L2I-01](docs/protocolo-0.18.0.md) antes de los pilotos. Sin retornos, cambios de hipótesis ni uso de 2025.
- Añadió captura pública de Binance USDⓈ-M con validación U/u/pu, snapshots REST, rotación UTC, gzip, SHA-256, cuota y controles de PowerShell. Reutilizó el motor y el visor L2.
- En el [piloto principal](docs/informe-0.18.0.md) se recibieron 284.853 mensajes WebSocket de BTC y ETH en 90,025 s. La cobertura bilateral de 10 pb alcanzó 70 y 85 de 90 cortes. El reloj local requiere revisión antes de la campaña.
- Se conservaron las 429 pruebas previas y se añadieron 24. Pasaron las 453.

## 0.17.0 · Liquidez histórica L2

[Commit de la versión verificado en main](https://github.com/Muriciod/quant-backtest/commit/217a924865d7cd306f82fe91fb4c6ee12b48ccff) · `217a924865d7cd306f82fe91fb4c6ee12b48ccff`

- Publicó el [protocolo L2I-01](docs/protocolo-0.17.0.md) antes de descargar las muestras. La cobertura del primero de mes limita la versión al piloto técnico. Sin retornos ni cambios en OFA-01, FPR-01 o la reserva de 2025.
- Reconstruyó 1.010.853 filas L2 de BTC y ETH del 1 de junio de 2024 y concilió 17.271 puntas. Agregó un panel local con mapa, precio, flujo ejecutado, profundidad, persistencia, OBI y spread.
- Publicó el [inventario](results/l2-0.17.0/inventory.csv) y el [informe de calidad](docs/informe-0.17.0.md). Se verificaron dos réplicas idénticas y 429 pruebas, incluidas las 404 anteriores.

## 0.16.0 · Microstructure Signal Research

[Commit de la versión verificado en main](https://github.com/Muriciod/quant-backtest/commit/838c1c531c25867b431af86aafa06b52e02fa61e) · `838c1c531c25867b431af86aafa06b52e02fa61e`

- Archivó OFA-01 como inconclusa. Registró [FPR-01](docs/protocolo-0.16.0.md) antes de medir retornos. Reconstruyó 132.031 ventanas a partir de 459 sesiones válidas de cinco perpetuos. Conservó la reserva de 2025.
- Comparó señales continuas, regresiones expansivas y costos con financiación histórica. En evaluación, Pearson 0,0063, bruto +0,67 pb y neto base −11,34 pb. **C, económicamente desfavorable**. Se archiva sin estrategia para 0.17.0.
- Incorporó [informe y limitaciones](docs/informe-0.16.0.md), [gráficos](docs/flow-0.16.0.svg), remuestreo conjunto semanal y verificación independiente. 404 pruebas aprobadas, incluidas las 388 anteriores.

## 0.15.0 · OFA-01, presión agresora y reversión

- Conservó el protocolo de 0.14.0 y documentó criterios de calidad y sincronización antes del estudio. Evaluó cinco perpetuos en 92 fechas UTC con operaciones individuales, caché externa y lectura por bloques.
- Separó el preflight de la valoración a 30 minutos. Solicitó un ZIP de puntas de 74,35 MB. Incorporó latencia configurable, spread observado, comisiones, financiación y estrés de ejecución.
- Publicó el [informe](docs/informe-0.15.0.md) y el [visor](docs/ofa-0.15.0.html). Evidencia insuficiente con una señal long de BTC, ninguna short y cero pares. 2025 sigue reservado.
- Conservó las 364 pruebas y agregó verificaciones de causalidad, controles, costos, fuentes y reproducibilidad. Contrastó los recuentos por un segundo método y replicó 21 archivos.

## 0.14.0 · Piloto de microestructura USDⓈ-M

- Verificó 60 ZIP de los cinco perpetuos USDT para dos fechas de 2024 y reutilizó los pagos de financiación de 0.13.0. Conservó las diferencias de los agregados, los saltos de ID y el diagnóstico de intercalación de puntas en BTC y ETH.
- Incorporó [Footprint y flujo por nivel](src/quant_backtest/microstructure.py) para 1, 5 y 15 minutos, indicadores causales, pivotes confirmados, OI con demora explícita y cotizaciones posteriores al cierre. Publicó el [panel HTML autónomo](docs/flujo-0.14.0.html) y el [informe técnico](docs/informe-0.14.0.md).
- Redujo el pico de memoria a 158 MB mediante lectura directa en bloques. Las réplicas coincidieron en diez archivos. Conservó 341 pruebas e incorporó 23 de microestructura, conciliación, sincronización y reproducción.
- Registró [OFA-01](docs/protocolo-0.14.0.md) para un estudio de eventos long y short pendiente de cobertura. CAR-01 sigue archivada y todo 2025 queda reservado.

## 0.13.0 · Carry spot y perpetuo

- Registró [CAR-01](docs/protocolo-0.13.0.md) y su [excepción de disponibilidad](docs/addenda-carry-0.13.0.md) antes de medir retornos. Sincronizó spot, perpetuo, marca, índice y financiación de cinco activos en 2023–2024. Separó los pagos con marca aproximada y las horas suspendidas.
- Reutilizó las ejecuciones spot y las posiciones lineales para evaluar cantidades iguales, garantías segregadas, reserva, límites de volumen, cuatro ejecuciones por ciclo y sensibilidad al desfase. Añadió 75 series, [gráficos](results/carry-0.13.0/carry.html), libros contables y [verificación independiente](research/verify_0130.py).
- [Archivó CAR-01 con clasificación B](docs/informe-0.13.0.md) por rendimiento insuficiente ante el costo de oportunidad, sensibilidad a los costos y al funding, y déficits de garantía. Conservó las 313 pruebas y añadió 28. Las dos corridas coincidieron en los 15 archivos.
- Definió las dos líneas de investigación cripto y documentó [fuentes, brechas y costos de microestructura](docs/microestructura-0.14.0.md). Se conservan los estudios archivados y la reserva completa de 2025.

## 0.12.0 · Fuerza relativa transversal

- Reconstruyó el universo de perpetuos USDT de Binance con 391 símbolos, 395 tramos de actividad y 57 bajas con fuente. Recuperó series ausentes de REST y conservó las exclusiones, las correcciones de volumen y los pagos sin marca.
- Registró y evaluó [CSM-01](docs/protocolo-0.12.0.md) con velas diarias cerradas, fuerza a siete días y horizonte de 24 h. Midió quintiles, correlaciones entre activos, dependencia de BTC, estabilidad por año y régimen e incertidumbre por bloques mensuales.
- Comparó aportes long/short hipotéticos con efectivo, BTC spot, el universo equiponderado y los rangos centrados. Incorporó deriva, rotación, comisiones, deslizamiento, funding y salidas anticipadas. Publicó las [fichas de BTC, ETH, NEAR, AVAX y LINK](docs/activos-0.12.0.md) con criterios comunes.
- [Archivó CSM-01](docs/informe-0.12.0.md) por falta de continuidad predictiva y de ventaja neta estable. Conservó las 254 pruebas y los experimentos previos. Añadió 59 pruebas y un [gráfico interactivo](docs/momentum-0.12.0.html). Las dos corridas coincidieron en los 22 archivos. El motor sigue sin cambios y 2025 queda reservado.

## 0.11.0 · Funding continuo

- [FRC-02](docs/informe-0.11.0.md) evaluó todas las tasas válidas de BTCUSDT y ETHUSDT a 4, 8 y 24 h, con representación principal preregistrada, controles de temporalidad y diagnósticos por variable, activo y año.
- Auditó el corte del campo de marca de cargo y su sesgo temporal. Verificó el interés abierto de la muestra fija mensual y las tasas de calentamiento de diciembre de 2022.
- Archivó la hipótesis tras medir error predictivo y costos. Todo 2025 continúa reservado.

## 0.10.0 · USDⓈ-M Perpetual Futures

- Originales públicos 2023–2024 de BTCUSDT y ETHUSDT, con auditoría de contrato, marca, índice, tasas y disponibilidad de interés abierto. Correcciones trazadas a Binance REST. Reserva de 2025 intacta.
- Posición lineal long/short independiente con control de nominal, valoración por marca, comisiones, deslizamiento y funding por liquidación. Sin margen prestado, motor de liquidaciones forzosas ni acceso a cuentas.
- [Funding Rate Crowding](docs/informe-0.10.0.md) con [registro previo](docs/protocolo-0.10.0.md), controles históricos y potencia por bloques mensuales. Ninguna cola satisface los criterios. Se preservan los estudios anteriores y se incorpora conciliación independiente y réplica byte a byte.

## 0.9.0 · Entry Quality & Exit Management

- Auditoría de señales D en cinco horizontes y controles históricos causales. Cohortes por escenario y estado de ejecución.
- Salida al invalidarse la estructura y protección dinámica al cierre. Comparación de entradas fijas y cuentas completas, excursiones a horizonte común, conciliación y réplica.
- Se archiva D por falta de evidencia exploratoria de capacidad predictiva. Las salidas alternativas no revirtieron las pérdidas. [Informe](docs/informe-0.9.0.md) y [protocolo](docs/protocolo-0.9.0.md).

## 0.8.0 · Trade Economics

- Conciliación de 13.557 registros históricos. Breakeven, costos en R, beneficio potencial, R/R neto y rechazos económicos opcionales antes del fill.
- MFE, MAE, tiempos y captura con tratamiento conservador de la vela de salida. Distribuciones locales y verificación independiente.
- Continuación 4H con soporte 1H y recuperación en 15m, control sin filtro y tres escenarios de costos. Ninguna cuenta rentable. Se corrigió el PnL realizado por semestre durante la validación. Sin cambios en los resultados de 0.7.0.
- [Informe](docs/informe-0.8.0.md) · [Protocolo](docs/protocolo-0.8.0.md) · [Compatibilidad de mercados](docs/mercados-0.8.0.md).

## 0.7.0 · Systematic Trading Lab

- Hito A. Entrada protegida opcional, stop y objetivo a mercado, vencimiento, control de riesgo con costos, registro en R y resolución conservadora de ambigüedades.
- Hito B. Contexto temporal cerrado, pivotes confirmados, rupturas, barridos y VWAP diario y semanal. Tres estrategias exploratorias long spot, métricas de límites ilustrativos, gráficos SVG y verificación independiente.
- Las 18 cuentas perdieron dinero. Se mantienen los estudios previos y la reserva de 2025. [Protocolo](docs/protocolo-0.7.0.md) e [informe](docs/informe-0.7.0.md).

## 0.6.0 · Research Feasibility Engine

- Registro versionado con huella de las tres hipótesis y criterios previos. Preflight de frecuencia, controles, solapamientos, cantidad efectiva, potencia y viabilidad económica.
- Auditoría de los campos y unidades de 178 ZIP de 15m. Se reproduce la concentración de señales en 2017 con denominadores de cobertura y contraste en volumen base y cotizado.
- Compresión y sesiones quedan inviables para la ventaja objetivo bajo los escenarios registrados. Fuerza relativa queda limitada por disponibilidad del universo. La recomendación del estudio queda vacía y 2025 sigue reservado.
- [Protocolo](docs/protocolo-0.6.0.md) e [informe con calibración y revisión anual](docs/informe-0.6.0.md).

## 0.5.0 · Order Flow Research

- Cierre de la investigación de las seis estrategias históricas. Se preservan sus configuraciones y resultados.
- Campos opcionales de volumen cotizado, recuento de operaciones y compras agresoras en base y cotización. Compatibilidad con CSV OHLCV anteriores. Auditoría local de 712 archivos mensuales.
- Desequilibrio, delta, CVD, volumen relativo y desplazamiento causales. Estudio de eventos a una hora con controles anteriores no reutilizados, costos y regímenes previos.
- Calibración por grupos anuales en cinco escenarios y verificación independiente del recuento, solapamientos y retornos. Se registran también señales cuyo control más reciente excedió 28 días.
- [Protocolo](docs/protocolo-0.5.0.md) e [informe](docs/informe-0.5.0.md). Se archiva la hipótesis por evidencia insuficiente. Se mantiene cerrado 2025.

## 0.4.1 · Market Regime Analysis & Statistical Calibration

- Incorporación de 328 archivos mensuales anteriores a 2021 y revisión de 96 de 2021. Se aíslan aperturas desalineadas fuera del recorte y se publican las incidencias sin corregir los originales.
- Atribución a dirección, volatilidad y persistencia con datos anteriores a cada día. Comparación de 636 corridas nuevas y 96 referencias históricas de EMA y Donchian sin cambios en sus señales.
- Calibración sintética de cobertura, falsos positivos, potencia y ajuste por comparaciones múltiples. Se conservan los criterios previos, el historial de pérdidas y la reserva completa de 2025.
- [Informe cuantitativo](docs/informe-0.4.1.md) y [diseño previo](docs/protocolo-0.4.1.md). Ambas candidatas quedan con evidencia insuficiente.

## 0.4.0 · Statistical Robustness & Validation

- Tamaño fijo compatible con las órdenes anteriores, nominal porcentual y presupuesto con comisión. Se registran señales, episodios de entrada, intentos, vencimientos y rechazos por separado.
- Auditoría de 25.383 rechazos, reproducción de 312 configuraciones históricas y conciliación paralela de 1.704 trayectorias. Se mantienen los seis algoritmos originales.
- Walk-forward con 250 velas previas, sensibilidad paramétrica, concentración, rachas, recuperación y remuestreo conjunto de bloques diarios. Intervalos marginales, contraste del máximo centrado y corrección de Holm.
- [Informe estadístico](docs/informe-0.4.0.md), [sensibilidad al capital](docs/sizing-0.4.0.md) y [protocolo de reserva](docs/protocolo-futuro-2025.md). Ninguna candidata admitida. Se mantienen cerrados los datos de 2025 para la investigación.

## 0.3.0

- Biblioteca configurable de EMA, Donchian, Bollinger, RSI, MACD y Momentum sobre la interfaz por cierre.
- Laboratorio por lotes con ventanas cronológicas disjuntas y reserva de 2025. Identificadores deterministas, registro de órdenes, métricas y gráficos por ventana.
- Comparación contra efectivo y dos controles Buy and Hold, con exposición completa y peso medio equivalente. Diagnóstico de muestras pequeñas, concentración, costos y régimen.
- Matriz inicial de 288 experimentos en BTC/USDT y ETH/USDT. [Informe de investigación](docs/informe-0.3.0.md)

## 0.2.0

- Descarga pública de Binance Vision Spot para BTC/USDT y ETH/USDT en 15m, 1h, 4h y 1d. Caché incremental de ZIP y checksums originales y CSV procesados con manifiesto verificable.
- Validación de timestamps en milisegundos y microsegundos, alineación, duplicados, huecos y cierres incompletos. Descarga mensual con respaldo diario y reintentos acotados.
- Comandos `data fetch`, `data update`, `data list` y `data verify`. Los TOML pueden referenciar datasets verificados y los reportes separan el retorno de la estrategia del retorno del subyacente.
- Histórico enero 2021–diciembre 2025, con tramos continuos documentados para intradía. Cuatro reconciliaciones racionales independientes y 24 corridas reproducibles de referencia.

## 0.1.0

- Carga y validación estricta de velas OHLCV en UTC.
- Simulación cronológica long spot con órdenes en la apertura siguiente, control de saldo, comisiones y slippage.
- Buy and Hold y EMA Crossover 20/50 como estrategias de referencia.
- Curvas de equity y drawdown, métricas, auditoría de órdenes y operaciones y metadatos de reproducibilidad.
- Configuración TOML, dos ejemplos sintéticos y pruebas de contabilidad, causalidad y ejecución de la CLI.
