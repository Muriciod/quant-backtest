# ASD-05 · Motor de futuros con margen

Registro previo del 21 de diciembre de 2026 UTC. Cuenta virtual independiente de 10.000 USDT por ventana y escenario. Todo coeficiente del [contrato](../quant_terminal/discovery/multi/margin.json) es hipotético. Los archivos mensuales no acreditan tramos de mantenimiento, niveles de cuenta, tarifas, reglas de redondeo ni prioridad de ejecución históricas.

## Qué se simula

Un contrato lineal por símbolo y una posición firmada a la vez. La cantidad `q` es positiva para Long y negativa para Short. En cada instante valorado a marca M,

- patrimonio E = saldo liquidado + suma de q × (M − precio efectivo de apertura)
- nominal N = |q| × M. Exposición bruta = suma de N / E. Exposición neta = suma de q × M / E
- margen inicial I = |q| × precio efectivo de entrada / L, reservado mientras siga abierta. La garantía sigue dentro del saldo
- mantenimiento por posición = 0,005 × min(N, 5.000) + 0,01 × max(0, N − 5.000). Se duplica en adverso. Por ejemplo para 7.000 corresponde 45 USDT en base.

En el JSON cada perfil fija modo, L, techo de entrada bruto de cartera y techo por símbolo en pb de E. Los cinco `flat` usan aislado con 1, 2, 3, 5 o 10×, techos 0,75× y 0,25×. Así se aísla el efecto del margen manteniendo la misma regla de tamaño cuando hay saldo suficiente. Los pares `iso` y `cross` usan 3, 5 o 10× con máximo conjunto 1,5, 2 o 3× respectivamente y 0,75× por símbolo. Los topes operan al abrir. La marca y el patrimonio pueden variar después. Se registra la exposición efectiva, incluso si el riesgo impide alcanzar los topes.

Con 10 unidades a 100 USDT, nominal 1.000 y E inicial 10.000, la exposición inicial sin fricción es 0,10×. A 10× se reservan 100 USDT y a 1× se reservan 1.000. El cierre a 102 arroja +20 USDT brutos Long y −20 Short en ambos casos. Con aislado 10× y marca 92 el Long tiene garantía remanente 20. En adverso exige 9,20 de mantenimiento más 13,80 de cargo de liquidación y la provisión de salida. Se fuerza el cierre aunque el contrato negociado tenga otro precio.

## Riesgo y órdenes

Se reciben oportunidades netas del [compositor](strategy-composer.md). Se atienden por valor absoluto decreciente y luego orden del universo. Se rechaza sobre un símbolo ocupado. No se duplica ni revierte su posición por un cambio del predictor. Una señal de barra i completa permite intentar entrada en apertura i+2, o i+3 en demora. La salida por reloj vence a las H barras de la entrada. Se descarta si el vencimiento queda fuera de la partición.

Con P apertura negociada, distancia D = máximo entre 5 pb de P y ATR14 absoluto de la señal × 1,5 (× 0,75 para `tight`). Riesgo por unidad = D + P × (10 pb de salto más ida y vuelta adversa). Es una estimación. `time` usa D para tamaño y sale solo por reloj o riesgo. `atr` y `tight` además fijan stop a D y objetivo a 2D desde P. Se rechazan distancias que dejan barreras no positivas. Toque en vela completa implica salida en la apertura siguiente al peor entre barrera y apertura, con preferencia por stop si se tocan ambas. Si la apertura ya atraviesa el stop se usa esa apertura y se registra el salto. Se cuentan los casos ambiguos.

Cada entrada admite el mínimo entre riesgo de 25 pb de E, remanente de 100 pb conjuntos (se resta el riesgo inicial aún comprometido), topes de exposición por símbolo y cartera, 0,10 % del volumen USDT de la barra de señal y saldo disponible después de reservar 1 % de E, margen, comisión y fricción de salida. Los límites nominales usan el mayor de P, fill y marca de apertura. En aislado solo se usa saldo libre de garantías asignadas, en cruzado cuenta el flotante a marca. Se rechaza una entrada sin margen o ya liquidable. Truncar cantidades hacia cero a 10⁻⁸. Registrar cada veto. Un drawdown observado del 8 %, liquidación o insolvencia congela entradas y obliga a cerrar las posiciones pendientes a la primera apertura disponible.

## Secuencia, costos y liquidaciones

