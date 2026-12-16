# Quant Backtest 0.22.0 · Open Interest Shock & Recovery

[Commit de implementación verificado en main](https://github.com/Muriciod/quant-backtest/commit/1fc5f19b17bcfdc59e8e33212d2f10b522831620) · `1fc5f19b17bcfdc59e8e33212d2f10b522831620`

**OI-01 · B, evidencia insuficiente.** El preflight encontró 747 caídas con contracción extraordinaria de OI y 330 pares comparables en 2024. Los pares corresponden a 233 grupos temporales. La potencia marginal para detectar 20 pb de exceso fue solo 18,64 % bajo dependencia. Ni siquiera esa prueba individual alcanza el 80 % exigido para el éxito conjunto.

**Se detuvo el estudio antes de calcular retornos posteriores.** El efecto mínimo común detectable al 80 % según la cota registrada fue 68,42 pb. Es una limitación del diseño. Quedan sin determinar la recuperación, su valor incremental y la rentabilidad después de costos.

![Pares por mes y activo, pérdidas de cobertura por controles y efecto mínimo detectable](oi-0.22.0.svg)

[Registro previo](protocolo-0.22.0.md) · [Presupuesto](presupuesto-0.22.0.md) · [Factibilidad](factibilidad-0.22.0.md) · [Inventario diario de OI](../results/oi-0.22.0/inventory.csv) · [Preflight](../results/oi-0.22.0/preflight.json)

## Pregunta y antecedentes

¿Se recupera más un perpetuo durante ocho horas después de una caída acompañada por una reducción extraordinaria de la cantidad abierta que después de una caída comparable sin esa reducción? El mecanismo propuesto es el agotamiento de una demanda transitoria de liquidez. También podría haber información nueva y persistente. El stock agregado de contratos no permite identificar la intención de las partes.

- [Hong y Yogo (2011, publicación en 2012)](https://www.nber.org/papers/w16712) relacionan interés abierto, demanda de cobertura y capacidad limitada para absorber riesgo. Motivan contrastar qué añade la cantidad al precio. No estiman este efecto en perpetuos cripto.
- [Cheng et al. (2021)](https://doi.org/10.1080/00036846.2021.1922597) estudian liquidaciones de posiciones de ambos lados en perpetuos de bitcoin de BitMEX. Sus datos de liquidación miden otra variable. Una reducción del OI en Binance no identifica cierres forzosos, cierres exclusivos de largos ni cambios de apalancamiento efectivo.
- [Wen et al. (2022)](https://ideas.repec.org/a/eee/ecofin/v62y2022ics1062940822000833.html) documentan tanto continuación como reversión intradía, con diferencias según saltos y liquidez. Una recuperación también podría seguir a la propia caída, de ahí el control sin contracción extrema.
- [He et al. (2022, versión inicial)](https://arxiv.org/abs/2212.06888v1) estudian el papel de la financiación en perpetuos sin vencimiento. El horizonte registrado es un ciclo nominal de financiación. Solo la hora efectiva de pago determina si corresponde un flujo.
- [Giagkiozis y Said (2023)](https://arxiv.org/abs/2310.14973) documentan discrepancias entre volumen e interés abierto en varios mercados. El cambio absoluto de cantidad se contrasta con el volumen base y se preservan las anomalías. Diferencias de reloj también pueden explicar un incumplimiento.

Se usaron antecedentes anteriores a 2025. La [referencia de campos de Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics) separa cantidad y valor. La validación de unidades histórica se basa en los propios archivos y la marca del perpetuo.

## Auditoría de independencia

El punto de partida fue `d920ba5`, limpio y sincronizado. Se revisaron AGENTS, README, ROADMAP, la [auditoría de herramientas](tooling-audit.md), los informes y registros previos. Pasaron las 496 pruebas existentes antes del desarrollo. Se publicó primero el [presupuesto d414e83](https://github.com/Muriciod/quant-backtest/commit/d414e834c1e0932d1c8114e04cd9647612f5230d) y después el [protocolo f4bbcd3](https://github.com/Muriciod/quant-backtest/commit/f4bbcd310b8bff978f3cfa2e4cd93f32efdc23bb), antes del conteo científico.

| Antecedente | Diferencia y posible solapamiento |
|---|---|
| [FRC-01](informe-0.10.0.md) y [FRC-02](informe-0.11.0.md) | El predictor principal era el funding. FRC-02 ya examinó un cambio de OI de cinco minutos en 144 observaciones de primeros días de mes de BTC y ETH frente al retorno a 8 h. OI-01 no replica esa pendiente ni busca un umbral favorable en esa submuestra. Compara dos clases de caídas horarias del mismo contrato en calendario continuo. |
| [Microestructura](informe-0.14.0.md), [OFA-01](informe-0.15.0.md) y [FPR-01](informe-0.16.0.md) | Ya se describieron cuadrantes precio–OI y cambios de OI auxiliares. OFA y FPR contrastaron presión agresora con poco desplazamiento. Aquí se exige una caída significativa y se mide el stock abierto. No se seleccionan sesiones por flujo. |
| [CML-01](informe-0.21.0.md) | Transmisión de BTC a otros activos con continuación a una hora. Aquí BTC es un destino más y el contexto de BTC sirve solo para emparejar. |
| [Presión spot](informe-0.5.0.md), [reglas técnicas](informe-0.9.0.md), [CSM](informe-0.12.0.md) y [CAR](informe-0.13.0.md) | No se reutilizan filtros de entradas y salidas, rankings, dirección inversa ni cobertura spot. |

Es una pregunta suficientemente distinta para un preflight exploratorio. La muestra de supervivientes seleccionados y los años ya estudiados impiden presentarla como confirmación. En particular, noviembre de 2023 a enero de 2024 sigue siendo un período conocido. Se separó 2023 para desarrollo de observables y calentamiento. En 2024 se fijó la evaluación exploratoria. Todo 2025 sigue reservado.

## Qué puede observarse y cuándo

La métrica de las 10:00 UTC se asigna al final del intervalo 09:00–10:00. Su etiqueta `create_time` procede del proveedor. El ZIP diario permite recuperar la fila histórica. No aporta cuatro relojes verificables.

| Instante | Interpretación en la investigación |
|---|---|
| Observación | Corte nominal de las 10:00, sin prueba de sincronía exacta del proceso interno. |
| Generación | La etiqueta no certifica el instante de finalización del cálculo. |
| Publicación | No se conserva evidencia de distribución de la métrica en vivo. La fecha del ZIP corresponde al archivo. |
| Disponibilidad efectiva | Supuesta a las 10:30 en base y a las 11:30 en sensibilidad. La primera apertura admisible pasa de 11:00 a 12:00. |

El preflight comprueba únicamente calendario, variables conocidas y disponibilidad de controles. Las demoras evalúan cobertura en la grilla horaria. Una publicación aún más tardía podría invalidar ese supuesto. Solo una medición prospectiva separada de generación, recepción y revisiones permitiría validar la latencia.

## Hallazgos y próximos pasos

1. Se verificaron 3.654 archivos diarios y 1.051.120 observaciones utilizables de cinco minutos. Los 3.552 ZIP nuevos y sus comprobantes ocuparon 43.893.196 bytes. El calendario de evaluación pasó los criterios de datos y frecuencia.
2. Solo el 55 % de los 600 eventos retenidos tuvo control. Las caídas emparejadas fueron en promedio más pronunciadas que las de sus controles en los cinco contratos. El soporte es parcial y el ajuste imperfecto.
3. El escenario con una hora adicional de retraso conserva los 330 pares con horizonte completo. La equivalencia de cobertura no demuestra que las entradas tendrían resultados equivalentes.
4. Mantener OI-01 sin promoción. Antes de considerar una réplica, justificar un calendario independiente con suficientes shocks, evidencia de los relojes de publicación y recepción y nueva planificación de potencia. No relajar los percentiles ni elegir el activo con más casos. Mantener todo 2025 cerrado.
5. CML-01 y los resultados archivados siguen intactos. L2I-01 permanece pendiente de factibilidad con sus [requisitos](protocolo-0.17.0.md) y [calendario](protocolo-0.18.0.md). No se cambiaron Windows Time, el recopilador ni los filtros de calidad. No se inició captura ni se generó estrategia operativa.

## Reproducción local

Python 3.11.8, Pandas 3.1.2 y NumPy 2.4.6. Se aprobaron 522 pruebas, incluidas las 496 originales. Una réplica en salida nueva coincidió byte por byte en los ocho archivos y en el SVG. El SHA-256 del inventario es `2981c08022196248be61d558ff9523c3b1681d9e26d3039395e458f74638c68e`.

Usar desde la raíz el entorno de la [guía técnica](../TECHNICAL_GUIDE.md), el panel horario `results/carry-0.13.0/market.csv.gz` de [0.13.0](tecnica-0.13.0.md) y los ZIP y comprobantes verificados. Se reutilizan `market-data/raw/um-0100/metrics`, `um-0110/metrics`, `micro-0140` y `~/AppData/Local/QuantBacktest/um-0150`. Los nuevos originales quedan en `~/AppData/Local/QuantBacktest/oi-0220`. Cada fila del inventario se corresponde con `https://data.binance.vision/data/futures/um/daily/metrics/{symbol}/{symbol}-metrics-{day}.zip` y su sufijo `.CHECKSUM` cuando está listada.

El clon contiene resultados, catálogos y comprobantes de procedencia. La réplica sin red necesita las cachés indicadas. Para reponer faltantes se dispone de `python -m research.oi_data_0220 --fetch`, limitado a los objetos fijados en los XML y al presupuesto. En un clon sin las muestras anteriores, recuperar primero la caché conservada. No se reescribe un original distinto. El SVG se reconstruye solo con el resumen versionado.

```powershell
python -m research.oi_data_0220
python -m research.oi_0220 results/oi-replica
python -m research.figures_0220 results/oi-replica results/oi-replica.svg
Get-ChildItem results/oi-0.22.0 -File | ForEach-Object {
    if ((Get-FileHash $_.FullName).Hash -ne (Get-FileHash "results/oi-replica/$($_.Name)").Hash) {
        throw $_.Name
    }
}
python -m pytest
```

Se reutilizan la validación horaria y la liquidez de 0.21.0, los lectores de 0.10.0 y 0.14.0 y los inicios de bloques de `quant_backtest.bootstrap`. Context7 devolvió documentación general de ventanas de Pandas porque carecía de una ficha específica para 3.1.2. Las pruebas de prefijo y la comprobación independiente de cuantiles se ejecutaron en la versión local. No se añadieron dependencias.
