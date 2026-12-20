# Alpha Discovery V2 · Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar una primaria ASD-04 congelada y recuperable que el titular inicia desde Windows.

**Architecture:** El paquete `quant_terminal/discovery/alpha` se apoya en el panel, cuenta y auditoría de futuros, el diario SQLite y el supervisor de procesos. Una barrera separa todas las elecciones interiores de la lectura de exteriores.

**Tech Stack:** Python 3.11, NumPy, scikit-learn, Decimal, SQLite, pywebview, WebView2 y PyInstaller del proyecto.

**Spec:** Quant Terminal 0.30.0 Alpha Discovery V2, encargo del titular del 20 de diciembre, registro en [ASD-04](../../protocolo-asd-04.md).

## Global Constraints

- Solo A/B. Cinco contratos USD-M, calendario de desarrollo 2021–2022 conocido, sin otros estudios ni conexión. Fase C cerrada.
- Durante desarrollo únicamente sintéticos y comprobación técnica de los originales sin retornos nuevos. Preservar diarios, protocolos y distribuciones.

## Review Focus

- La referencia negativa puede cambiar el umbral en V1. Probar rechazo absoluto en V2.
- Los cuatro procesos pueden devolver en otro orden. Comparar réplica por clave.
- Un corte durante un despacho deja el cargo vivo. Reconstruir el prefijo y ejercitar el límite.
- Un ZIP duplicado puede agotar la reserva. Verificar presupuesto e índice antes de ofrecerlo.
- Una ventana reabierta puede iniciar dos primarias. Probar reserva exclusiva y bloqueo de reintento.

## Secuencia

- [ ] **Registro y auditoría.** Contrastar diarios y exportación con fórmula, sin reejecutar. Publicar y verificar en main las restricciones y la receta de calibración antes del diagnóstico.
- [ ] **Método.** En `alpha/search.py` probar `propose`, `internal`, `select`, `external` y `decision` con mutaciones, pérdidas y señales inventadas. Correr `tests/test_alpha_search.py` y documentar el método.
- [ ] **Presupuesto y ejecución.** Probar cuotas, campaña interrumpida y cierre previo a exteriores en `tests/test_alpha_runtime.py`. Implementar `alpha/{contract,campaign,runner,runtime}.py`, probar distribución de cargas, verificación, réplicas y exportación. Registrar y publicar la receta dimensionada.
- [ ] **Calibración.** En `alpha/calibration.py` y `qa/alpha_calibration.py` contrastar semillas emparejadas V1/V2. Publicar dictamen y evidencia. Verificar el inventario sin etiquetas antes de habilitar el inicio manual.
- [ ] **Escritorio.** Conectar `Alpha.request`, informe y guía a Discovery Lab, probar con perfiles temporales. Compilar con `python -m quant_terminal.build --dist` en una carpeta nueva, contrastar SHA-256, abrir también la portable extraída y comprobar pausa, cierre, historial y ZIP.
- [ ] **Entrega.** Completar documentación y las tres rondas, correr `python -m pytest`, revisar diff, publicar y verificar main, registrar hash de versión y abrir el EXE sin despachar investigación.
