---
name: l2-data-integrity
description: Verificá integridad del libro L2 y de sus archivos cuando se modifiquen o auditen snapshots, deltas, relojes, compresión, secuencias o replay de Quant Backtest.
---

# Integridad del libro L2

Antes de recomendar trabajo adicional, aplicá la [política de recursos](../../../docs/research-policy.md). Con los inventarios disponibles, tabulá por mes los días comunes válidos, los aún alcanzables y las categorías de calendario faltantes. Separá ensayos breves, piloto de 24 h y campaña. Solo la última puede sumar días al calendario registrado. Contrastá ritmo sostenido y ráfagas con cuota, copia, reserva y espacio por volumen. Si no es viable, conservá el estado pendiente y registrá el impedimento. No cambies fechas, reloj, cobertura ni umbrales ni inicies una captura para completar esta revisión.

Separá la evidencia de observación o publicación del proveedor, recepción local y reproducción. Un replay idéntico comprueba reconstrucción, sin acreditar la hora de difusión ni una ejecución. Si faltan pruebas de un reloj, indicalo explícitamente.

1. Identificá proveedor, contrato, sesión, perfil, original y formato. Verificá SHA-256, recuentos, extremos UTC, cadena por contrato y sesión y presencia del par de contratos cuando lo declare el manifiesto de captura. Revisá `.part`, huecos y finales de sesión contra el inventario externo. Preservá las evidencias y generá las salidas de replay fuera de los originales, Git y OneDrive.
2. Para USDⓈ-M reproducí el orden físico. El primer lote elegible debe cubrir el `lastUpdateId` mediante `U <= lastUpdateId <= u`. Después exigí `pu == u` del último lote aceptado y avance de `u`. Aplicá el lote completo antes de publicar el libro. Ante una interrupción o pérdida de enlace, abrí un tramo con un snapshot nuevo. Si dos lotes válidos comparten µs UTC, resolvé por orden físico y secuencia validada. El corte inclusivo toma el último lote completo disponible.
3. Conservá UTC de recepción, contador monotónico, tiempo del proveedor, IDs nativos y decimales originales. Validá ambos relojes y los registros de pausa, salto y deriva. El tiempo de recepción menos el del proveedor incluye desfase y tránsito. Mantené separadas la continuidad del libro, la cobertura bilateral, la calidad horaria y la continuidad de `aggTrade`. Los cortes sin evidencia suficiente conservan sus faltantes.
4. Para un cambio de almacenamiento, cotejá en orden los eventos decodificados con un filtro de referencia y compará todos los cortes técnicos. FULL conserva los mensajes de aplicación. RESEARCH conserva todas las actualizaciones L2 y retiene la primera punta nativa por segundo activo y símbolo. Documentá esta pérdida antes de usar bookTicker o medir reducciones. Una representación tabular debe conservar el ordinal físico, el lote y el orden de niveles.

Usá `research/live_store.py`, `research/live_book.py` y `research/live_features.py` para verificar el archivo USDⓈ-M. Corré `tests/test_live.py`, `tests/test_live_0190.py` y `tests/test_l2.py` para empates, huecos, reinicios, casos de archivos incompletos y cortes. El [informe 0.19.0](../../../docs/informe-0.19.0.md) documenta relojes y formatos. El [protocolo L2I-01](../../../docs/protocolo-0.17.0.md) define las condiciones para pasar del piloto a la inferencia.
