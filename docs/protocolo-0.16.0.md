# FPR-01 · Registro previo de Flow-Price Response

OFA-01 se archiva inconclusa. Pregunta nueva y bilateral en cuanto a los lados del mercado, con predicción de signo fija. ¿La presión agresiva con poco desplazamiento anticipa movimiento contrario en los próximos 30 minutos? Es compatible con varios mecanismos, sin identificar absorción.

## Población y señal

Perpetuos USDT de BTC, ETH, NEAR, AVAX y LINK en Binance, desde noviembre de 2023 hasta enero de 2024 completos UTC, tramo ya estudiado. Los 15 ZIP mensuales de minutos cubren el calendario previo de OFA-01. Usar esa fuente antes de los filtros y las reparaciones ya conciliadas del 14 de noviembre. Excluir BTC del 10 de noviembre según la auditoría previa. Los 45 días-contrato de detalle por presión están sesgados, los dos días piloto de febrero son discontinuos y el panel horario por sí solo carece de resolución. No ampliar, descargar puntas ni abrir 2025.

- Agregar cada cinco minutos [t−5 min, t) y fechar al cierre t. B = volumen base comprado por takers, V = volumen base total, S = V−B. Presiones B/V y S/V. Delta relativo D = (B−S)/V. Movimiento m = 10⁴(C/O−1) en puntos básicos.
- σ = raíz de la media de los cuadrados de m en las 20 velas inmediatamente anteriores (100 min, escala local heredada de la ventana de referencia del proyecto). RMS alrededor de cero mide tamaño típico incluso en tendencia uniforme. M = |m|/σ es adimensional.
- **F = −D/(1+M)**. Queda entre −1 y 1 porque |D| ≤ 1. Para presión fija la magnitud decrece con M, conserva el valor absoluto del delta sin desplazamiento y se reduce a la mitad con un movimiento típico. El signo positivo anticipa alza. Ningún umbral de confirmación.
- Rechazar datos inesperadamente incompletos, duplicados o inválidos. Sin rellenar. Reiniciar la historia tras el hueco conocido. Sin señal con V o σ nulos o sin 20 antecedentes consecutivos. Incluir cruces de medianoche continuos. Exigir el horizonte completo dentro de un tramo válido y salida estrictamente anterior al 1 de febrero. Conservar ceros.
- Diagnósticos sin selección ni ajuste. Volumen relativo a media previa de 20, signo del CVD intradiario y distancia al VWAP UTC acumulado, cierre frente al máximo y mínimo previos de 20, cambio de OI con demora de 5 min solo donde haya métricas en el detalle previo, sin unir huecos. Régimen según tendencia y volatilidad de los 21 cierres previos de BTC con regimes.classify.

## Estimación y controles

Retorno simple Y = 10⁴(C[t+30]/C[t]−1). Es un diagnóstico a cierres teóricos. Cada observación pesa igual. Informar Pearson, pendiente con constante en pb por unidad, quintiles y signos, activos, meses y regímenes. Describir todas las filas elegibles. Para cortes de F y terciles de σ usar noviembre por activo, congelar para diciembre y enero. Sensibilidad al solapamiento en las seis fases de 30 minutos por reloj UTC.

Ajuste expansivo conjunto. Predecir diciembre con noviembre y enero con noviembre-diciembre, usando solo salidas estrictamente anteriores a la frontera. Comparar error cuadrático medio con cero, media histórica, regresiones simples con constante en D, m y F, regresión en D y m y su extensión con F. La reversión −m con pendiente libre replica m, comparar también las direcciones fijas. Evaluar incremento como MSE reducido menos ampliado, positivo si mejora. Sin recalibrar dentro del mes. Los meses de evaluación son externos al ajuste, siguen siendo exploratorios.

Inferencia principal en diciembre y enero agrupados. IC percentiles del 95 % con 10.000 réplicas, semilla 1600, bloques móviles de siete días UTC consecutivos con reemplazo, truncar el último al tamaño original. Remuestrear juntas todas las filas de cada fecha, incluidos los cinco contratos. Mantener fijas las predicciones ya generadas. Desgloses descriptivos sin búsqueda de subgrupos.

## Escenarios y decisión

Exposición continua F por observación. Bruto en pb por unidad de nominal desplegado = Σ(FY)/Σ|F|. Comparar también D, −D, signo de m, signo inverso, signo de la media de ajuste y exposición cero. Se trata de ventanas hipotéticas separadas, sin agregarlas como cartera ni compensar órdenes. Funding firmado en (t,t+30 min] con tasa y marca publicadas sobre cantidad constante. Comisión de 5 pb por lado sobre nominal de cada pata como en OFA-01. Sumar sobre nominal inicial por ida y vuelta un spread supuesto de 1 pb y deslizamiento de 1 pb total en base, 3 y 4 pb en estrés. Reportar además solo comisiones y funding. Sin pretensión de reconstruir BBO, tarifas individuales o fills.

- A si los límites inferiores de Pearson F–Y, mejora incremental del MSE y neto base son positivos, con neto de estrés positivo en ambos meses y bruto positivo en al menos cuatro activos. Solo entonces registrar reglas operativas separadas para 0.17.0.
- C si el límite superior del neto con solo comisiones y funding es negativo. Describe la economía de esta exposición bajo esos supuestos.
- B en el resto de los casos. Archivar B o C. Sin invertir signos, cambiar horizontes, seleccionar filtros ni ensayar variantes retrospectivas.
