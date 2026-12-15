# Plan de implementación 0.2.0

Las 55 pruebas de 0.1.0 pasan. El cargador, el motor y los reportes se auditaron antes de editar. La integración se hará antes del cargador y preservará la secuencia de eventos y la contabilidad del motor.

1. **Adquisición.** Crear un cliente de Binance Vision para ZIP mensuales y diarios, con reintentos limitados y caché de originales junto a su `.CHECKSUM`. Usar la unidad documentada según la fecha del archivo. Simular fallas de red y corrupción en las pruebas.
2. **Datasets.** Publicar versiones locales por activo, intervalo y rango UTC `[inicio, fin)`. Validar esquema, cierre, alineación, continuidad y duplicados antes de publicar. Registrar orígenes y hashes; reconstruir desde los originales al verificar. Permitir extender una versión sin volver a descargar sus archivos.
3. **Terminal.** Agregar `data fetch`, `data update`, `data list` y `data verify`. Los TOML podrán referenciar un dataset por su directorio. Conservar la invocación y las pruebas existentes.
4. **Validación.** Obtener los ocho históricos solicitados. Reconciliar ventanas breves mediante un cálculo con aritmética independiente. Correr la matriz de 24 backtests previstos (dos activos, dos intervalos, dos estrategias y tres escenarios de costos). Limitar el análisis de estrategias a 2021–2024, con 2025 reservado. Publicar rendimiento del activo como referencia separada, incidencias, resultados y pasos reproducibles.

Fuente principal y especificación del formato. [Binance Public Data](https://github.com/binance/binance-public-data#spot)
