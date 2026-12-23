# ASD-07 · Capacidad y activaciones antes del QA económico

23 de diciembre de 2026 UTC. El registro de [ASD-07](protocolo-asd-07.md) se publicó en `28543ac79ccf3789c2d2f7ed702424779deab2fe`. Se cotejaron los 2.090 originales y sus comprobantes, los 60 paneles SHA-256, las 30 series y el catálogo `61faa57559fa5ff05d71ef46392ac92a08d84feeeb6a115b804ee51c720bf63a` con `python -m qa.lab_manifest`. La parte de 2024 solo comprobó archivos, calendario e inventario. Las ausencias siguen las del [manifiesto anterior](preflight-asd-06.md).

Con `python -m qa.lab_preflight34` se usaron solo datos de 2021–23, sin etiquetas de retorno futuro, resultados económicos ni entrenamientos. Se verificó la igualdad de dos conteos. [Registro agregado de los 120 conteos y 60 capacidades](../results/discovery-0.34.0/preflight.json), SHA-256 `638ec57f2143fd78cfa5b40e142dd9d0b4f4c596b41ac94629934250540e241c`. En cada celda se muestran activaciones de ambos lados y todos los símbolos de la regla en enero–junio y julio–diciembre de 2023, sin filtrar por ocupación o riesgo.

| Modalidad | A · Persistencia | B · Residuo | C · Recuperación |
|---|---:|---:|---:|
| Day 15 min | 4.906 / 4.533 | 6.218 / 6.319 | 5.907 / 6.216 |
| Day 1 h | 1.166 / 1.136 | 1.605 / 1.604 | 1.621 / 1.590 |
| Day 4 h | 433 / 413 | 406 / 373 | 456 / 320 |
| Swing 1 h | 1.161 / 1.093 | 1.581 / 1.552 | 1.593 / 1.549 |
| Swing 4 h | 432 / 398 | 398 / 366 | 444 / 309 |
| Swing diario | 131 / 86 | 71 / 67 | 40 / 42 |

Las tres familias cumplen la condición mínima de actividad en ambos semestres. En diario esas activaciones corresponden a 105, 91 y 55 días únicos, respectivamente. La dependencia transversal es material. El control de volatilidad aislado puede dar cero cuando ambos lados coinciden, por abstención obligatoria. Cada comparación conserva su denominador, y sigue sin haber prueba de potencia conjunta.

| Frecuencia y horizonte máximo | Enero 2023 | Julio 2023 | Enero 2024 |
|---|---:|---:|---:|
| 15 min, 24 h | 4.096 | 4.096 | 4.096 |
| 1 h, 7 días | 4.096 | 4.096 | 4.096 |
| 4 h, 7 días | 4.274 | 4.336 | 4.229 |
| 1 día, 7 días | 659 | 840 | 972 |

Capacidad por activo en cada reloj, sin mirar clases ni retornos. La tercera columna de ajustes termina antes de 2024. Los 972 de la última celda corresponden al tramo anterior al hueco y a siete días de horizonte. Con tres días son 976, como en la prueba unitaria del problema detectado. Los filtros de variables incompletas, variación y clases se comprueban además al ajustar en desarrollo. Aprobación de calendario y cobertura para A/B, condicionada a la verificación sintética de integración antes de cualquier QA económico.
