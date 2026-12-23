# Evidencia de Quant Terminal 0.34.0

[Informe de entrega](../../docs/informe-0.34.0.md), [registro de ASD-07](../../docs/protocolo-asd-07.md) y [registro de CAL-034](../../docs/protocolo-cal-034.md) del 23 de diciembre de 2026 UTC. Solo se publican comprobantes técnicos y agregados del laboratorio. Los originales, diarios, copias de trabajo, archivos de distribución y exportaciones privadas quedan fuera del repositorio.

| Archivo | Qué permite comprobar | SHA-256 |
|---|---|---|
| [preflight.json](preflight.json) | Capacidad cronológica de 60 ajustes y 120 recuentos de activación sin retornos futuros. [Método](../../docs/preflight-asd-07.md) | `638ec57f2143fd78cfa5b40e142dd9d0b4f4c596b41ac94629934250540e241c` |
| [calibration.json](calibration.json) | 18 paneles sintéticos de verificación, comparaciones y recibos. [Dictamen sin certificación](../../docs/validacion-cal-034.md) | `7d6827ec8ed04fcac391b406cada369fb2def24277ecad63c9f4f59c966ea128` |
| [benchmark.json](benchmark.json) | Seis recorridos sintéticos de 520 ensayos y diagnósticos previos, incluido un recorrido interrumpido. [Medición](../../docs/qa-asd-07.md) | `4701497d4a768ba42ebd318aad933f80febeba973a2c56d626e86db868c16054` |
| [benchmark-disco.json](benchmark-disco.json) | Segundo disco interno. Mismo circuito ficticio 1–2–4 y 4–2–1 y prueba de 150 transacciones por recorrido con sincronización completa. | `71759e9b4d0d68fe961be962a204177f8b92ee47ec38eacb6d98914f8fed679b` |
| [history-qa.json](history-qa.json) | 36 casos técnicos de desarrollo ya cerrados, sus dos escenarios, ajustes y huellas. [Conciliación](../../docs/qa-asd-07.md) | `019c71fde2a03057e415184bfb80ab666ae98a52367b7d8a9454e76d0868137f` |

Los SHA-256 corresponden a los bytes publicados. Se pueden cotejar desde la raíz con `Get-ChildItem results/discovery-0.34.0/*.json | Get-FileHash -Algorithm SHA256`. La identidad económica excluye las duraciones. El orden de selección y las huellas permiten comprobar la equivalencia con uno, dos y cuatro trabajadores sobre el mismo trabajo.

Se usó `qa.lab_scale34` en un perfil de prueba del segundo disco con CPU ocupada. Cada medición cronometrada incluye arranque, búsqueda, persistencia y resumen. Las doce ejecuciones en ambos discos coinciden en decisiones y huella económica. En el HDD, 94,49, 114,62 y 118,41 ensayos por minuto con uno, dos y cuatro procesos. Dos alcanzan el 96,8 % del mejor ritmo. La recomendación conserva el menor perfil que llega al 95 % del máximo medido entre los que caben en memoria. La variación de carga entre series impide atribuir todo el cambio de ritmo al disco. Las tasas se refieren a la carga ficticia comparada.

El inventario de históricos sigue siendo el de [ASD-06](../discovery-0.33.0/coverage.json). No se repiten su evaluación ni el piloto de CAL-034. La campaña histórica de ASD-07 y la evaluación final sintética tienen inicios independientes reservados al titular en el ejecutable.
