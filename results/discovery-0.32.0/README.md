# Quant Terminal 0.32.0 · Evidencia CAL-032

**Desfavorable.** El objetivo fue medir recuperación causal en sintéticos. Se cerraron 354 pares. No se reabrieron precios reales, decisiones ni reservas. [Auditoría histórica](../../docs/auditoria-asd-05.md) · [desarrollo y fallos](../../docs/diagnostico-cal-032.md) · [registro previo](../../docs/protocolo-cal-032.md) · [veredicto y límites](../../docs/validacion-cal-032.md).

- [audit.json](audit.json) contiene la conciliación de los 203 cierres y las cohortes guardadas de ASD-05. La huella de su resultado termina en `cc6919`.
- [development.json](development.json) conserva los ejercicios de desarrollo, cambios por separado, panel espejo, tiempos y verificación. No suma a la reserva.
- [pilot.json](pilot.json) registra la decisión, los 354 recibos en orden, consumos, conteos de etapas, hashes y versiones. SHA-256 `07646c6e8d4dfbd5c6a548c82342c84d9235303b0ceab64b0d499863b631791a`.
- [examples.json](examples.json) contiene resultados y trazas del primer par de cada escenario. SHA-256 `734300856170d74948f3558b61ad3b713a4ecd18901287eb8cff133a195c1f19`. No incluye originales de mercado, series de precios ni bases de usuario.

`python -m pytest -q tests/test_cal_publication.py` verifica identidad, decisiones, recibos y ejemplos sin abrir reservas. La huella científica del piloto se obtiene aplicando `digest` de Discovery Lab al objeto que asocia `p` seguido del índice decimal de cada par a su SHA-256 de resultado. Para verificar cada ejemplo, aplicar la misma serialización canónica al objeto del índice y comparar con `sha` en el recibo. El ZIP completo queda disponible localmente para quien conserva el diario original.
