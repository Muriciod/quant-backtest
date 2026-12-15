# Presupuesto de almacenamiento · 0.20.0

BTCUSDT y ETHUSDT, Binance USDⓈ-M, RESEARCH. GiB binarios. Se proyectan dos observaciones breves y la tasa operativa de 0.19.0, de 80.000 bytes/s. La tasa operativa es una hipótesis de presupuesto. La cuota y la reserva son controles de escritura.

| Ventana | Minuto 0.20.0 tras sincronizar | Referencia de 90 s 0.19.0 | Base a 80.000 B/s | Por volumen con margen | Primario + copia |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 h | 1,86 | 1,76 | 6,44 | 11,72 | 23,45 |
| 7 días | 13,01 | 12,29 | 45,06 | 58,07 | 116,15 |
| 30 días | 55,76 | 52,66 | 193,12 | 235,74 | 471,49 |
| 90 días | 167,28 | 157,99 | 579,36 | 699,23 | 1.398,46 |
| 181 días | 336,43 | 317,73 | 1.165,15 | 1.402,18 | 2.804,36 |

El dimensionamiento de campaña aplica 20 % adicional sobre la base por volumen para derivados, variabilidad y operaciones de copia, más 4 GiB libres por volumen. Considera una copia independiente de los originales y manifiestos, verificada por SHA-256. Conviene conservar el inventario externo junto a la copia y comprobar periódicamente la restauración. La proyección de 90 días es un escenario de capacidad. El calendario de adquisición abarca los 181 días completos y conserva días ausentes. [Referencia de 0.19.0](informe-0.19.0.md#recursos).

El piloto autorizado por separado tiene cuota fija de 8 GiB y reserva fija de 4 GiB en el volumen de captura. El presupuesto de arranque es 6,44 GiB dentro de la cuota y exige 10,44 GiB libres en un destino vacío. El preflight final midió 45.174.468.608 bytes libres en C: (42,07 GiB) y cero usados en el destino. H: tenía 177.308.368.896 bytes libres (165,13 GiB). La prueba de escritura, cierre y hashes se completó en C: fuera de Git y OneDrive. La consulta administrativa de cuotas NTFS no estaba disponible en la sesión sin elevación. La cuota de aplicación y el espacio libre accesible al proceso se comprobaron directamente.

**Decisión.** Hay capacidad para un piloto de 24 h. La capacidad observada de los volúmenes es insuficiente para la campaña de 181 días incluso al ritmo extrapolado del minuto breve. El escenario prudente requiere aproximadamente 1,37 TiB libres para originales y espacio operativo, y otro volumen de capacidad comparable para la copia. Hace falta medir al menos el piloto diario, comprobar variabilidad y continuidad posterior y dimensionar almacenamiento y copias antes de tomar una decisión de inicio.
