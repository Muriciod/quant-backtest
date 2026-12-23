# CAL-032 · Auditoría nocturna del 23 de diciembre de 2026

**Dictamen desfavorable confirmado.** Se verificaron los 75.637 eventos encadenados del diario local de 209.186.816 bytes, incluidos los contenidos comprimidos, los sellos previos y la decisión reconstruida. Se cotejaron la huella del paquete, el inventario de miembros, CRC, SHA-256, la decisión JSON y cada fila de pares.csv con los recibos. No se volvió a generar ningún panel de la reserva.

- Resultado `3b3a3ab8c840f66b3f6e62c1d8c3aef95e48a95f12464d64690dd9e994d449d6`.
- SHA-256 del resumen `c3f6b5826c506decaa09aa5cca2d93549bc49638d180be67dd54d1652d1f0184`.
- Se registraron 2.017 pares, 4.034 campañas, 444.372 intentos, 10.865,32 s activos, 18.157,34 s CPU y 1.546,55 MiB de pico. Los diagnósticos y la escalera de escala no se suman a los cinco estratos positivos ni a los cinco nulos reducidos.

| Mecanismo | Éxito exacto 0.31 | Éxito exacto 0.32 | Candidatura 0.32 | Regla causal viable | Inserción exitosa 0.32 |
|---|---:|---:|---:|---:|---:|
| Long |186|110|200|200|110|
| Short |182|151|200|200|151|
| Ambos |0|200|200|200|200|
| Localizado |0|157|157|200|200|
| Interacción |0|0|10|200|200|

Cada celda cuenta campañas sobre 200. La media balanceada de 0.32 fue 61,8 % exacto y 76,7 % económico. Hubo cero falsas candidaturas en 1.000 nulas reducidas por motor. Ninguna de estas cifras mide beneficios reales ni garantiza la tasa de error a escala completa.

En 600 cortes de interacción la falta de propuesta explica 600 pérdidas de mecanismo. La regla insertada tuvo éxito en las 200 campañas. Los doce lugares iniciales y ocho posteriores concentraron confirmaciones en el mejor padre activo. Una pareja informativa puede quedar fuera si el componente solo no destaca. En localizado faltó propuesta en 129 de 600 cortes. En Long y Short la regla perdió por ranking en 137 y 60 cortes aun cuando otra decisión fue económicamente apta. La detección exacta exige tres elecciones correctas y decisión conjunta. No se recalibra ese criterio. [CAL-033](protocolo-cal-033.md) contrasta cobertura inicial de pares con la misma evaluación, y [ASD-06](protocolo-asd-06.md) se habilita únicamente por autorización exploratoria expresa.
