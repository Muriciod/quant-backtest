# Quant Terminal 0.28.0 · Autonomous Futures Alpha Discovery

17 de diciembre de 2026 UTC · Windows x64 · Rama `main`

**El programa funciona de forma autónoma. ASD-02 terminó sin candidatos.** Ninguna de las 48 combinaciones de regla y corte superó la puntuación mínima. La cuenta virtual quedó en efectivo en las tres evaluaciones posteriores. No hubo ganancia, pérdida ni operaciones exteriores.

## 1. Abrir el programa y dejarlo trabajar

Extraé toda la distribución y hacé doble clic en `QuantTerminal\QuantTerminal.exe`. Dentro del proyecto está en `dist\QuantTerminal\QuantTerminal.exe`. Dejá `_internal` al lado. Usá Windows x64 con WebView2 y .NET Framework 4.6.2 o posterior. El motor viene incluido. La aplicación funciona sin Codex, sin Python instalado y sin conexión a Internet.

Abrí **Discovery Lab → Futuros perpetuos**. Hay tres acciones separadas.

- **Probar con datos ficticios** entrena y compara 16 reglas. El ejemplo inicial usa una señal artificial fuerte para enseñar el recorrido. Podés elegir ruido o cambiar los símbolos y la semilla. Dejá la PC encendida y sin suspender. Podés minimizar la ventana.
- **Ver investigación ASD-02** abre este estudio cerrado con su gráfico, tabla de descartes y tres ejemplos. No necesita los originales ni crea un diario.
- **Reproducir estudio registrado** permite que el titular ejecute la misma especificación en otro diario. Requiere los archivos y el manifiesto verificados en `%USERPROFILE%\QuantBacktest\ASD-02\data`. La aplicación verifica los insumos y compara la huella resultante con la publicación. No descarga datos ni modifica la receta.

**Pausar** y el cierre confirmado conservan el progreso. En **Historial**, abrí el ID y pulsá **Reanudar**. **Detener** cierra el intento. Un trabajo incompleto no produce veredicto. Los diarios y las exportaciones privadas quedan en `%LOCALAPPDATA%\QuantTerminal\discovery`. **Ficha técnica** verifica el diario. **Exportar** crea un ZIP CSV/JSON. La [guía integrada](quant-terminal-user-guide.md) está en Configuración.

## 2. Qué datos y qué procedimiento se probaron

Se utilizaron perpetuos lineales reales de Binance USDⓈ-M de **BTCUSDT, ETHUSDT, NEARUSDT, AVAXUSDT y LINKUSDT**. Los cinco cumplieron el criterio común. Ninguno fue excluido. El intervalo comenzó el 1 de enero de 2021 a las 00 UTC y terminó con la última hora de diciembre de 2022. Por contrato hubo 17.520 velas de negociación con volumen, 17.520 velas de marca y 2.190 pagos de financiación. El [inventario](../results/discovery-0.28.0/coverage.csv) cubre 360 combinaciones de contrato, mes y tipo. El [preflight](preflight-asd-02.md) explica las 14 sustituciones de meses incompletos por REST, las garantías del proveedor y los hashes locales. El universo contiene supervivientes conocidos y reutiliza períodos ya estudiados.

El desarrollo inicial usó 2021. Cada corte tiene dos ventanas interiores de 45 días y una exterior posterior de cuatro meses. El entrenamiento se amplía de acuerdo con el calendario registrado. Se purgaron etiquetas cuyo precio de salida no estaba disponible estrictamente antes del corte. Solo se ajustó la escala en el entrenamiento. Al cierre se observaron variación, rango, volatilidad y volumen, con o sin divergencia de marca. La primera apertura admisible llegó una hora después y el vencimiento cuatro horas después de abrir. Se pronosticó movimiento firmado, sin convertirlo en probabilidad.

El piloto contó **16 configuraciones únicas** frente al techo autorizado de 500 por corte. Combinó Ridge y boosting de árboles pequeños, dos complejidades, dos grupos de variables y dos márgenes. Los 48 ensayos interiores comprendieron 96 ajustes, 515.520 predicciones y 7.776 cierres base. Los tres exteriores en efectivo comprendieron 43.710 decisiones por hora y activo sin predicción. Se contabilizaron 240 simulaciones por ejecución al incluir los controles y sensibilidades. Los 51 resultados del piloto se verificaron frente a los 51 de otro diario. Las configuraciones comparten observaciones y no constituyen experimentos independientes.

