# Protocolo previo · presión vendedora y recuperación a una hora

Se archivan las seis reglas de 0.3.0 sin volver a ejecutarlas para investigación. Hipótesis independiente en Binance Spot BTC/USDT y ETH/USDT, velas UTC de 15 minutos. Se usa el archivo disponible hasta el cierre de 2024. El historial inicial de 2017 se describe aparte por ser un año incompleto. Período principal 2018–2024. Todo 2025 permanece cerrado.

## Señal y unidad de análisis

Presión extrema cuando el desequilibrio base (2 × compra taker − volumen) / volumen es ≤ −0,60, o al menos 80 % de ventas agresoras. Se exige volumen positivo al menos igual al promedio de las 96 velas anteriores, promedio estrictamente positivo. El desplazamiento se mide de apertura a cierre. No se exige una caída ni se filtra por régimen. Se aplican las etiquetas de 0.4.1 calculadas antes de cada día con 21 cierres diarios previos. El calentamiento queda fuera del estudio emparejado. Se aceptan solo días UTC íntegros según la grilla, sin unir huecos ni usar una historia de otro tramo.

La ventana de cada evento ocupa desde su vela de señal t hasta t+5 inclusive. Compra teórica en la apertura de t+1, salida en la de t+5. El horizonte es de cuatro velas, 60 minutos. Sin precio futuro completo en el tramo y año, se registra censura. Por activo se conserva el primer evento sin superposición, incluso si no obtiene control. Se admiten coincidencias entre activos en el mismo bloque temporal.

Para cada evento elegir el control anterior elegible más reciente en los últimos 28 días, mismo tramo, año, activo, bloque de seis horas UTC, tendencia, volatilidad y clase de desplazamiento de la vela (cortes −25, 0 y +25 pb). Exigir el mismo piso de volumen relativo y desequilibrio entre −0,20 y +0,20 inclusive. El control debe haber terminado antes de la señal. No reutilizar controles ni permitir intersecciones de ventanas de señales, eventos o controles seleccionados en un activo. Emparejar sin consultar retornos posteriores. Informar señales descartadas y cobertura de emparejamiento. El comparador intenta aislar la presión relativa dado el movimiento contemporáneo, sin establecer causalidad económica.

## Costos y estimandos

Entrada, salida y deslizamiento adverso por lado en pb. Cero 0/0/0, base 10/12/5 y estrés 25/25/20. Retorno sobre el efectivo de compra incluida comisión, con venta total. Dos resultados primarios en pb sobre eventos emparejados, retorno neto base frente a efectivo y diferencial neto base evento menos control. Interesa una media de al menos +10 pb en ambos, además de evidencia contra cero. Describir retorno bruto, estrés, tasas de recuperación, activos y regímenes sin elegir subgrupos ni recalibrar umbrales.

Combinar BTC y ETH en el mismo año UTC, promediar pares dentro de año y ponderar por igual las siete medias anuales. No suponer independencia de activos. Intervalos t por grupos anuales, seis grados de libertad, multiplicador 3,143 para cada intervalo bilateral de aproximadamente 98 %, cobertura conjunta nominal de al menos 95 % por Bonferroni. Requiere años aproximadamente independientes con medias cercanas a normales. Sin siete años representados no se realiza inferencia. La tendencia persistente entre años puede invalidarla.

## Calibración antes de leer resultados

Planificación conservadora con desviación supuesta de 120 pb por diferencial y alternativa +10 pb. Aproximación normal (3,143 + 1,282)² × (120/10)² ≈ 2.820 pares para 90 % de potencia marginal y objetivo conjunto de 80 %. Se redondea a 420 pares por año, 2.940 en total y al menos 100 por activo y año. Es un piso operativo que debe pasar también la simulación.

Simular 5.000 paneles por escenario con semilla 5003, siete años, 210 fechas por año y dos activos por fecha. Los dos resultados comparten el ruido de la operación. Comparar independencia, shocks comunes de mercado, autocorrelación de 0,45, cambios de escala y deriva persistente de ±20 pb con probabilidad de cambio del 1 % por fecha. Estimar cobertura conjunta, al menos un falso positivo, falsos positivos simultáneos y potencia para detectar +10 pb frente a cero en ambos resultados. La potencia estadística no incluye el requisito adicional de estimar ≥10 pb. Exigir en cada escenario error familiar ≤6 %, cobertura conjunta ≥94 % y potencia conjunta ≥80 %. Si falla, anunciarlo antes de analizar precios posteriores y tratar el histórico como exploratorio.

## Decisión

Solo con tamaño y calibración suficientes se admite evidencia favorable cuando ambas medias alcanzan 10 pb, ambos límites inferiores son positivos, ambos activos tienen media neta positiva y el retorno de estrés medio es positivo. Con diseño suficiente, un límite superior inferior a 10 pb en cualquiera de las dos métricas implica descarte económico. Los demás casos quedan con evidencia insuficiente. Registrar y archivar si no hay aprobación. No ensayar otras reglas, horizontes, filtros o costos para rescatar la hipótesis.
