# Agente IA · Guía de uso de Quant Terminal 0.26.0

**Podés probarlo sin datos, sin conexión y sin una cuenta financiera.** La simulación funciona en tu equipo. En ningún momento se envían órdenes a un mercado. No necesitás dejar abiertos ChatGPT, Codex, una consola ni un navegador externo.

## Tu primera sesión

1. Si recibiste el ZIP, usá **Extraer todo**. Conservá juntos `QuantTerminal.exe` y `_internal`. Abrí **QuantTerminal.exe** con doble clic. En la copia del proyecto está en `dist\QuantTerminal\`.
2. Elegí **Agente IA** en la bienvenida, en Inicio o en el menú lateral. Verificá que el selector diga **Demostración**.
3. Dejá **Canal de Donchian · reglas**, **Mixto** y **1 min/s**. La vista previa muestra 72 minutos sintéticos por mercado. El reloj de precios comienza el 1 de enero del año 2000. La hora de creación de la sesión sí corresponde al día real, en UTC.
4. Pulsá **Iniciar**. Cada minuto ficticio el agente procesa BTC, ETH, NEAR, AVAX y LINK contra USDT. El contador de la cabecera mide tiempo activo real. El ritmo es un máximo de reproducción. En una máquina ocupada puede ser menor.
5. Abrí una fila de **Actividad del agente**. Leé **¿Por qué tomó esta decisión?**. El desplegable **Gráfico hasta la decisión** se corta en el último minuto disponible entonces. En **Avanzado** se despliegan también los valores numéricos.
6. En **Posiciones** podés seguir el precio de entrada, la marca actual, la cantidad, los costos, el tiempo y el riesgo restante. En **Historial** elegí **Ver operación** para ver el recorrido completo hasta el cierre. Desde ahí también podés volver a la explicación inicial.
7. Pulsá **Detener** cuando termines. En **Sesiones** podés recuperar la demostración después de cerrar la aplicación.

![Panel de demostración con una posición virtual abierta](quant-terminal/agente/abierta.png)

Que el agente siga esperando es un resultado válido. El número de operaciones depende del escenario y de los límites. No existe un mínimo diario.

## Qué significa cada estado

| En pantalla | Registro | Qué ocurrió |
|---|---|---|
| Espera | `WAIT` | Se inició el reloj o no se cumplieron las condiciones de entrada. |
| Seguimiento | `WATCH` | El precio se acercó al borde del rango, hay una espera por latencia o se reanudó la sesión. |
| Propuesta · Largo o Corto | `ENTER_LONG` o `ENTER_SHORT` con fase `signal` | Se detectó una condición y pasó el primer control. Aún falta una apertura válida. |
| Entrada | La misma dirección con fase `fill` | Se comprobó otra vez la cuenta y se simuló una ejecución con costos. |
| Mantiene | `HOLD` | Hay una posición bajo gestión, una financiación registrada o una salida pendiente de liquidez. |
| Cierre | `EXIT` | Se registró una salida con su precio, motivo y resultado neto. |
| Rechazo | `REJECT` | Un control impidió la acción. Una salida sin liquidez puede quedar pendiente. |
| Pausa o fin | `PAUSE` | Se congeló el reloj o terminó la sesión. El motivo indica si fue una acción manual, un límite o un error. |

Una propuesta y su ejecución comparten identificador. **Contá los cierres en Historial** si querés saber cuántas operaciones se completaron. El diario registra también intentos y cambios de estado.

## Dos motores para probar

**Canal de Donchian** usa una regla determinista. Compara el último cierre con los extremos de las 20 velas anteriores. Un cierre más alto que el máximo puede proponer una compra virtual. Uno más bajo que el mínimo puede proponer una posición corta. Un largo gana en bruto si el precio sube desde la referencia. Un corto gana en bruto si baja.

**Regresión logística** es el modelo de aprendizaje automático local. Usa las variaciones a uno y tres minutos para estimar si el próximo cierre de un minuto será superior al actual. Propone un largo a partir del 65 % y un corto hasta el 35 %. En el intervalo intermedio espera. Se ajusta, calibra y comprueba con tres muestras sintéticas separadas. Los pesos quedan fijos. **La probabilidad corresponde a una subida de un minuto.** Una operación con costos, stop y otro horizonte puede perder aunque el pronóstico de ese minuto acierte.

En la vista previa, **Cómo toma decisiones** muestra los grupos de calibración y el error Brier. Una fila con pocos ejemplos dice muy poco. Los dos motores usan las mismas comprobaciones económicas y de riesgo. No se entrenan con tus operaciones ni con archivos históricos.

## Leer el panel

- **Cuenta virtual.** El capital inicial es de 10.000 USDT ficticios, modificable. La equity suma al capital los resultados realizados y abiertos. El disponible resta la exposición nominal actual. La caída mide la distancia porcentual al máximo alcanzado.
- **Velas.** Elegí una tarjeta de mercado para fijar ese gráfico. Usá la rueda o los botones de zoom, arrastrá el gráfico o usá las flechas. El botón de ajuste vuelve al último cierre. Las velas de un minuto permiten activar EMA, VWAP y volumen. En escalas mayores se representa el volumen agregado.
- **Marcas.** Los triángulos azules indican entradas y los rombos amarillos, salidas. La posición activa muestra su entrada, el stop y el objetivo. Una apertura con salto puede generar una pérdida superior a la prevista.
- **Análisis.** El cuadro congela una instantánea para leerla. Cada fila corresponde a una escala. El avance de la próxima vela se indica en minutos. Si todavía no hubo un cierre completo aparece un aviso. Los indicadores describen precios y volumen. La lista de indicadores calculados es más amplia que las entradas de cada política.
- **Actividad.** Los eventos más recientes se ven arriba. Al leer filas anteriores podés usar **Ver recientes**. El diario completo permanece disponible aunque la reproducción avance más rápido que la actualización visual.
- **Ayuda.** Pulsá una palabra subrayada o abrí el glosario con **F1**. En **Configuración** podés cambiar tema, animaciones, contraste y tamaño de texto. La aplicación respeta la reducción de movimiento del sistema.

## Configuración y protecciones

Antes de iniciar podés cambiar el escenario, la semilla, el ritmo, el capital, los costos, la latencia y los límites. Cada inicio genera una sesión distinta. Para reproducir los primeros minutos de otra sesión, copiá la misma configuración, versión y semilla. Compará cortes del reloj ficticio. La duración de un clic no es reproducible.

### Valores de la primera demostración

| Grupo | Valores iniciales |
|---|---|
| Escenario y reloj | Mixto, semilla 26, 1 minuto simulado por segundo. También hay ritmos de 4, 12 y 30. |
| Capital y tamaño | 10.000 USDT virtuales. Cada intento toma el 10 % del menor valor entre capital inicial y equity actual. |
| Riesgo | 0,5 % por posición, 3 % de pérdida diaria y 8 % de caída desde el máximo. |
| Concentración | Hasta tres posiciones, una por activo, 60 % de exposición total, 20 % por activo y 25 % en un mismo sentido. |
| Salidas | Stop a 60 pb de la referencia, objetivo a 110 pb y duración de 18 minutos. Si se tocan ambos límites en una vela, se aplica el stop. |
| Costos | Por lado, 4 pb de comisión y 1 pb de deslizamiento. El spread total de 2 pb se reparte por igual entre entrada y salida. La financiación sintética es de 1 pb cada ocho horas. |
| Ejecución y errores | Primera apertura posterior, sin latencia adicional. Un fallo técnico puede pausar la sesión desde el primer error. |

### Ejercicios con el agente

| Para comprobar | Ejercicio sintético |
|---|---|
| Inactividad | Elegí **Sin movimiento**. Revisá las esperas en Diario. |
| Rechazos | En **Configurar**, probá 100 pb de comisión por lado con los demás valores iniciales. El costo puede invalidar la entrada. |
| Gestión de riesgo | Reducí el límite de posiciones simultáneas a una. Consultá los rechazos si coinciden varias propuestas. |
| Modelo local | Elegí **Regresión logística**. Revisá la probabilidad y las dos variables al abrir una propuesta o espera. |

Son ejercicios de software. Ningún valor predeterminado es una recomendación. **Valores iniciales** recupera la configuración de ejemplo antes de aplicarla. Cien puntos básicos equivalen al 1 %.

El riesgo por posición estima la pérdida al stop con costos. La exposición se limita por activo, por cartera y por dirección. Los costos de abrir reducen la equity. Si fijás un tamaño del 10 % con un límite por activo también del 10 %, la comisión puede llevar la exposición por encima del límite y provocar un rechazo. Agrupar las posiciones del mismo sentido es una aproximación conservadora de concentración. El sistema también limita la pérdida diaria, la caída desde el máximo, el número de posiciones y el tiempo abierto. El día cambia a medianoche UTC. Los límites de entrada no garantizan un precio de salida.

**Beneficio potencial** supone llegar al objetivo y poder ejecutar. **Beneficio esperado** queda sin estimar. **Media por cierre** resume los resultados observados en la sesión y no anticipa el resultado de la próxima posición.

## Pausar, minimizar, cerrar y recuperar

- **Pausar** conserva las posiciones y las entradas pendientes, sin avanzar el tiempo simulado. **Reanudar** continúa la misma sesión si los límites lo permiten. Si una protección lo impide, detené la sesión y revisá el motivo.
- **Minimizar** mantiene el motor activo. Podés usar otras aplicaciones. Si Windows suspende el equipo o se cierra el proceso, el agente no trabaja durante ese intervalo. No se instala un servicio ni se inicia con Windows.
- **Detener** bloquea entradas nuevas, cancela propuestas pendientes e intenta cerrar cada posición a la última marca válida con costos. La falta de liquidez puede dejar alguna congelada. También podés detener el agente desde la barra superior de las demás secciones.
- **Cerrar la ventana** con el agente activo o pausado ofrece confirmar la parada o cancelar la salida. Una sesión interrumpida inesperadamente conserva solo los cortes confirmados. Se puede revisar sin reanudarla. Una sesión nueva comienza con saldo y posiciones independientes.

## Diario, archivos y resultados

**Diario** permite filtrar rechazos y paginar registros. **Verificar** comprueba la secuencia y su cadena SHA-256. **CSV** crea una fila por evento. Para conciliar el resultado realizado, sumá `net` de las filas `EXIT`. Cada cierre aporta su resultado una sola vez, incluso si la posición duró una vela. **JSON** conserva los cortes completos con configuración, cuenta, contextos y operaciones. Cada exportación crea un archivo nuevo y muestra su ruta. Las exportaciones de sesiones extensas pueden ocupar bastante más que el diario comprimido.

Los datos están en `%LOCALAPPDATA%\QuantTerminal\agente\agent.sqlite3` y las copias en `agente\exportaciones`. No edites la base ni borres sus archivos auxiliares. Para respaldarla, cerrá Quant Terminal antes de copiar la carpeta completa. Restablecer las preferencias de la ventana no borra el diario. Si una sesión no supera la comprobación de integridad, conservá el original y revisá una copia.

**Resultados** muestra una sola sesión. La curva y el PnL total incluyen la valoración de posiciones abiertas. Aciertos, ganancias, pérdidas, rachas y duración media usan cierres. Una raya indica que falta la muestra o que el denominador no permite calcular la métrica. Los rechazos cuentan eventos y pueden incluir reintentos. Revisá siempre la cantidad de cierres y los costos. Una sesión positiva no demuestra una ventaja económica.

## Modalidades y conexión

- **Demostración** genera precios ficticios. Funciona completamente sin red. No lee históricos de mercado. La semilla controla la reproducción del escenario.
- **Observador** comparte el Monitor en vivo. Antes de conectarse muestra destino, duración y límites de una captura pública de BTC y ETH. Solo comienza con autorización en la ventana. Podés elegir 30 o 60 segundos. Los otros tres activos quedan sin cobertura. Si se pierde el reloj, la sincronía o la cobertura bilateral se ocultan los datos afectados. La tasa publicada de funding es indicativa. Las órdenes visibles no demuestran una intención ni una ejecución.
- **Paper Trading** sobre mercados reales sigue pendiente de habilitación científica. No hay un botón para levantar la restricción. Una hipótesis elegible, un protocolo prospectivo autorizado y datos de calidad suficiente serían requisitos previos para desarrollar esa evaluación.

[Arquitectura y supuestos](ai-trader-architecture.md) · [Comprobaciones y limitaciones](ai-trader-validation.md) · [Guía general](quant-terminal-user-guide.md)
