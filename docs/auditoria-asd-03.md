# Auditoría de la primaria privada ASD-03

**20 de diciembre de 2026 UTC.** La campaña de 0.29.0 iniciada por el titular terminó con **cero candidaturas**. El informe de entrega de esa versión describe correctamente el estado anterior a ese inicio. Esta auditoría del registro terminado se limita a recuentos, contabilidad y descomposición aritmética de métricas existentes. No se ajustaron modelos ni se recalcularon operaciones o exteriores.

## Evidencia verificada

La referencia de código es [dddeec6](https://github.com/Muriciod/quant-backtest/tree/dddeec6b376872c78ec7c0133d9d06352a4e4003), con [protocolo](protocolo-asd-03.md) publicado en `904f348797bddf26bc9f17c79f080faabae65c44`. La [receta](../quant_terminal/discovery/adaptive/recipe.json) local coincide con el manifiesto privado. El diario histórico de semilla 2903 y su exportación siguen fuera de Git. La tabla permite identificar los originales sin revelar rutas.

| Objeto | Bytes | SHA-256 |
|---|---:|---|
| SQLite | 192.196.608 | `d53bc46ebd4d14c61b824789c31f93e4e23c37b3298a0c1a3050e6cf47a8e7e0` |
| ZIP | 166.040.073 | `4dab54f7cc9a922c0ee30555dbbf161de6f4bb283025cff9085bb26abb77f147` |
| Receta | 4.585 | `95130b62c42582fd52d85920eacdd96ff1daeaaade9e4dd0177b34861751ac1d` |
| Resultado, según `report.json` y `audit.json` | — | `66b75e7e6227c1ee698876be3d163c74c849137286b275b927838bd0deff9b1d` |

Comprobación independiente en lectura inmutable de SQLite, sin extraer ni ejecutar el ZIP. `integrity_check` devolvió `ok`. Se verificaron secuencia, claves, cadena de 3.424 eventos y SHA de cada carga descomprimida. Se confrontaron los eventos exportados sin identificadores de proceso y ambas cadenas. Se reconciliaron las 753 huellas de propuestas, selecciones y resultados según [fingerprints](../quant_terminal/discovery/adaptive/campaign.py), incluidos 735 detalles JSON, omitiendo solo entradas privadas de los controles según [export](../quant_terminal/discovery/adaptive/report.py). El índice SHA256SUMS cubrió 1.464 archivos únicos, todos con CRC y SHA válidos. Estas verificaciones acreditan coherencia interna sin volver a leer los mercados.

## Selección

Cada interior usa N neto base, A neto adverso y R neto de la referencia horaria log1, como fracciones del capital de apertura. D es la caída desde el máximo previo, T la suma de nominales de entrada y salida dividida por el capital inicial y K la complejidad. La [utilidad](../quant_terminal/discovery/futures/search.py) en puntos básicos y la [regla de elegibilidad](../quant_terminal/discovery/adaptive/search.py) siguen el registro.

```text
U = 10.000 × (0,70 N + 0,30 A − 0,50 R − 0,25 D) − T
score = media(U) − 0,50 × desviación poblacional(U) − 0,10 K
```

Se verificó el score de las 541 evaluaciones completas con las métricas individuales del diario, diferencia máxima admisible 10⁻¹⁰ pb. Se exigían score, media de N y media de N−R positivos y filtros por ventana de riesgo, actividad y concentración. La media adversa positiva no era un filtro interior obligatorio. La penalización de rotación era adicional a los costos. El orden entre elegibles seguía score decreciente, menor K y primer ordinal.

| Corte de 2022 | Ensayos | Completos | Elegibles | N y A positivos en los tres interiores | Componente medio de R, pb | Score ≤ 0 sin ese sumando | Score ≤ 0 retirando R también de la dispersión |
|---|---:|---:|---:|---:|---:|---:|---:|
| Enero–abril | 240 | 167 | 56 | 0 | +213,93 | 56 | 55 |
| Mayo–agosto | 240 | 181 | 96 | 14 | +271,16 | 61 | 57 |
| Septiembre–diciembre | 240 | 193 | 77 | 32 | +121,66 | 44 | 38 |
| Total | 720 | 541 | 229 | 46 | — | 161 | 150 |

La cifra comunicada **161 de 229** se reproduce al restar exclusivamente el componente aditivo `−5.000 × media(R)`. Era constante por corte y facilitaba superar el cero sin reordenar el conjunto fijo. Hay un matiz importante. La desviación de U también contiene R, que cambia entre ventanas. Si se excluye R de ambas partes del cálculo, **150 de 229** quedan en cero o por debajo y el orden podría cambiar. Ninguna descomposición reconstruye otra búsqueda adaptativa. El comportamiento original respondía al diseño registrado. En ASD-04 la referencia queda separada del umbral absoluto. Los 46 positivos son observaciones interiores dependientes y sus exteriores no elegidos siguen sin evaluarse.

## Contabilidad exterior

Las tres cuentas individuales empiezan con 10.000 USDT. Los importes se muestran en USDT, redondeados tras conciliar. Los costos por lado fueron 5/1/1 pb de comisión, medio spread y deslizamiento en base y 8/2/4 pb en adverso. La marca de pago puede ser aproximada según el protocolo previo.

| Corte | Regla | Cierres | Bruto | Comisión | Spread | Deslizamiento | Funding | Neto | Adverso | Caída |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1565 | 95 | 44,71 | 52,22 | 10,44 | 10,44 | +1,13 | −27,27 | −99,80 | 2,27 % |
| 2 | 3056 | 188 | −621,54 | 70,37 | 14,07 | 14,07 | +5,30 | −714,76 | −733,91 | 8,09 % |
| 3 | 5399 | 308 | 474,68 | 240,65 | 48,13 | 48,13 | +1,68 | +139,46 | −197,42 | 4,75 % |

Se sumaron por clave y período los 214.042 cierres base de `trades/*.csv`, incluidos 213.451 interiores y 591 exteriores. Se cotejaron los 1.805 renglones de `summary.csv` con recuentos, huellas y sumas en Decimal. Bruto + financiación − comisión − spread − deslizamiento coincide con neto y cambio de saldo con tolerancia de 10⁻¹⁶ USDT. En los tres exteriores, −102,14 de bruto y +8,11 de financiación frente a 508,54 de gastos dejan −602,57. Media de retornos −2,01 % en base, −3,44 % en adverso, −6,98 % en la referencia y 0 % en efectivo. La suma entre cuentas reiniciadas no representa una curva continua. El recorrido sin fricción ya guardado en `detail/e*.json` dio +44,69, −674,72 y +485,91, una media de −0,48 %. Recalcula su propia exposición con otra trayectoria de riesgo, por lo que difiere del neto más gastos.

## Redundancia y capacidad

De 720 pares regla–corte se podaron 179. Hubo 685 números de regla distintos y 543 SHA diferentes de CSV base interiores entre los 720 intentos, incluidos 35 historiales vacíos que comparten el encabezado. Una coincidencia observada no prueba equivalencia en otras muestras. Los conteos proceden del diario y distinguen 1.539 ajustes y 3.369.205 predicciones interiores, más 3 ajustes y 21.550 predicciones de las elecciones, en total 1.542 y 3.390.755. Hubo 3.604 simulaciones interiores, 48 de control y 12 de las selecciones, 3.664 en conjunto. La dependencia entre mercados, horizontes y variantes impide contarlas como observaciones independientes.

Se registraron 173,078 s activos, 394,141 s de CPU y un pico observado de 2.961,29 MiB (2,89 GiB). La sesión terminó al completar sus 720 ensayos previstos. Escalar linealmente ese costo a 120.000 daría 8,01 h activas y 18,25 h de CPU antes de cambios de cómputo, almacenamiento, calibración y cierre. Es una extrapolación. En el manifiesto figuran Python 3.11.8, NumPy 2.4.6, Pandas 3.1.2, scikit-learn 1.8.0 y SciPy 1.17.1. La [calibración previa](validacion-asd-03.md) sigue siendo insuficiente. Los años ya conocidos y el universo fijo de supervivientes impiden considerar ASD-04 una confirmación independiente.
