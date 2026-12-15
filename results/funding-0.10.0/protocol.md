# FRC-01 · Funding Rate Crowding · 15 de diciembre de 2026

Registro anterior al cálculo de retornos. Exploración de desequilibrio y reversión en BTCUSDT y ETHUSDT perpetuos USDⓈ-M. Las tasas altas pueden reflejar demanda de largos y las negativas demanda de cortos. También pueden acompañar tendencias persistentes. La tasa no identifica inventarios ni prueba causalidad.

## Muestra y reloj

Enero 2023 a diciembre 2024 UTC, dos años completos previos a la reserva. Datos del contrato nuevos para el proyecto, fechas conocidas por estudios de spot. No consultar 2025 ni usar otros instrumentos para completar huecos. Exigir velas horarias del perpetuo, marca e índice, y calendario completo de tasas realizadas cada 8 horas. Verificar slot 00, 08 o 16 UTC con menos de un minuto de demora. Usar el tiempo efectivo y la marca asociada de la API para cada pago. Un campo de marca vacío impide calcular las posiciones que crucen ese pago. Registrarlas sin imputar. Open interest solo para auditoría de disponibilidad, fuera de la hipótesis.

Señal 30 minutos después del slot t, tras la liquidación publicada. Suponer disponibilidad entonces, sin usar predicciones ni la vela en curso. Entrar en la apertura negociada t+1h. Salir en aperturas 4, 8 (principal) y 24 h después de entrar. Mismo soporte para los tres horizontes, dentro del mes UTC del evento, sin saltar huecos. El evento inicial nunca se cobra. Cruces interiores esperados 0, 1 y 3. Marcar a cada cierre horario. Ninguna salida depende del recorrido.

## Diseño congelado

- Positivo extremo ≥ +3 pb por intervalo, evaluar short. Negativo extremo ≤ −1 pb, evaluar long. Son desplazamientos de 2 pb respecto de +1 pb. Informar ambas direcciones en cada cola. Registrar todas las ocurrencias y exclusiones. Separar inicios retenidos por más de 24 h dentro de cada activo, en orden temporal, sin distinguir signo y antes del emparejamiento.
- Régimen por signo del retorno del contrato de los siete días completos anteriores al día UTC (cero alcista). Volatilidad como desviación poblacional de los 168 retornos logarítmicos horarios de esos días, desde el cierre precedente. Excluir calentamiento. Sin usar régimen para definir extremos.
- Un control previo por evento, mismo activo, mes UTC, hora y régimen, tasa entre 0 y +1 pb inclusive, separación mayor a 24 h, razón de volatilidades entre 2/3 y 1,5 inclusive. Elegir la menor distancia logarítmica, desempatar por el más reciente. Sin reutilización ni solapamiento de controles entre sí. Registrar faltantes. No seleccionar por resultados ni por futuras tasas. Medir por separado el universo retenido y el subconjunto pareado.
- Posiciones virtuales independientes, capital 10.000 USDT, cantidad fija por observación de 2.500 USDT divididos por apertura de referencia, truncada a 8 decimales. Comprobar nominal y solvencia frente a extremos de marca observados, detener el análisis si excede el capital disponible. Sin cartera, margen prestado ni liquidación simulada.
- Supuestos por lado 5 pb de comisión sobre fill y 2 pb adversos de slippage. Decimal a 34 cifras, sin redondeo intermedio adicional. PnL bruto de referencia más funding firmado menos slippage y comisiones, normalizado en pb por nominal inicial de referencia. Long paga tasa positiva. Informar diferencias long menos short y excess neto contra el mismo lado del control.

## Lectura

Por activo y cola, frecuencia sobre slots, meses y pares útiles, medias en pb por horizonte, régimen y año. Principal a 8 h, exceso neto contrarian medio pareado. Remuestrear meses calendario completos con reemplazo 10.000 veces (NumPy default_rng 1001, 24 meses incluidos los vacíos, descartar réplicas sin pares). Intervalo percentil bilateral 98,75 % por los cuatro contrastes, error estándar bootstrap y potencia normal aproximada para +20 pb con alfa bilateral 0,0125 y mínimo detectable al 80 %. No informar incertidumbre con menos de dos meses con pares. La dependencia entre meses y la selección de controles limitan la aproximación.

Solo amerita investigación adicional una cola que en ambos activos tenga al menos 30 pares en 12 meses distintos, potencia ≥80 %, límite inferior positivo, neto contrarian pareado positivo y exceso positivo en cada año. De otro modo evidencia insuficiente o bloqueo por falta de datos. Horizontes secundarios y regímenes descriptivos. Sin reajustar umbrales, estrategia, ML, cuenta real ni apertura de la reserva.
