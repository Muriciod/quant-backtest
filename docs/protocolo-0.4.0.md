# Plan previo · Robustez 0.4.0

## Universo congelado

Reproducir las 288 celdas de 0.3.0 y contrastar resultados y órdenes una por una con el archivo local. Añadir las 24 corridas reales de 0.2.0, incluidas las de Buy and Hold. Las verificaciones sintéticas y de calendario fijo son pruebas contables. No son candidatos. El conjunto de 2025 sigue bloqueado. Se admite el último cierre de 2024 a las 00:00 UTC del 1 de enero como extremo exclusivo.

Usar [el plan original](../examples/lab.toml) sin cambios y la función de decisión de 0.3.0 sobre la referencia fija. Mantener cada tramo aislado. Por cada una de las 288 celdas repetir con 25 % y 50 % del equity libre como nominal y con 25 % y 50 % como presupuesto total de compra, incluida la comisión. El deslizamiento está en el precio. El nominal fijo de 5.000 USDT conserva sus rechazos. Se compara cada variante contra el mismo activo, frecuencia, fechas, estrategia y costos. Las variantes son diagnósticos sin selección por rendimiento.

Medir fragilidad paramétrica con una sola perturbación por regla, sobre costo base y nominal fijo. Alargar aproximadamente 20 % una ventana, conservando los demás parámetros. Usar EMA lenta 60, Donchian entrada 24, Bollinger 24, RSI 17, MACD lenta 31 y Momentum 29. Son 96 comprobaciones. Se mide concentración quitando contablemente las 1, 3, 5 y 10 mayores ganancias positivas cerradas, manteniendo los demás flujos. Estresar la peor racha por importe repitiendo una vez su pérdida.

Dos pasos walk-forward sin ajuste. El desarrollo de marzo a diciembre de 2023 precede al primer semestre de 2024. El primer semestre precede al segundo. Reutilizar los resultados de desarrollo nominales, iniciar cada evaluación en efectivo y alimentar solo las últimas 250 velas contiguas previas a los indicadores. Descartar señales de calentamiento. Probar las seis reglas originales, dos activos, dos frecuencias y tres costos. Son 144 evaluaciones adicionales. Las ventanas ya fueron exploradas.

## Inferencia exploratoria

Universo de 1.704 trayectorias. Analizar retornos simples diarios UTC del equity neto por separado en los cinco rangos naturales. El control causal es Buy and Hold con presupuesto inicial de 50 % incluida comisión, o 25 % en las variantes de 25 %. Entra en la segunda apertura. Se mantiene el control equiparado a posteriori exclusivamente para el diagnóstico de 0.3.0. No se emplea para el contraste.

Moving Block Bootstrap no circular de 10.000 réplicas, semilla 4003. Bloque principal de 10 días y sensibilidad de 5 y 20. Compartir índices entre todos los experimentos y controles del mismo rango. Calcular intervalos percentiles marginales del 95 % de la media diaria, Sharpe diario anualizado, drawdown máximo diario y diferencia media diaria contra el control. Guardar histogramas y cuantiles. Medir dependencia con tamaño efectivo orientativo de la media del diferencial mediante varianza de largo plazo con pesos de Bartlett y rezagos 1 a L−1, limitado al tamaño observado.

Contraste global unilateral del máximo de medias diferenciales por ventana, adaptación del Reality Check de White con MBB centrado en su esperanza condicional. H0 indica que ninguna regla tiene diferencial medio positivo. Incluir las alternativas negativas, descartadas y repetidas en la familia. Aplicar Holm sobre los cinco contrastes globales por longitud. Para cada celda, comparar contra la distribución del máximo de su ventana y multiplicar el valor p por cinco, limitado a uno. Umbral de 5 %. Los bloques alternativos son análisis de sensibilidad. No escoger una longitud por el valor p. El procedimiento presupone estacionariedad local y dependencia débil. Los rendimientos de reglas que dejan de operar, los regímenes cambiantes y el solapamiento con estudios anteriores debilitan la interpretación.

Conservar la clasificación original. Solo sería candidata una configuración que ya satisficiera todos los filtros de 0.3.0 y, adicionalmente, tuviera evidencia ajustada positiva en ambos semestres para el mismo activo y frecuencia en el escenario base original, con exceso positivo al variar el bloque, retorno mediano walk-forward base positivo y mediana positiva tras excluir las tres mejores ganancias. Mientras no se cumpla, la reserva sigue cerrada. Ningún resultado de una variante sustituye una configuración descartada.

Referencias metodológicas. [Künsch, 1989](https://doi.org/10.1214/aos/1176347265) · [White, 2000](https://doi.org/10.1111/1468-0262.00152) · [Holm y dependencia](https://search.r-project.org/R/refmans/stats/html/p.adjust.html)
