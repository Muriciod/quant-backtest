# ASD-03 · Evidencia de 0.29.0

**Estado histórico al publicar el software** · Primaria pendiente del titular. Réplica pendiente. Ninguna elección, pérdida, ganancia, candidatura ni permanencia en efectivo medida en ASD-03 histórica. Se verificaron los originales sin crear etiquetas o retornos. La fase C permanece cerrada.

| Registro | Alcance |
|---|---|
| [Protocolo](../../docs/protocolo-asd-03.md) y [receta](../../quant_terminal/discovery/adaptive/recipe.json) | [Publicación previa](https://github.com/Muriciod/quant-backtest/commit/904f348797bddf26bc9f17c79f080faabae65c44). Cinco contratos, 5.600 configuraciones, 240 por corte, límites, réplica y decisión. |
| [Interiores de ASD-02](asd02-interiors.json) | Recuento de datos existentes. Solo los interiores de la primaria archivada y sus 48 huellas. |
| [Diagnóstico](diagnostic.json) y [calibración](calibration.json) | [Dictamen publicado](https://github.com/Muriciod/quant-backtest/commit/7a5360e303b9247816e7a7ae462aa4b85309a0dd). Una prueba corta y 18 campañas completas con precios inventados. [Interpretación e incertidumbre](../../docs/validacion-asd-03.md). |
| [Manifiesto](manifest.json), [cobertura](coverage.csv), [preflight](preflight.json) y [habilitación](eligibility.json) | [Publicación de elegibilidad](https://github.com/Muriciod/quant-backtest/commit/851c81a242f88af174c37cc30212005ecdcbdebb). Cobertura 1 h y 4 h. Las 360 identidades remiten al [manifiesto de procedencia](../discovery-0.28.0/manifest.json). [Limitación de financiación](../../docs/preflight-asd-03.md). |
| [Prueba del ejecutable](benchmark.json) | Ejercicio sintético de tamaño histórico con señal conocida. Misma semilla en tres compilaciones, fuera de la muestra de calibración. Sin originales ni diarios privados. |

En la prueba del ejecutable, `config.source` identifica precios ficticios. `operations` cuenta cierres interiores base. `counts.controls` son cuatro simulaciones por cada una de las doce ventanas. El efectivo se representa analíticamente. `cuts` usa cuentas independientes de 10.000 USDT, `drawdown` es una fracción y `max_exposure` es nominal bruto dividido por equity. Las duraciones y CPU están en segundos, el pico de memoria en MiB y los tamaños en bytes. Las marcas de las etapas proceden de los muestreos del coordinador, con el costo de arranque y cierre separado. Los totales del diario y de la exportación pueden cambiar con la cantidad de escrituras. No forman parte de la huella económica.

`zip_sha256` identifica el paquete del primer ensayo. `repetition.zip_sha256` identifica la segunda compilación usada desde `dist`. `distribution.zip_sha256` corresponde al paquete entregado después de la revisión. `distribution.audit` contiene la conciliación independiente de esa exportación, cuyo índice `SHA256SUMS` y cadena `export_chain` también se comprobaron sin el diario. `audit` documenta la conciliación de la exportación privada de la primera ejecución. Las huellas de resultados son independientes del empaquetado.

[Informe de entrega](../../docs/informe-0.29.0.md) · [Pruebas de Windows](../../docs/validacion-tecnica-0.29.0.md) · [Uso nocturno](../../docs/guia-investigacion-nocturna.md)

El EXE no sube archivos. Los resultados de una sesión iniciada por el titular permanecen en el equipo. Para una revisión usá el resumen revisado con versión, semilla y huella, conservando el ZIP detallado y SQLite en privado.
