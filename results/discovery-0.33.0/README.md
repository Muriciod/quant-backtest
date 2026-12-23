# Qué se verificó en Quant Terminal 0.33.0

La primaria ASD-06 se cerró el 23 de diciembre de 2026 con cero candidatas exteriores. Los documentos distinguen la verificación de la entrega inicial y la auditoría posterior del resultado histórico.

| Evidencia | Alcance | Resultado |
|---|---|---|
| [Reconciliación CAL-032](../../docs/auditoria-cal-032.md) | Solo el diario y el paquete anteriores. 2.017 pares. | Desfavorable. La versión anterior no recuperó ninguna de 200 interacciones. |
| [Calibración CAL-033](calibration.json) | Una ronda sintética registrada, 18 mercados, 2.430 ensayos. Comparador anterior, pares y referencia humana. | 3 de 5 mecanismos fuertes frente a 2 de 5 del comparador. Cero falsos en cinco nulas. [Precisión insuficiente](../../docs/validacion-cal-033.md). |
| [Inventario ASD-06](coverage.json) | Cinco perpetuos, cuatro años y seis intervalos. 60 paneles anuales y 30 series, todas parciales. | [Habilitación técnica](../../docs/preflight-asd-06.md) con cortes en los huecos. Sin señales ni etiquetas en el inventario. |
| [Pruebas de integración](../../docs/qa-asd-06.md) | Ocho configuraciones repetidas para verificar correcciones y una reproducción individual. 33 cargos históricos de los 100 autorizados para QA. | Ocho pérdidas netas en 2023 en ambos escenarios. Los mismos ensayos repetidos no aumentan la muestra. |
| [Auditoría de la primaria](../../docs/auditoria-asd-06.md) | Diario y exportación entregados por el titular. 10.660 cargos históricos. | Cierre desfavorable. 97 elegibles interiores, tres exteriores congelados y cero candidatas. |

Se registraron [ASD-06](../../docs/protocolo-asd-06.md) y [CAL-033](../../docs/protocolo-cal-033.md) en `eedd650`. Después se publicaron el lanzador y la comparación en `8ec14bf`, y el inventario y la ronda cerrada en `c19bdc2`. La aplicación solo puede repetir los ejemplos ficticios de desarrollo de CAL-033. El brazo de Codex no se midió. La [integración](../../docs/codex-cli-033.md) quedó restringida por aislamiento y gasto.

## Comprobación de los archivos públicos

| Archivo | SHA-256 de los bytes distribuidos |
|---|---|
| `coverage.json` | `dc8c94fa80bcfe7efae91e81063aae9060efbcc68c9f92199d72e7dee099ded2` |
| `calibration.json` | `29b1ca6c131db3473a33830e35a169b34e51d04242a86971d5c70b71e2975c90` |
| `docs/protocolo-asd-06.md` | `a9e6e0268bb84b24f06457e988d2866cfd377bc1deb3d07638e97bef27531888` |
| `docs/protocolo-cal-033.md` | `26e796d037dff44f84487f4e33e7beef4d4d7088ae86134091e7c2cba4887cdf` |

La huella de cada archivo incluye su formato. La huella interna de la calibración corresponde al contenido canónico de los casos. La verificación de [los originales locales](../../qa/lab_manifest.py) usa archivos externos y no necesita red. La [guía de uso](../../docs/guia-asd-06.md) explica el inicio manual y cómo elegir el ZIP compacto. Los datos de mercado, las operaciones, los diarios de QA, el ejecutable y los informes de usuarios se conservan fuera de esta publicación.