La [calibración anterior a la adquisición](validacion-asd-02.md) incluyó 96 trayectorias de dos activos ficticios y duración reducida. De 48 bajo ruido, siete tuvieron un corte favorable o más y ninguna pasó el criterio completo. Con 12 repeticiones por escenario y cero éxitos, el límite superior de Wilson marginal del 95 % llega a 24,25 %. Ambas señales fuertes dieron 12/12 candidatos, la señal en un solo activo dio 9/12 y la débil 0/12. **Calibración inconclusa.** No cubre el calendario histórico completo, otras dependencias ni la multiplicidad entre escenarios.

## 3. Resultado económico

Importes en USDT por cuenta. Cada fila reinicia 10.000 USDT y se incluye con el mismo peso. La columna de costos suma comisiones, medio spread y deslizamiento. La financiación se muestra con su signo económico. La referencia primaria **R** sigue el retorno logarítmico de la última hora con la misma provisión previa. La pasiva **P** toma una posición larga de hasta el 10 % por contrato con costos y frenos propios.

| Exterior UTC de 2022 | Capital inicial → final | Cierres | Bruto | Costos | Financiación | Neto | Adverso | R neta | Exceso sobre R | Caída máx. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 · Ene–abr | 10.000 → 10.000 | 0 | 0 | 0 | 0 | 0 | 0 | +601,23 | −601,23 | 0 % |
| 2 · May–ago | 10.000 → 10.000 | 0 | 0 | 0 | 0 | 0 | 0 | +144,33 | −144,33 | 0 % |
| 3 · Sep–dic | 10.000 → 10.000 | 0 | 0 | 0 | 0 | 0 | 0 | −812,16 | +812,16 | 0 % |

El neto medio y el de cada corte fueron 0 %. Los excesos sobre R fueron −6,0123 %, −1,4433 % y +8,1216 % del capital inicial. La diferencia media de +22,20 frente a R provino de haber evitado su pérdida media. No hubo señal rentable. Se incumplieron en los tres cortes el mínimo de seis operaciones, los tres días de cierre y el neto estrictamente positivo. Falló el exceso positivo en los cortes 1 y 2 y el neto adverso medio positivo en el conjunto. No se activó el freno del procedimiento. Se mantuvieron en cero los días activos, exposición, rotación, financiación y todas las fricciones. El acierto, la expectativa por operación, las medias de ganancia y pérdida, la concentración y el costo soportable por operación no aplican. Los diagnósticos de ejecución sin fricción y con una hora de demora adicional también quedaron en cero.

Las bandas condicionales centrales del 90 % del neto medio diario fueron [0, 0] en los tres cortes. Para el exceso diario, en pb de capital inicial, fueron de −12,288 a +0,081, de −2,347 a 0 y de 0 a +12,814. Se usaron 399 remuestreos de bloques alineados de dos días por corte. Estas bandas condicionan en la elección congelada y no miden la incertidumbre del proceso completo de búsqueda.

### Comparadores y conciliación

El número identifica el mismo corte de la tabla anterior. Los importes base y el resultado de estrés son USDT. Se usaron 5 pb de comisión, 1 de medio spread y 1 de deslizamiento por punta en base, y 8, 2 y 4 pb respectivamente en adverso. Son supuestos presupuestados. El spread y el deslizamiento ya se incorporan en los precios simulados. El cuadro los separa a efectos de conciliación. Las cifras se redondean tras calcular el neto.

| Control | Bruto | Comisión | Spread | Deslizamiento | Financiación | Neto | Adverso |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R1 | 1001,02 | 286,23 | 57,25 | 57,25 | 0,93 | 601,23 | 192,08 |
| R2 | 198,50 | 37,87 | 7,57 | 7,57 | −1,15 | 144,33 | 91,45 |
| R3 | −568,03 | 174,49 | 34,90 | 34,90 | 0,16 | −812,16 | −805,62 |
| P1 | −466,55 | 4,77 | 0,95 | 0,95 | −10,07 | −483,29 | −489,76 |
| P2 | −305,66 | 4,85 | 0,97 | 0,97 | 2,94 | −309,50 | −316,18 |
| P3 | −92,14 | 4,95 | 0,99 | 0,99 | 11,02 | −88,06 | −94,95 |