1. En apertura valorar posiciones previas, contabilizar funding del instante exacto antes de salidas y entradas, comprobar liquidaciones, cerrar vencimientos y barreras y luego intentar entradas. Los pagos posteriores a la apertura afectan a las posiciones que sigan vivas tras esas órdenes. Cada pago entra una sola vez con el flujo −q × tasa × marca de pago. A falta de marca exacta usar apertura de marca del intervalo y contar el proxy. Demoras de publicación no habilitan usar tasas como variables.
2. Comisión sobre fill efectivo. Medio spread y deslizamiento empeoran el precio de referencia según el sentido de cada orden, incluidas las forzadas. En 1 h y 4 h, 5/1/1 pb por lado y 8/2/4 bajo estrés. En subhora 5/2/3 y 8/4/8. Diagnósticos separados de demora (costos base) y sin fricciones (también sin funding ni cargo de liquidación). La participación solo limita entradas. Las salidas se modelan completas, sin evidencia de profundidad.
3. Exigir mantenimiento más reserva sobre nominal de salida de un lado y cargo de liquidación (100 pb base, 150 pb adverso). Ante igualdad o déficit se liquida completamente. En aislado se compara con I + flotante + funding de esa posición, sin transferir más garantía. En cruzado se compara la suma requerida con E y se cierran todas en caso de infracción. Se registra la pérdida completa incluso si un salto agota garantías. Un déficit aislado se informa como pérdida excedente hipotética sin suponer cobertura de terceros. No se recorta un saldo negativo.
4. Apertura liquidable prevalece sobre una salida ordinaria y usa la apertura negociada. Dentro de la vela, antes de asumir un stop exitoso, probar la marca desfavorable por posición. Al combinar extremos de varios activos en cruzado, o ante incertidumbre de orden por pagos diferidos, se usa una cota conservadora y se señala indeterminación si esa cota desencadena liquidación. El cierre de estrés usa el extremo negociado desfavorable del intervalo y se fecha al completarse la barra, sin atribuir simultaneidad observada a los extremos. El número de minutos cerca del límite suma duraciones completas de barras donde la holgura adversa alcanza 1 % o menos del nominal afectado. Es un límite descriptivo. La liquidación exacta y la ausencia real de liquidación no se pueden acreditar con OHLC.
5. Conciliar con Decimal de 34 dígitos, redondeo al par, a partir de la representación decimal de las entradas validadas del panel. Saldo final menos 10.000 = bruto a referencias + funding − comisiones − spread − deslizamiento − cargo de liquidación. Tolerancia de conciliación absoluta 10⁻¹⁶ USDT. Medir drawdown desde el máximo observado de patrimonio y pérdida desde máximo sobre capital inicial. No se reinvierte entre ventanas.

## Fondeo ilustrativo

Conservar el criterio del [perfil ASD-02](../quant_terminal/discovery/futures/funded.py), evaluado sobre la propia resolución. Piso de 9.200 y pérdida diaria máxima de 400 desde el patrimonio al cierre del día UTC anterior, incluida la igualdad. Comprobar antes del objetivo de 10.800 al cierre UTC con al menos cinco días con fills. Registrar primera infracción observada. Una posible infracción intravela sin prueba suficiente vuelve indeterminado un aparente cumplimiento. Efectivo queda pendiente. Ninguna empresa identificada, probabilidad estimada ni influencia sobre el score.

## Adenda técnica de cobertura del 21 de diciembre de 2026 UTC

El preflight de 15 min encontró seis barras por activo sin transacciones. Si la barra de señal ya cerrada carece de volumen, su cuota de participación vale cero. Si falta negociación en la barra de un fill hipotético, esa ausencia se conoce recién al cierre. En ese instante el motor registra el evento y clasifica la operación como indeterminada, conserva el cálculo hipotético para conciliarlo e impide acreditar esa ejecución o aceptar la política. No reescribe una decisión de apertura con datos posteriores. La calibración horaria publicada usa volúmenes ficticios positivos.

## Fuentes y límites

Consulta del 21 de diciembre de 2026 UTC. Se tomaron de Binance los conceptos de [margen y tramos](https://www.binance.com/en/support/faq/detail/360033162192?hl=en), [patrimonio y disponibilidad](https://www.binance.com/en-BH/support/faq/detail/5d62f8be18d24544b5b6156094c16bf7), [garantías aisladas y cruzadas](https://www.binance.com/en/support/faq/detail/b3c689c1f50a44cabb3a84e663b81d93?hl=en), [marca, financiación y gastos](https://www.binance.com/en-NG/blog/futures/5845477141003990750) y [protocolo de liquidación](https://www.binance.com/en/support/faq/detail/360033525271). La simulación omite liquidación parcial, fondo de seguros, autoapalancamiento de contraparte y reconstrucción de libro. No extrapolar a ejecución real.
