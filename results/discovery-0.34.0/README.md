# Evidencia de Quant Terminal 0.34.0

[Registro de ASD-07](../../docs/protocolo-asd-07.md) y [registro de CAL-034](../../docs/protocolo-cal-034.md) del 23 de diciembre de 2026 UTC. Solo se publican comprobantes técnicos y agregados del laboratorio. Los originales, diarios, copias de trabajo, archivos de distribución y exportaciones privadas quedan fuera del repositorio.

| Archivo | Qué permite comprobar | SHA-256 |
|---|---|---|
| [preflight.json](preflight.json) | Capacidad cronológica de 60 ajustes y 120 recuentos de activación sin retornos futuros. [Método](../../docs/preflight-asd-07.md) | `638ec57f2143fd78cfa5b40e142dd9d0b4f4c596b41ac94629934250540e241c` |
| [calibration.json](calibration.json) | 18 paneles sintéticos de verificación, comparaciones y recibos. [Dictamen sin certificación](../../docs/validacion-cal-034.md) | `7d6827ec8ed04fcac391b406cada369fb2def24277ecad63c9f4f59c966ea128` |
| [benchmark.json](benchmark.json) | Seis recorridos sintéticos de 520 ensayos y diagnósticos previos, incluido un recorrido interrumpido. [Medición](../../docs/qa-asd-07.md) | `4701497d4a768ba42ebd318aad933f80febeba973a2c56d626e86db868c16054` |
| [history-qa.json](history-qa.json) | 36 casos técnicos de desarrollo ya cerrados, sus dos escenarios, ajustes y huellas. [Conciliación](../../docs/qa-asd-07.md) | `019c71fde2a03057e415184bfb80ab666ae98a52367b7d8a9454e76d0868137f` |

Los SHA-256 corresponden a los bytes publicados. Se pueden cotejar desde la raíz con `Get-ChildItem results/discovery-0.34.0/*.json | Get-FileHash -Algorithm SHA256`. La identidad económica excluye las duraciones. El orden de selección y las huellas permiten comprobar la equivalencia con uno, dos y cuatro trabajadores sobre el mismo trabajo.

El inventario de históricos sigue siendo el de [ASD-06](../discovery-0.33.0/coverage.json). No se repiten su evaluación ni el piloto de CAL-034. La campaña histórica de ASD-07 y la evaluación final sintética tienen inicios independientes reservados al titular en el ejecutable.