| Control | Cierres | Días | Acierto % | Ganancia media | Pérdida media | Esperanza | Concentración % | Caída % | Exposición % | Rotación × |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R1 | 144 | 6 | 50,00 | 30,35 | −22,00 | 4,18 | 6,98 | 2,03 | 3,84 | 57,25 |
| R2 | 19 | 1 | 63,16 | 27,63 | −26,75 | 7,60 | 32,67 | 0,76 | 0,43 | 7,57 |
| R3 | 93 | 4 | 35,48 | 14,11 | −21,30 | −8,73 | 16,14 | 8,38 | 2,47 | 34,90 |
| P1 | 5 | 1 | 20,00 | 189,90 | −168,30 | −96,66 | 100,00 | 9,06 | 3,22 | 0,95 |
| P2 | 5 | 1 | 0,00 | N/A | −61,90 | −61,90 | N/A | 8,70 | 2,81 | 0,97 |
| P3 | 5 | 1 | 20,00 | 144,94 | −58,25 | −17,61 | 100,00 | 8,04 | 6,54 | 0,99 |

Acierto y esperanza usan todos los cierres. Las medias de ganancia y pérdida usan, respectivamente, cierres netos positivos y negativos en USDT. Concentración es la mayor ganancia dividida por la suma de ganancias. N/A indica falta de denominador. Los días se cuentan por cierre UTC, la exposición es nominal bruto medio a marca sobre equity y la rotación suma ambas puntas sobre los 10.000 iniciales.

| Control | Costo por cierre USDT | Costo de equilibrio pb | Máximo soportable pb | Exposición máx. % | Pagos | Sensibilidad USDT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R1 | 2,78 | 14,00 | 35,01 | 100,24 | 69 | 0,01315 |
| R2 | 2,79 | 14,07 | 52,39 | 100,28 | 5 | 0,00186 |
| R3 | 2,63 | 14,00 | −32,54 | 99,47 | 44 | 0,00659 |
| P1 | 1,33 | 13,35 | −953,42 | 52,30 | 115 | 0,01118 |
| P2 | 1,36 | 13,57 | −605,58 | 52,89 | 100 | 0,01126 |
| P3 | 1,39 | 13,87 | −162,28 | 53,65 | 235 | 0,03220 |

El costo a cubrir y el máximo soportable usan como denominador la suma del nominal de entrada a precio de referencia. El primero mide la fricción de ejecución, el segundo divide el bruto más la financiación por ese nominal. Si es negativo, ni ejecutar gratis habría alcanzado. En R1 y R2 el movimiento de las marcas llevó la exposición por encima del límite después del control de entrada. En R3 y las tres pasivas se activó el freno por caída. Esos controles no continuaron abriendo posiciones. La liquidación causal posterior no garantiza una caída máxima del 8 %.

El 100 % de los 10.950 instantes de financiación carecía de marca de liquidación exacta en las respuestas. Se usó la apertura de marca horaria, con desfases entre 0 y 47 ms. La última columna acumula la magnitud de una variación de ±10 pb en esa marca para cada pago efectivamente aplicado. El saldo en efectivo nunca pagó ni cobró. La sensibilidad no es una cota de error. Faltan datos sobre colas, impacto real, horarios de recepción, escalones históricos de margen, liquidación y trayectorias intrahorarias.

## 4. Qué eligió y qué ocurrió después

La elección de cada corte quedó en el diario antes de su evaluación exterior. La [secuencia de transacciones](../results/discovery-0.28.0/README.md) resuelve también el empate de reloj del primer despacho. En los interiores se exigieron dos períodos con actividad y riesgo admisibles. El puntaje pondera neto, referencia y estrés, y penaliza caída, rotación, complejidad y dispersión. Se exige un valor superior a cero.

| Corte | Mejor puntaje interior en pb | Fallaron puntaje | Riesgo | Cierres insuficientes | Días insuficientes | Cierres base interiores |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | −122,30 | 16 | 16 | 0 | 0 | 3.649 |
| 2 | −30,07 | 16 | 10 | 2 | 2 | 2.458 |
| 3 | −192,44 | 16 | 14 | 0 | 0 | 1.669 |

Los descartes se superponen. Los 48 períodos interiores de las reglas sin divergencia contrato–marca promediaron −139,81 USDT. Los 48 que la incluían promediaron −207,73. Los errores cuadráticos medios fueron 48.120,06 y 48.120,00 pb², respectivamente. Una diferencia pequeña en error predictivo no implicó una mejora económica. No se envió un descarte al exterior para buscar un resultado mejor.

### Tres ejemplos predefinidos en orden de muestreo

