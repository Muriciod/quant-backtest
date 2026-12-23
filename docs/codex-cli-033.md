# Codex CLI, seguridad y presupuesto

## Resultado de la comprobación local

El 23 de diciembre de 2026 se consultaron `codex --version`, `codex --help`, `codex exec --help` y `codex login status`. La instalación examinada fue codex-cli 0.173.0 con sesión ChatGPT. Se reconocieron ejecución no interactiva, salida JSONL, esquema, último mensaje, modelo, modo efímero, omisión de la configuración de usuario, ejecución fuera de Git y sandbox de lectura. [Ejecución no interactiva](https://developers.openai.com/codex/noninteractive/), [referencia CLI](https://developers.openai.com/codex/cli/reference/) y [configuración oficial](https://developers.openai.com/codex/config-reference/).

En Windows se busca el binario del paquete oficial y después las entradas absolutas del PATH. Se excluyen el directorio de trabajo, las redirecciones, las rutas de red y las unidades que [GetDriveTypeW de Windows](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getdrivetypew) no identifique como fijas. Esto evita seleccionar por accidente un archivo homónimo situado junto a un paquete extraído. La ruta por sí sola no certifica al editor del binario.

Hay dos límites independientes.

- La ayuda de esta versión no contiene una opción que acredite la eliminación total de herramientas. La vista previa local `debug prompt-input` en una carpeta temporal, con configuración aislada y capacidades deshabilitadas, aún ofrece ejecución de comandos, parches, subagentes y acceso a recursos MCP. Solo lectura no impide leer documentos. Se bloqueó la participación automática, incluida la prueba de conexión. No hubo solicitudes reales de inferencia. Tampoco se certificó otro modelo o versión.
- La [información de consumo de OpenAI](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business) distingue uso incluido y créditos. La CLI verificada no expone un tope por ejecución de solo cuota incluida. La protección estricta usa únicamente cálculo local. La aplicación no compra créditos ni accede a facturación. No solicita tokens, cookies o claves, no modifica archivos globales y no usa endpoints privados.

En **Research Lab → Codex** se ve la comprobación del ejecutable local. Si falta, se puede instalar por separado siguiendo la [guía oficial](https://developers.openai.com/codex/cli/). No se realiza una instalación global desde la aplicación. Una cuenta API o un estado de autenticación desconocido no son compatibles con este canal. La confirmación sobre créditos no suple las garantías de aislamiento. Los perfiles Económico, Equilibrado, Deep Research y Personalizado conservan el modo local efectivo y cero consultas cuando hay un bloqueo.

## Transporte y pruebas

El adaptador solo acepta una futura superficie que anuncie desactivación completa de herramientas y presente una lista vacía en la comprobación. La capacidad hipotética `--no-tools` se probó con un proveedor simulado. Su detección no constituye una promesa de compatibilidad futura. El adaptador genera el esquema en una carpeta temporal, pasa texto por entrada estándar, fuerza sesión ChatGPT, omite configuración de usuario, descarta variables de autenticación de entorno, exige lectura y ejecución efímera, bloquea navegación, comandos, plugins y delegación, y comprueba la actividad y respuesta. No ejecuta contenido generado. El máximo de respuesta aceptada es 65.536 bytes, con hasta cinco estrategias JSON y validación semántica local. Si faltan parámetros la interpretación debe devolver una lista de faltantes sin estrategia. La interpretación se revisa antes de incorporarla. El formulario de conexión contempla una única invocación consentida, separada de una campaña y sujeta a las mismas restricciones.

En modo manual se puede copiar la solicitud desde **Crear estrategia → Texto → Preparar consulta manual** y validar una respuesta estructurada sin usar el CLI. Revisá las ideas personales antes de compartirlas. El intercambio manual no da acceso a bases ni habilita herramientas. El modo local nativo no necesita ninguna de esas operaciones.

## Contabilidad

| Perfil | Máximo de llamadas si existe compatibilidad y consentimiento |
|---|---:|
| Local | 0 |
| Económico | 5 |
| Equilibrado | 12 |
| Deep Research | 25 |
| Personalizado | 0–25 |

Los cargos son previos a cada invocación e incluyen fallos. Se usan lotes de hipótesis y revisiones separadas por al menos 64 resultados acumulados por consulta. Los presupuestos incluyen segundos activos, CPU de cálculo, memoria, almacenamiento, ensayos y contexto de entrada entre 4.096 y 65.536 bytes. Se estima la entrada con cuatro bytes por token, separada de las cifras de uso observadas en eventos de la CLI. El modelo y el proveedor pueden usar una tokenización distinta. Sin medición oficial de cuota restante. No se infieren porcentajes de suscripción.

Se registra la huella de la solicitud y se conserva la respuesta válida en el diario. No se repite una solicitud registrada. El contexto automático conserva recuentos, resultados positivos y negativos, controles, costos adversos, drawdown, incertidumbre y motivos de descarte. Excluye nombres humanos y texto del editor, velas, SQLite, rutas, reservas y exteriores. El ensayo con 100 registros sintéticos homogéneos pasó de 20.791 a 3.863 bytes, con los 100 motivos de descarte y ninguna nota privada. El tamaño real depende de la diversidad de los registros. Una compresión insuficiente activa continuidad local.

Un fallo de cuota, tiempo, aislamiento o validación suspende las llamadas sin reintentos automáticos. Se conservan el diario y el trabajo local. La reanudación desde la ventana es local por defecto. No se cambian las reglas, el universo, los presupuestos ni las decisiones congeladas al cambiar de canal. El ZIP compacto conserva evidencia operativa sin texto libre de estrategias privadas. El ZIP privado contiene también el detalle de las operaciones y propuestas. Ninguno debe subirse al repositorio.
