# ASD-06 · Inventario de habilitación

23 de diciembre de 2026 UTC. El [registro](protocolo-asd-06.md) se publicó en `eedd650` antes de la adquisición y los cálculos. La [cobertura](../results/discovery-0.33.0/coverage.json) no contiene resultados económicos. Huella SHA-256 `dc8c94fa80bcfe7efae91e81063aae9060efbcc68c9f92199d72e7dee099ded2`.

Se inspeccionaron los archivos de ASD-02 a ASD-05 y el archivo local de perpetuos y carry. Los nombres de contado, archivos mixtos, operaciones, OI y L2 quedaron fuera. De 1.920 objetos mensuales se reutilizaron 620 ZIP con comprobante y se obtuvieron los otros 1.300 del [archivo público de Binance](https://github.com/binance/binance-public-data). Cota mensual previa de 4.291.903.488 bytes, libres 48.487.010.304. Los 170 respaldos diarios permitieron recuperar 70.152 filas tras cotejar coincidencias. Se cargaron 770.725.043 bytes de descarga al presupuesto acumulado de 20 GiB. El almacenamiento adicional de originales y registro ocupa unos 830 MB y los 60 paneles derivados anuales 638.742.554 bytes. Conservar ambos en la carpeta personal QuantBacktest/ASD-06. La aplicación comprueba los paneles por SHA-256. El catálogo privado de originales tiene huella canónica `61faa57559fa5ff05d71ef46392ac92a08d84feeeb6a115b804ee51c720bf63a`.

| Contrato | 1 min | 5 min | 15 min | 1 h | 4 h | 1 día |
|---|---:|---:|---:|---:|---:|---:|
| BTCUSDT |2|5|1|1|1|1|
| ETHUSDT |13|6|1|1|1|1|
| NEARUSDT |2|5|1|1|1|1|
| AVAXUSDT |7|5|1|1|1|1|
| LINKUSDT |8|5|1|1|1|1|

La tabla cuenta **ausencias** respecto del calendario UTC de 1.461 días por activo. Los tres últimos relojes se derivan de 15 min y no añaden observaciones independientes. En 1, 5 y 15 min quedaron 70 aperturas sin par verificable de operación y marca. El 12 de julio de 2022 a las 13:15 UTC continúa faltando la marca ETH de 5 min. A las 03:45 del 10 de noviembre de 2023 hay una ausencia común de marca de 15 min. Se excluyen grupos incompletos y se aplica purga, reinicio y calentamiento por segmento, también al comparar activos. Las 30 series son parciales. No hay interpolación.

Se validaron apertura y cierre en milisegundos, UTC, orden estricto, OHLC, cantidad en base, nominal USDT, agresión compradora y número de operaciones. El índice horario suma 175.320 registros de referencia, excluidos del predictor. Los 21.915 pagos corresponden a intervalos de ocho horas. Se conserva el instante individual. El archivo mensual de tasas no trae la marca explícita del pago, por lo que se usa la apertura de marca de su intervalo, incluso ante pequeños desfases. No se reconstruyen ejecuciones de órdenes límite ni prioridad intravela. Tampoco hay reglas históricas completas de ticks, tamaños, niveles de mantenimiento o comisiones del titular. Se aplican las hipótesis registradas de margen y costos. El universo por disponibilidad introduce sesgo de supervivencia.

Verificación sin red con `python -m qa.lab_manifest` y el entorno del proyecto. El inventario comprueba 2024 solo técnicamente. Ninguna simulación de QA usa el exterior histórico. Habilitación exclusivamente exploratoria.
