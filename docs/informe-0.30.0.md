# Quant Terminal 0.30.0 · Alpha Discovery V2

[Implementación verificada en `main`](https://github.com/Muriciod/quant-backtest/commit/67e01fa99aa1057e704b090e257d7beb9cb31bd1) · `67e01fa99aa1057e704b090e257d7beb9cb31bd1` · 1.338 pruebas aprobadas, 61 más que la base.

**Entrega del 20 de diciembre de 2026 UTC.** La primaria histórica ASD-04 queda pendiente del clic del titular. Las comprobaciones con datos reales se limitaron a integridad, calendario y cobertura. No hay un retorno, estrategia ganadora ni decisión económica de ASD-04 que comunicar.

## Preparar la investigación

Abrí `dist\QuantTerminal\QuantTerminal.exe` con su carpeta completa. En **Discovery Lab → Alpha Discovery V2**, seleccioná **Investigación histórica exploratoria ASD-04 → Deep Research nocturno · 8 h**. Con `--alpha` el ejecutable abre directamente ese plan. Revisá los 360 registros, espacio y objetivo. **Iniciar Deep Research** consume la primaria tras verificar otra vez el contrato. Dejá la PC encendida y sin suspensión. Para interrumpir temporalmente usá **Pausar**. **Detener** es definitivo.

En **Historial V2** podés retomar un diario o abrir el informe. **Exportar ZIP de informe para compartir** reúne resultados y resúmenes. **Exportar archivo completo auditable** añade el registro depurado de identificadores de proceso y el detalle conservado. Se guardan localmente en `%LOCALAPPDATA%\QuantTerminal\discovery\alpha`. No se envía nada. La [guía](alpha-discovery-v2-user-guide.md) explica los perfiles, la recuperación, las pestañas y la réplica.

## Qué cambia

La [auditoría de ASD-03](auditoria-asd-03.md) reconcilió el diario y el ZIP originales. De 720 interiores hubo 685 reglas distintas, 543 historiales de actividad, 179 podas y 229 elegibles. Solo 46 fueron positivas en las tres ventanas tanto en base como en adverso. Al retirar únicamente el sumando medio de la referencia, 161 de las 229 ya no superaban cero. Al retirarla también de la dispersión fueron 150. El efecto provenía de la fórmula publicada. Los 591 cierres exteriores sumaron −602,57 USDT entre cuentas reiniciadas. La decisión de cero candidaturas se conserva sin reabrir descartes.

**V2 exige rentabilidad absoluta.** Tras los vetos se ordena por la menor media neta base o adversa, menos 0,25 veces la peor caída, 0,50 veces la dispersión base y 0,10 por unidad de complejidad. En la [prueba de regresión](../tests/test_alpha_search.py), con medias de −10 pb, caída de 10 pb, dispersión cero y complejidad 5, una referencia de −2.000 pb deja el puntaje en −13 pb y la regla queda fuera. Con +100 pb se obtienen +97 pb aunque la referencia cambie de signo. También se rechaza una media base positiva con media adversa negativa. El efectivo es admisible.

Se investigan cinco mecanismos en BTC, ETH, NEAR, AVAX y LINK, perpetuos lineales contra USDT de 2021–2022. Se comparan continuación, reversión, expansión tras compresión, interacción de precio, volumen y marca, y especialistas de contexto. Se usan velas completas de 1 h y 4 h, horizontes de 2/4/8 h y 12/24 h respectivamente, largos, cortos y abstenciones. Hay reglas directas, Ridge y árboles de boosting clásico o por histogramas. Los filtros contemplan tendencia, rango, volatilidad, actividad y mercado común. Efectivo, dirección horaria, pasiva y versiones sin filtro o con mecanismo elemental son controles. La financiación se carga aparte de los 7 pb base o 14 pb adversos por lado. El [método](alpha-methods.md) detalla señales, costos, reloj, purga, límites y diagnósticos.

## Presupuesto y evidencia

| Perfil con cuatro trabajadores | Objetivo de ensayos | Proyección prudente acotada al objetivo | Tiempo activo / CPU | Cuota y reserva libre |
|---|---:|---:|---|---|
| Prueba ficticia | 60 | 60 | 15 / 45 min | 1 + 8 GiB |
| Equilibrado ficticio | 25.200 | 25.200 | 2 / 6 h | 2 + 8 GiB |
| Nocturno | 108.000 | 99.561 | 8 / 24 h | 4 + 8 GiB |
| Intensivo con confirmación aparte | 119.700 | 119.700 | 24 / 72 h | 4 + 8 GiB |

La receta dispone de 50.400 reglas posibles por corte y 70 estratos. Con cuatro trabajadores, N8 planifica 4.000 ensayos iniciales y 40 lotes de 800 por corte. Tras la primera cobertura, cada ciclo de diez propuestas dedica cinco a estratos de guías diversas, tres a cobertura y dos a exploración sistemática. Cada evaluación cuenta por regla y corte. Los topes conjuntos de 240.000 propuestas y 120.000 intentos incluyen un máximo de 80.000 y 40.000 respectivamente por corte. Una poda o un reintento consume presupuesto. Reglas diferentes pueden producir las mismas operaciones. Los recuentos no equivalen a observaciones independientes.

La [medición con precios inventados](../results/discovery-0.30.0/benchmark.json) completó 720 ensayos en 165,672 s activos y 446,984 s CPU. La estimación prudente para N8 está **8.439 por debajo del objetivo**. El rendimiento puede variar con los datos, podas, cachés y otras cargas. En N8 se protege una hora para exteriores, auditoría y cierre. Solo después de las evaluaciones obligatorias se puede aprovechar tiempo libre con escenarios ficticios predeterminados. Se termina al completar la agenda o por límites de tiempo, CPU, RAM, cuota, integridad o falla técnica. Si faltan pasos obligatorios, no hay veredicto. I24 comparte la única primaria con N8 y no la amplía después de iniciarla.

El [diagnóstico registrado](../results/discovery-0.30.0/calibration.md) ensayó 18 trayectorias ficticias y 1.080 pares regla–corte. Hubo 0 candidaturas en 10 nulas, 4 de 4 en señales fuertes generalizadas, 0 de 2 localizadas y 0 de 2 con degradación. Con dos repeticiones por escenario, observar cero aún admite hasta 77,64 % en el límite unilateral exacto del 95 %. **Calibración profunda pendiente.** La [validación](alpha-discovery-v2-validation.md) distingue tiempos medidos, presupuestos simulados, controles reales y limitaciones.

## Decisión científica y trazabilidad

Se congelan las tres elecciones interiores antes de medir los exteriores de enero–abril, mayo–agosto y septiembre–diciembre de 2022. Cada cuenta parte de 10.000 USDT ficticios. Para conservar el procedimiento como candidato exploratorio se requieren tres exteriores íntegros, neto base positivo en cada uno, media adversa positiva, 12 cierres y seis días por corte, integridad temporal y contable, caída inferior al 8 %, exposición máxima de 1× y concentración admisible. Las tres mayores ganancias y el mejor día tienen sendos límites del 60 % de las ganancias positivas. Las bandas por bloques son descriptivas.

Las fechas se reutilizaron y el universo contiene supervivientes conocidos. Se necesitarían decisión y código congelados, muestra independiente, calibración suficiente, nuevo protocolo y permiso explícito para confirmar. C, mercados vivos, cuentas, paper trading y fondeo real siguen cerrados. Scalping permanece en factibilidad. Se preservan 2025, OI-01, L2I-01 y los protocolos anteriores. Los hitos del [ROADMAP](../ROADMAP.md) son condicionales.

- [Registro inicial y auditoría](https://github.com/Muriciod/quant-backtest/commit/6dc8a7d58e06f225af950ac23f30e7c5e9c1a0b6).
- [Protocolo dimensionado, receta y dictamen sintético](https://github.com/Muriciod/quant-backtest/commit/91408057d6ca290b07afb0dd715df80da8f9b965).
- [Inventario habilitado sin etiquetas](https://github.com/Muriciod/quant-backtest/commit/96199963d0a096624936ff8529fb3e41447588dc) y [evidencia pública](../results/discovery-0.30.0/README.md).
- [Protocolo ASD-04](protocolo-asd-04.md) y [receta de máquina](../quant_terminal/discovery/alpha/recipe.json).

## Distribución local

Windows x64, .NET Framework 4.6.2 o posterior y WebView2 Runtime. Compilación sin firma Authenticode. La [guía técnica](quant-terminal-build.md) describe la construcción. Se conservan las versiones 0.25.0 a 0.29.0 y los diarios previos. La 0.29.0 sigue en `dist\QuantTerminal-0.29.0`. La nueva carpeta contiene 1.045 archivos y 169.170.483 bytes.

`dist\QuantTerminal-0.30.0-windows-x64.zip` ocupa 72.944.793 bytes. SHA-256 verificado contra su archivo adjunto y contenido cotejado con la carpeta.

```text
55b9f9a1f84db5404c32efcbd693090088ce706004a998f8f892968dd1e337c6
```
