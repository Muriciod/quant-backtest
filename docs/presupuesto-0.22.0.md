# OI-01 · Preflight de adquisición

15 de diciembre de 2026, antes de descargar métricas o contar shocks. Base d920ba5, 496 pruebas aprobadas. Se autoriza en el diseño únicamente completar los archivos diarios compactos de métricas USDⓈ-M para 2023–2024 de BTC, ETH, NEAR, AVAX y LINK. El [catálogo de 0.13.0](../results/carry-0.13.0/catalog.csv) y sus diez XML dan la cobertura esperada. Los ZIP de 0.10, 0.11, 0.14 y 0.15 son muestras de primeros días, pilotos y sesiones seleccionadas, insuficientes para normalizar por historia continua y buscar controles.

| Concepto | Días por contrato sumados | Bytes ZIP |
|---|---:|---:|
| Disponibles en catálogo | 3.654 | 44.768.986 |
| Reutilizables, tamaño y ETag verificados | 102 | 1.222.491 |
| Faltantes locales | 3.552 | 43.546.495 |

Falta NEARUSDT el 18/12/2023 en origen. No sustituirlo. Presupuesto de archivos nuevos inferior a 45 MB incluyendo comprobantes. Tope de transferencia de cuerpos de 140 MB con hasta tres intentos por objeto, ocho conexiones y reserva previa de 1 GB (44,6 GB libres). Únicamente ZIP y CHECKSUM listados por fecha. Contrastar tamaño, ETag fijado en los XML y SHA-256. Guardar fuera del repositorio y OneDrive, sin sobrescribir la caché. No descargar precios, trades, L2 ni datos de la reserva.

## Plan de trabajo

1. Validar el inventario y la caché mediante pruebas sintéticas de fecha, huellas y duplicados. Auditar grilla de cinco minutos, unidades, marcas y financiación antes del estudio.
2. Publicar protocolo de OI-01 antes del preflight científico. Separar horarios de disponibilidad, controles y potencia de la formación de etiquetas. Probar prefijos, huecos y superposición.
3. Solo si se cumplen los criterios económicos y estadísticos, evaluar retornos. En otro caso limitar gráficos e informe al preflight. Repetir en salida nueva, revisar el diff, ejecutar la suite, publicar y verificar la rama remota.