La primera ganancia y la primera pérdida pertenecen a la regla 1, Ridge sin divergencia de marca, primer interior del corte 1. La abstención corresponde al primer exterior. Los tres ejemplos conservan el precio futuro oculto en la aplicación hasta **Revelar desenlace**.

- **Acierto interior.** NEARUSDT, 3 de octubre de 2021 a la 01 UTC. El modelo previó +34,6954 pb. Tras prever 10 pb de comisiones, 2 de spread, 2 de deslizamiento y 2 de financiación, el largo dejó +18,6954 pb estimados y superó el umbral de cero. Se simularon 255,50076409 unidades. Las aperturas de referencia fueron 7,8262 a las 02 y 8,2708 a las 06. Los fills fueron 7,82776524 y 8,26914584. Bruto +113,59564, comisiones 2,05639, spread y deslizamiento 0,41128 cada uno. Sin financiación. Neto **+110,72 USDT**.
- **Error interior.** La misma regla en NEARUSDT a las 05 UTC previó +20,7475 pb. El largo estimó +4,7475 pb y el corto −36,7475. Se simularon 245,41608363 unidades a las 06, con salida a las 10 UTC. La referencia bajó de 8,2708 a 8,0700. Bruto −49,27955, comisiones 2,00515, spread y deslizamiento 0,40103 cada uno. A las 08:00:00,011 UTC se debitó 0,19956 por financiación. Neto **−52,29 USDT**. El pago real de la simulación sustituyó la provisión.
- **Abstención exterior.** BTCUSDT, 1 de enero de 2022 a la 01 UTC. La elección ya era efectivo. No se entrenó una regla exterior ni se calculó un pronóstico para esa hora. Tras revelar, las aperturas de referencia a las 02 y 06 fueron 46.767,44 y 47.184,19. El precio subió 89,11 pb. La cuenta no tenía esa posición y su resultado fue **0 USDT**.

## 5. Perfil ilustrativo y horizontes cortos

En **los tres cortes** el estado fue **objetivo pendiente**. Ningún período alcanzó 10.800 USDT ni cinco días con ejecuciones. Hubo 0 de 5 días, distancia de 800 al objetivo y márgenes de 400 al límite diario y 800 al piso estático de 9.200. Cero cumplimientos, cero incumplimientos probados y cero indeterminados. La ausencia de posiciones elimina en estas trayectorias la ambigüedad de los extremos intrahorarios. No se estima probabilidad de aprobación ni se atribuyen reglas a una firma.

Para [scalping de 5 a 60 minutos](factibilidad-scalping-0.28.0.md), la ida y vuelta plana cuesta 14 pb en base y 28 en estrés, antes de financiación. Las velas disponibles no identifican el bid/ask ejecutable, la profundidad ni la latencia. No hubo otra campaña ni uso de pilotos L2.

## 6. Evidencia, verificaciones y distribución

