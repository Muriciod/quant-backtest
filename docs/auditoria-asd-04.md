# ASD-04 · Revisión de FE07A4AB

21 de diciembre de 2026 UTC. Base 8467526 en main. Leí el informe privado, el resumen, las tres cuentas y la cola sintética, sin volver a simular reglas. Se verificaron los 22 archivos de SHA256SUMS, la igualdad byte a byte de receta, métodos y calibración con Git, la cadena SQLite de 224.516 eventos y sus cargas, la huella del manifiesto y el orden de despachos y cierres con Journal.load, campaign.verify y fingerprint. El diario ocupa 537.030.656 bytes. No se distribuyen el diario, la exportación ni el RAR, que no se necesitó verificar.

## Recuento independiente

El CSV da 108.000 pares configuración y corte, 48.419 números de regla distintos, 55.537 evaluaciones completas, 52.463 podas y 1.066 elegibles. Completaron tres cortes 9.722 reglas. Ninguna fue elegible en los tres. Hubo 408 elegibles de expansión, 235 de continuación, 194 de contexto, 123 de reversión y 106 de actividad/marca. Registro de cómputo de 10.109 ajustes, 28.233.665 predicciones calculadas, 207.182 aciertos de caché, 15.666,78 s de pared activa y 3.543,54 MiB de pico. El benchmark ficticio [anterior](../results/discovery-0.30.0/benchmark.json) de 720 pares no dimensiona la subhora.

La [regla anterior](protocolo-asd-04.md) pedía seis cierres y tres días en cada interior, 30 cierres y diez días en conjunto, consistencia, límites de concentración y score positivo tras estrés. La poda temprana por una infracción necesaria excluye señales raras. Primer veto por recuento en 61.995 filas, neto en 30.061, score en 5.936, adverso en 5.132, riesgo en 1.797, consistencia en 866, días en 794, concentración en 209, cantidad agrupada en 125, dependencia en 15 y días agrupados en cuatro. Los motivos se solapan si se examinan después del primero.

| Cuenta 2022 | Regla | Cierres | Base USDT | Adverso USDT | DD |
|---|---:|---:|---:|---:|---:|
| Ene–abr |39389|73|−7,10|−32,16|0,76 %|
| May–ago |27595|458|−365,40|−475,17|5,44 %|
| Sep–dic |48508|515|−310,86|−526,92|3,81 %|

Suma decimal de 1.046 cierres, −683,35 USDT. Rendimiento medio −2,28 % en cuentas separadas de 10.000. Media bruta −1,05 %. Largos 705 y −737,52 USDT. Cortos 341 y +54,16 USDT, −90,09 en estrés. Desglose descriptivo dependiente de las tres elecciones. Sin candidato ni justificación para favorecer un lado o activo. Se preservan las decisiones y no se evalúan descartes en exteriores.

## Capacidad de detección

Conteo de 1.800 registros adicionales, 200 semillas por caso, solo 60 ensayos por campaña adaptativa. Candidaturas V1 / V2 / adaptativa en señal Long 132 / 188 / 192, Short 138 / 183 / 190, parcial 61 / 3 / 3, ruptura de régimen 10 / 11 / 10. En parcial el oráculo fue positivo base y adverso en todos los cortes 200 veces y el adaptativo mantuvo al menos una cuenta en efectivo 161 veces. Cero de 1.000 en las cinco nulas adaptativas. La sensibilidad parcial de 1,5 % y esos falsos positivos pertenecen al diseño reducido. Quedan confundidos propuesta, actividad, poda, costo y selección. ASD-05 registra un contraste prospectivo separado.
