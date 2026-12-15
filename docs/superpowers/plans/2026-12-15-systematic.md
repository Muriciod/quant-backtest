# Systematic Trading Lab 0.7.0 Implementation Plan

**Objetivo** · Evaluar tres reglas intradía long spot en dos hitos según el pedido de 0.7.0.
**Arquitectura** · Extender run_backtest con una entrada protegida opcional. Consumir marcos completos y reproducir la investigación con recortes auditados.
**Tecnología** · Python 3.11, Decimal, NumPy, Pandas y SVG.
**Restricciones** · Sin datos de 2025, sin empalmes, cambios a archivos históricos, optimización ni ejecución real.

## A · Revisión técnica

- [x] En tests/test_protection.py comprobar primero stop y objetivo en una vela, gaps en ambas direcciones, vencimiento y presupuesto con costos. Implementar Protection en sizing.py, órdenes y R en portfolio.py y resolución de eventos en engine.py.
- [x] En tests/test_context.py probar límites UTC, prefijos invariables, pivote tardío y ponderación. Implementar frames(market) en context.py.
- [x] Ejecutar python -m pytest. Exigir saldo reconciliado y sin adelanto temporal antes de B.

## B · Investigación

- [x] Congelar protocolo con reglas y costos. Probar entradas y abstenciones en tests/test_systematic.py antes de implementar setups.py.
- [x] Probar métricas y gráficos con operaciones conocidas. Ejecutar research/study_070.py en dos directorios nuevos y comparar archivos. Verificar señales, costos y límites.
- [x] Publicar resultados y requisitos de datos en docs, actualizar versión, README, ROADMAP y CHANGELOG. Repetir python -m pytest.

## Puntos de revisión

Rechazar apertura invalidada, distinguir gap de doble toque, conservar efectivo no negativo, evitar arrastrar cruces entre días y controlar la última salida antes del corte.