| Orden | Publicación comprobada en main | Resultado |
| --- | --- | --- |
| Inicio | [9a9b24f](https://github.com/Muriciod/quant-backtest/commit/9a9b24f130b1e5e674ad1b2a9f3890c71ea6c1c3) | 974 pruebas aprobadas |
| Registro | [9fd253d](https://github.com/Muriciod/quant-backtest/commit/9fd253dc90b4cbe6c2b545e3304e0b81b6c6e6b9) | [Protocolo](protocolo-asd-02.md), receta, presupuesto y excepción de A/B antes del cálculo |
| Motor | [5558b7b](https://github.com/Muriciod/quant-backtest/commit/5558b7b0c12548eeaaf790d3d8e91343c22d3500) | Cuenta, fechas y fondeo |
| Integridad sintética | [bbdec25](https://github.com/Muriciod/quant-backtest/commit/bbdec25676ccf55f46c043946d93de66fe361a10) | [Dictamen](../results/discovery-0.28.0/calibration.json) antes de adquirir históricos |
| Cobertura | [af2f87a](https://github.com/Muriciod/quant-backtest/commit/af2f87acc762aa16178669a691a0bf8f15219868) | [Preflight apto](../results/discovery-0.28.0/preflight.json) antes de etiquetas y resultados |
| Cierre | [c1a9934](https://github.com/Muriciod/quant-backtest/commit/c1a99343821af9c484088b176fda24893a8acbd0) | [Agregados reproducibles](../results/discovery-0.28.0/README.md) y coincidencia íntegra de ambos diarios |
| Integración | [b9dd3c3](https://github.com/Muriciod/quant-backtest/commit/b9dd3c380501a8e6763db990480ffe16774407e7) | Interfaz de futuros, distribución y pruebas en Windows |
| Implementación final | [`a2473816c9031c39d0409b5b8be0f9c546867dfa`](https://github.com/Muriciod/quant-backtest/commit/a2473816c9031c39d0409b5b8be0f9c546867dfa) | Referencia fija de reproducción, revelación explícita, comprobaciones de integridad y paquete final |

La primaria y la réplica consumieron 66,61 y 66,45 segundos de CPU de cálculo. Los tiempos de pared, incluida la verificación, fueron 49,94 y 50,53 segundos. Se preservaron dentro de presupuesto los dos diarios de 11.689.984 bytes. No se hizo un tercer cálculo histórico. Se verificó el ZIP de exportación privada de la primaria sin publicarlo.

| Recurso | SHA-256 |
| --- | --- |
| Protocolo previo | `b9a34bd02726d2fa426621ac3d78eafb85f73179c32528422083f1b165115740` |
| Dictamen sintético en JSON | `e77cb27ff402dde6f80199067fabb0c22d24bee5b60bd0899a835a5816904bc9` |
| Preflight en JSON | `2978ee7064afdeec39b4de4c5f78c2621e306d17c1bc76a3f1392b1ada48e442` |
| [Receta](../quant_terminal/discovery/futures/recipe.json) | `9ad7bab41c8035cff05be5862595345da6c501a6fef727e6523bb9333d7ec4e9` |
| [Manifiesto](../results/discovery-0.28.0/manifest.json) | `fdcaab24d16363ce8f20de4addc6c29253af55d64653afcb2edc5fd634700d56` |
| Mapa canónico de resultados, 51/51 | `8ea8c155ecba9e4c832cde91a3c0ff5646e4cda6e3bd6dd724e56353642bc536` |
| [Resumen incluido](../results/discovery-0.28.0/summary.json) | `9d2fa1d07c236489336ae4492bd9fab949c1ccd0a0503fb915c3e6c3696a3e71` |
| `dist\QuantTerminal\QuantTerminal.exe` | `fe8ca30becefbb054df5f8a2f8388ee4fbf052794d985c50907233f0fd14b9c4` |
| `dist\QuantTerminal-0.28.0-windows-x64.zip` | `dd2f121319d7bfb7a60b0b790c17603afd4a21343a50b11db1667c7fa430abaf` |

El ZIP ocupa 72.650.829 bytes. El archivo `.zip.sha256` acompaña al ZIP. La [guía de compilación](quant-terminal-build.md) describe el entorno, los comandos de verificación y cómo reproducir las pruebas de la ventana. Se conservaron las distribuciones anteriores. La carpeta de 0.27.0 se encuentra en `dist\QuantTerminal-0.27.0`. El paquete no tiene firma Authenticode.

Los [tres ciclos de revisión](validacion-asd-02.md) probaron el motor y el reloj, la selección y la recuperación, y la aplicación compilada. Se aprobaron las 974 pruebas originales y 129 nuevas, **1.103 en total**. Se conservan los registros de errores de desarrollo y las correcciones. El EXE de `dist` y el del ZIP extraído en otra ruta se abrieron sin Python en PATH. La prueba física se hizo en un solo Windows 11 x64 a 2560×1440. Se emularon las dos resoluciones solicitadas al 100, 125 y 150 %. Los 292 controles visuales de futuros y los 27 de contado pasaron. La revisión incluyó minimización, pausa, cancelación, cierre sin hijos, recuperación después de una interrupción, exportación y rechazo de un informe y una receta manipulados en una copia descartable.

Conservamos las capturas reales fuera de Git y OneDrive en `%USERPROFILE%\QuantBacktest\QuantTerminal-QA\0.28.0`. Las carpetas `final-simple`, `final-claro`, `final-avanzado` y `final-accesible` contienen las vistas de futuros. `zip-03-recovery` contiene las del ciclo nativo y el registro de recursos. Los perfiles de QA fueron aislados. No se publican el binario, las rutas personales, los diarios SQLite, las capturas, las preferencias ni la exportación privada.

## 7. Único paso siguiente recomendado

Registrar por separado el tamaño, la precisión y el presupuesto de una **calibración sintética del procedimiento completo con el calendario y la dimensión de cinco activos del piloto**. El objetivo sería acotar la frecuencia de falsos candidatos bajo dependencia sin usar más precios reales. Este paso no se ejecutó. No se justifica ampliar la búsqueda histórica, pasar a scalping, abrir la fase C ni habilitar operaciones.
