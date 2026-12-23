# Codex CLI en Quant Terminal 0.34.0

**Para iniciar [ASD-07](protocolo-asd-07.md), elegí Local.** La investigación funciona sin Codex ni Internet. En Windows, el 23 de diciembre de 2026 UTC, la versión instalada fue [codex-cli 0.173.0](https://github.com/openai/codex/releases/tag/rust-v0.173.0). La automatización y la prueba de conexión quedaron bloqueadas. Esta verificación realizó cero consultas de inferencia, compras y cambios de configuración.

| Comprobación | Evidencia | Resultado |
|---|---|---|
| Compatibilidad básica | La ayuda de `exec` reconoce JSONL, esquema, salida final, modo efímero, omisión de configuración de usuario, carpeta fuera de Git y lectura | Compatible |
| Aislamiento | La vista previa local todavía ofrece 11 herramientas, entre ellas `functions.exec` y `collaboration.spawn_agent` | Sin acreditar |
| Gasto adicional cero | No se encontró una restricción oficial de esta versión que limite una ejecución a la cuota incluida | Sin acreditar |
| Autenticación | [0.33.0](codex-cli-033.md) informó una sesión ChatGPT. En esta revisión se omitió la consulta de autenticación | Sin verificar |

## Qué se verificó sin inferencia

El [adaptador](../quant_terminal/discovery/lab/codex.py) consulta `--version`, `--help` y `exec --help`. Solo para la versión revisada inspecciona además la [vista previa de entrada](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/cli/src/main.rs#L2040-L2144) mediante `debug prompt-input` con un texto ficticio. La carpeta de trabajo, `CODEX_HOME` y las variables de perfil apuntan al directorio temporal. Se excluyen las claves del entorno, se pide almacenamiento efímero de autenticación y se restringen búsqueda web, documentos del proyecto, comandos, extensiones y delegación. Se leen únicamente los nombres declarados en `additional_tools` para el diagnóstico. Las menciones dentro del texto y una lista vacía carecen de valor probatorio sobre permisos efectivos.

El [código de login status de 0.173.0](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/cli/src/login.rs#L484-L548) carga la autenticación y en el caso de una clave API puede recuperar su valor. Se evitó ese paso. Tampoco se consultaron cuentas, saldos o cuotas. [Autenticación oficial](https://learn.chatgpt.com/docs/auth) y [opciones de configuración](https://learn.chatgpt.com/docs/config-file/config-reference).

### Aislamiento

La [ejecución no interactiva](https://learn.chatgpt.com/docs/non-interactive-mode) permite un proceso dedicado fuera de Git con entrada por stdin, `--ephemeral`, `--ignore-user-config`, `--json`, `--output-schema` y `--output-last-message`. El esquema limita la forma de la respuesta. Los permisos de lectura y las herramientas se rigen por controles independientes. [Opciones de exec en 0.173.0](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/exec/src/cli.rs).

Con `read-only` todavía pueden leerse archivos permitidos. La política de aprobaciones regula las solicitudes de permiso. En [Windows](https://learn.chatgpt.com/docs/windows/windows-sandbox) la implementación elegida por el equipo también importa. MXC y los modos heredados tienen capacidades diferentes. El modo heredado sin elevación carece de exclusiones de lectura. No se cambió el sandbox ni se instalaron componentes. [Permisos y aprobaciones](https://learn.chatgpt.com/docs/agent-approvals-security).

Se evaluó además el [App Server oficial](https://learn.chatgpt.com/docs/app-server). La configuración experimental de herramientas dinámicas permite añadir herramientas. No acredita por sí sola la ausencia de las integradas. No se inició ningún servicio. Una carpeta temporal, una instrucción escrita o la inspección posterior de eventos tampoco certifican que el modelo solo pueda ver el paquete autorizado.

### Gasto adicional

Según la [tarifa de OpenAI para Plus, Pro y Business](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business), cuando se agota la cuota incluida Codex puede consumir automáticamente créditos existentes en Plus y Pro. En Business puede intervenir el saldo compartido sujeto al límite del espacio. Otros planes pueden tener condiciones de facturación distintas. La autenticación por API tiene [tarificación separada](https://learn.chatgpt.com/docs/pricing) y queda excluida.

Una lectura de [límites de cuenta](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/app-server-protocol/src/protocol/v2/account.rs#L327-L351) describe el estado de la cuota. No se encontró en `codex exec` un compromiso vinculante para toda la solicitud que impida pasar a créditos o cargos de pago. Incluso una sola consulta podría exceder lo incluido. No se depende de estimaciones de tokens, de que estén desactivadas las recargas ni de un consentimiento para gastar.

## Cómo funcionan los tres caminos

1. **Local.** El motor calcula, valida y conserva los resultados. Cuando falta una garantía, las consultas efectivas quedan en cero y el trabajo local sigue disponible.
2. **Manual.** En **Crear estrategia → Texto** prepará el paquete y revisalo antes de compartirlo. La preparación y validación son locales. Lo que decidas enviar por tu cuenta queda sujeto a la privacidad y la tarifa del destino. El filtro detecta algunas fechas exteriores o reservadas, rutas, correos y claves. Revisá siempre el texto libre. La respuesta requiere `review`, `missing` y hasta cinco estrategias expresadas como cadenas JSON en `strategies`. Con faltantes se requiere una lista vacía de estrategias. Cada regla pasa la validación estructural y semántica local. La interpretación por sí sola no ejecuta la estrategia.
3. **Automático condicionado.** El adaptador vuelve a exigir compatibilidad, sesión ChatGPT, consentimiento expreso y ambas garantías independientes antes del envío. En 0.34.0 ninguna versión tiene estas garantías acreditadas. Instalar otra versión no lo habilita automáticamente. Solo se probó el transporte con un proveedor simulado.

Para habilitar una versión futura hacen falta dos evidencias verificables antes del envío.

- **Aislamiento.** Un contrato oficial de la versión y una prueba independiente, con archivos señuelo ficticios fuera de la carpeta, que acrediten entrada limitada al paquete, sin lectura del repositorio, perfil o reservas ni herramientas, conectores, navegación, comandos o delegación. La autenticación de ChatGPT debe poder comprobarse sin trasladar credenciales al paquete.
- **Gasto.** Una garantía oficial, aplicable al plan, modelo y solicitud completos, que rechace o detenga la operación al agotarse la cuota incluida antes de consumir créditos o generar cargos. Habría que comprobar el rechazo por falta de cuota en un entorno de prueba sin facturación, incluso ante solicitudes concurrentes.

**Prueba real mínima, pendiente de autorización y garantías.** La acción de conexión está separada de la campaña. Requiere autorización específica, una sola solicitud ficticia sobre datos faltantes, plazo de 45 segundos, entrada de hasta 12.000 bytes y salida de hasta 65.536 bytes, sin reintento. Se debe detener ante una garantía ausente, actividad de herramientas, telemetría incompleta, error de cuota o salida inválida. En esta revisión se mantuvo suspendida.

## Paquetes y registro

Los límites por campaña son 0 consultas en Local, hasta 5 en Económico, 12 en Equilibrado, 25 en Deep Research y de 0 a 25 en Personalizado. Son máximos, fallos incluidos. El diario registra la huella y el cargo antes de la invocación. Un fallo suspende las consultas y preserva el trabajo local. Se distinguen la estimación de entrada por cada cuatro bytes y los tokens observados en el evento final. Las partes de caché o razonamiento no vuelven a sumarse al total. No se calcula un porcentaje de cuota.

El paquete automático reúne el contrato, un ejemplo compatible con el dominio autorizado, los indicadores, el presupuesto y una muestra ordenada de resultados interiores, con costos adversos, caídas, cierres, incertidumbre, variables, motivos y controles. El tamaño se mide en bytes UTF-8. Se excluyen velas, código, diarios, bases, notas, nombres privados y resultados exteriores. El intercambio manual usa el mismo contrato y permite incorporar la idea revisada por el titular.

En la [prueba sintética](../tests/test_lab_codex.py) de 100 filas homogéneas con un ejemplo de persistencia de 1 h se pasó de 22.491 a 4.011 bytes de JSON canónico, conservando el recuento de los 100 motivos de descarte. El tamaño varía con la muestra. Si el contenido mínimo no cabe, se mantiene la ejecución local. Los ensayos también cubren consentimiento insuficiente, falta de una de las dos garantías, credenciales ausentes, tiempos de espera, cuotas, datos personales, eventos incompatibles y respuestas inválidas. El intercambio manual se verificó en un perfil temporal sin iniciar campañas.
