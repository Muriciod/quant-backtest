# Compilar Quant Terminal 0.34.0 para Windows

Si ya tenés el ejecutable, seguí la [guía de uso](quant-terminal-user-guide.md). Esta página está destinada a quien quiera reconstruirlo desde el código.

## Qué se distribuye

Una carpeta portable para Windows x64. `QuantTerminal.exe` lleva el icono y la versión del producto, solicita permisos de usuario normal y se inicia sin consola. `_internal` contiene el intérprete, SQLite, NumPy, SciPy, scikit-learn, las bibliotecas, la interfaz, el material de lectura, los dos CSV sintéticos y `avisos.txt`. `LEEME.txt` resume los primeros pasos. No se incluye el entorno de desarrollo, el código de QA, las sesiones ni la carpeta del proyecto con sus históricos. Por defecto, los datos del agente y del laboratorio se guardan por separado en `%LOCALAPPDATA%\QuantTerminal\agente` y `%LOCALAPPDATA%\QuantTerminal\discovery`.

Se necesita **Windows x64 con .NET Framework 4.6.2 o posterior y Microsoft Edge WebView2 Runtime**. Se probó en Windows 11. Si el runtime falta, usá el [instalador oficial de Microsoft](https://developer.microsoft.com/microsoft-edge/webview2/). Para un equipo sin conexión se puede llevar el instalador independiente de Evergreen. El programa comprueba los requisitos al iniciarse y no intenta instalarlos.

## Elección de interfaz

| Alternativa | Requisitos y distribución | Decisión |
|---|---|---|
| [pywebview](https://pywebview.flowrl.com/guide/installation) | [Licencia BSD de tres cláusulas](https://pypi.org/project/pywebview/). En esta compilación, WinForms, Python.NET y WebView2 del equipo. Admite [empaquetado con PyInstaller](https://pywebview.flowrl.com/guide/freezing). | Elegida. Permite usar HTML, SVG y Canvas locales, diálogos de Windows y el motor Python existente. |
| [PySide6](https://doc.qt.io/qt-6/licensing.html) | Qt ofrece licencias comerciales y abiertas. Las condiciones LGPLv3 o GPL dependen del módulo. [pyside6-deploy](https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html) usa Nuitka. | Viable para controles nativos. Reutilizar los paneles interactivos con Qt WebEngine sumaría otra distribución del navegador y sus recursos. |
| [Tkinter](https://docs.python.org/3/library/tkinter.html) | Interfaz de Python a Tcl/Tk. Requiere sus bibliotecas al distribuir. | Adecuado para formularios. Los gráficos existentes necesitarían otro visor o una reimplementación. |

La ventana carga un documento en memoria. El motor de presentación es [WebView2 del sistema](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution). La API expone una única llamada con operaciones enumeradas en `quant_terminal/service.py`. No hay servidor local, CDN, telemetría de la aplicación, ejecución de comandos en la interfaz ni cuenta. La política de contenido admite el código local identificado por un valor aleatorio por inicio y la evaluación dinámica requerida por el puente de pywebview. Bloquea conexiones del documento. Se impide la navegación externa, la descarga y la apertura de archivos libres. Los cuatro paneles HTML se contrastan con sus huellas y se abren aislados, sin acceso al origen de la ventana. El lector Markdown deshabilita HTML crudo y solo convierte referencias locales aprobadas en botones.

Se usa [PyInstaller en carpeta](https://pyinstaller.org/en/stable/operating-mode.html) con [su excepción para distribuir ejecutables](https://pyinstaller.org/en/stable/license.html). La compilación incorpora los textos de licencia de las dependencias, incluidos los [términos del SDK WebView2](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49/License). Los avisos de `proxy_tools` conservan la declaración MIT de sus metadatos y la atribución BSD al código de Werkzeug. La compilación personal no lleva firma Authenticode.

## Construcción reproducible

Usá una copia completa del repositorio de esta versión, incluido `results/research-audit-0.23.0`, `results/feasibility-0.24.0`, `docs` y `examples`. Los históricos privados no son necesarios para compilar. Trabajá en la raíz con PowerShell y CPython **3.11.8 de 64 bits**. Los comandos no activan entornos, no cambian la política de ejecución y no necesitan una cuenta financiera. La instalación de paquetes requiere acceso a un índice de Python o un repositorio local de ruedas.

```powershell
py -3.11 -m venv build\desktop
.\build\desktop\Scripts\python.exe -m pip install -r quant_terminal\requirements-build.txt
.\build\desktop\Scripts\python.exe -m pip check
$env:PYTHONPATH = (Resolve-Path src).Path
.\build\desktop\Scripts\python.exe -m quant_terminal.build
```

Versiones fijadas en [requirements-build.txt](../quant_terminal/requirements-build.txt). El proceso prepara la biblioteca offline y los avisos en `build\terminal-assets`, valida versiones, aplica [QuantTerminal.spec](../quant_terminal/QuantTerminal.spec), comprueba recursos críticos y archivos prohibidos y crea las siguientes salidas.

- `dist\QuantTerminal\QuantTerminal.exe` y sus dependencias.
- `dist\QuantTerminal-0.34.0-windows-x64.zip` con la carpeta completa.
- `dist\QuantTerminal-0.34.0-windows-x64.zip.sha256` para comprobar el ZIP concreto.

Una compilación conserva las salidas anteriores. Si ya existen, usá por ejemplo `.\build\desktop\Scripts\python.exe -m quant_terminal.build --dist build\segunda-entrega`. Extraé el ZIP nuevo antes de probarlo. La detección automática del proyecto busca junto al ejecutable y hasta dos directorios superiores. Fuera de esa ubicación elegí **Datos → Localizar carpetas**. Las marcas de tiempo de Windows y del ZIP pueden cambiar el hash entre compilaciones.

Para contrastar el ZIP local con su archivo de control, compará las dos cadenas hexadecimales.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\dist\QuantTerminal-0.34.0-windows-x64.zip
Get-Content -LiteralPath .\dist\QuantTerminal-0.34.0-windows-x64.zip.sha256
```

La marca original está en [mark.svg](../quant_terminal/ui/mark.svg). El archivo `icon.ico` de varias resoluciones ya está versionado. Para regenerarlo opcionalmente, instalá `Pillow==13.0.0` en el entorno de pruebas y ejecutá `.\.venv\Scripts\python.exe -m quant_terminal.make_icon`. La aplicación distribuida no usa Pillow.

## Pruebas y revisión de la ventana

Separá el entorno de QA del de compilación. La batería de Pytest usa pruebas sintéticas y registros versionados. La prueba de ciclo de vida sustituye el transporte del recopilador y rechaza llamadas de red.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]" pywebview==6.2.1 playwright==1.66.0
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m qa.test_live_window
.\.venv\Scripts\python.exe -m qa.native
```

### Discovery Lab

En 0.34.0 la preparación comprueba nueve recursos por SHA-256. Son el esquema de estrategias, los cuatro protocolos ASD-06, CAL-033, ASD-07 y CAL-034, el inventario y piloto de 0.33 y el preflight y piloto de 0.34. También exige los archivos de interfaz y la zona horaria de Nueva York. Solo se admiten `coverage.json` de ASD-06 y `preflight.json` de ASD-07 en las rutas exactas de los dos informes públicos y con la huella registrada de cada uno. Se excluyen NPZ, históricos, credenciales, diarios, preferencias y capturas. La biblioteca local contiene 105 documentos. [Guía de Research Lab](guia-asd-07.md).

**Destino privado opcional de ASD-07.** El perfil local puede contener `%LOCALAPPDATA%\QuantTerminal\discovery\lab\asd-07.json`, un objeto JSON con `folder` (ruta absoluta a una carpeta `QuantTerminal-ASD-07` en disco fijo, fuera del proyecto y de las carpetas sincronizadas) y `profile` (32 caracteres hexadecimales en minúscula). Creá la carpeta con acceso restringido al usuario y SYSTEM. La marca `.profile` contiene el mismo identificador ASCII sin salto de línea. La coincidencia comprueba la identidad del directorio. Los permisos de Windows protegen los archivos. Ninguno de los dos archivos se distribuye. La interfaz y las estrategias no pueden elegir esta ruta. El inicio comprueba el destino y los presupuestos antes de abrir el diario. Los estudios anteriores y CAL-034 permanecen en su ubicación original.

Para probar el investigador sin mercado ejecutá `python -m qa.lab_scale` en el entorno de pruebas. La comparación larga de uno, dos y cuatro trabajadores se encuentra en `qa.lab_scale34`. Emplea precios artificiales, requiere un perfil de QA fuera del repositorio y conserva sus salidas. El [procedimiento de integración](qa-asd-07.md) separa explícitamente los ejercicios del acceso histórico. No repitas el QA económico, el piloto único ni las campañas reservadas al reconstruir la aplicación.

En 0.32.0 la preparación contrasta comparador, receta, escenarios, evidencia del piloto y decisión antes de PyInstaller. El verificador del bundle exige los recursos CAL-032, ambos protocolos y los tres JSON de evidencia necesarios sin red. La biblioteca incorpora cinco documentos nuevos. Los diarios y ZIP personales se mantienen fuera del paquete. El [informe de aceptación](informe-0.32.0.md) identifica la compilación verificada.

Para probar el ZIP recién generado usá una carpeta externa vacía y un perfil de prueba. El siguiente ejemplo usa el nombre de destino alternativo de arriba. `qa.portable.extract` comprueba SHA-256, CRC y nombres antes de extraer. Las ventanas trabajan sin Python en PATH. La comprobación breve es la única búsqueda que se inicia. La pantalla nocturna se revisa hasta el diálogo de confirmación y se cancela antes de reservar.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
$zip = (Resolve-Path .\build\segunda-entrega\QuantTerminal-0.34.0-windows-x64.zip).Path
$qa = Join-Path $env:LOCALAPPDATA ("QuantBacktest\qa-034\" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $qa | Out-Null
& $py -c "from qa.portable import extract; from pathlib import Path; import sys; print(extract(*map(Path,sys.argv[1:])))" $zip $qa
$exe = Join-Path $qa 'QuantTerminal\QuantTerminal.exe'
& $py -m qa.lab_window --exe $exe
& $py -m qa.lab_window --exe $exe --missing
& $py -m qa.lab_recovery --exe $exe
```

`qa.lab_window` abre Research Lab con `--research` en un perfil aislado. Con históricos solo revisa el cuadro de confirmación. Con `--missing` comprueba la ausencia de Codex y de archivos de mercado en el perfil de prueba. El flujo de trabajo que sí inicia es ficticio. El segundo arranque verifica la reanudación, las exportaciones y el gráfico navegable por teclado. Las capturas y comprobaciones de resolución y escala quedan bajo `%LOCALAPPDATA%\QuantBacktest\qa-034`.

`qa.lab_window` y `qa.lab_recovery` admiten `--journal-parent` con una carpeta privada de QA existente en un disco fijo. Crean una subcarpeta nueva por perfil para verificar la letra de la unidad, la separación de los diarios y la reanudación. Nunca les pases el directorio de resultados del usuario.

`qa.lab_recovery` interrumpe solo la instancia ficticia del perfil de prueba. Verifica que los cargos persistan, que las claves terminadas no se dupliquen y que el cierre normal guarde la pausa y deje de ejecutar los procesos. La escala de 100 %, 125 % y 150 % se prueba en el WebView2 del ejecutable mediante el ajuste de la superficie de visualización. No se cambia el escalado de Windows. La [verificación de ASD-07](qa-asd-07.md) describe los alcances y límites.

`qa.cal_history --exe RUTA` es una comprobación adicional y privada del titular. Requiere el diario y ZIP originales de la primaria, lee sus huellas y prueba **Auditar** sobre copias verificadas temporales. Las capturas del recorrido ficticio quedan en el perfil local. `qa.cal_publication` reconstruye únicamente los agregados del piloto cerrado, sin volver a abrir la reserva. No ejecutar una calibración reservada para probar el empaquetado. Los recorridos históricos de versiones anteriores se documentan a continuación como referencia.

En 0.31.0 se incluyen también las tres definiciones de ASD-05 y cuatro archivos de evidencia verificados. Con un nombre de destino nuevo, comprobá el ZIP antes de cambiar de distribución. Usá `python -m qa.multi_window --exe RUTA --mode preflight` para verificar los 600 registros sin iniciar una campaña. Los modos `pause` y `continue --light --advanced` usan perfiles ficticios, ensayan el cierre y validan los ZIP de resultados. Ver [guía](multi-strategy-user-guide.md).

En 0.30.0 se verifican además los contratos de [Alpha Discovery V2](protocolo-asd-04.md), los resultados sintéticos reducidos y la elegibilidad de los 360 registros. La opción `--alpha` abre directamente la preparación del perfil histórico. No lo inicia. Para QA, `.venv\Scripts\python.exe -m qa.alpha_window etiqueta verify --exe dist\QuantTerminal\QuantTerminal.exe` comprueba la pantalla sin ejecutar una investigación. La opción `finish` con otra etiqueta prueba una demostración completa. Ver [validación](alpha-discovery-v2-validation.md).

Desde 0.29.0 se incluyen también la [receta ASD-03](../quant_terminal/discovery/adaptive/recipe.json) y la [habilitación publicada](../results/discovery-0.29.0/eligibility.json), verificadas por SHA-256. El mismo EXE sirve para la ventana, el coordinador local y el arranque de los procesos de cálculo. No se instalan servicios. Conservá la carpeta completa hasta que el coordinador haya cerrado. La [guía nocturna](guia-investigacion-nocturna.md) explica dónde se guarda cada diario y cómo salir.

Para verificar el ejecutable en un perfil nuevo, elegí etiquetas de QA sin uso previo. La primera orden comprueba el manifiesto local sin iniciar una campaña. Las otras dos usan exclusivamente un ejercicio ficticio y revisan su informe. Las capturas opcionales quedan fuera del proyecto. Ver [validación técnica](validacion-tecnica-0.29.0.md).

```powershell
$exe = ".\dist\QuantTerminal\QuantTerminal.exe"
.\.venv\Scripts\python.exe -m qa.night local-01 verify --exe $exe
.\.venv\Scripts\python.exe -m qa.night local-02 finish --profile intensive --exe $exe
.\.venv\Scripts\python.exe -m qa.night local-02 report --matrix --exe $exe
```

### Compatibilidad con los recorridos anteriores

Para 0.28.0 se incluye la receta registrada de perpetuos y el [informe agregado de ASD-02](../results/discovery-0.28.0/summary.json). La compilación compara ambos SHA-256 con los valores esperados. El ZIP permite nuevos ejercicios ficticios, consulta local y, solo si el usuario lo pide y conserva los originales íntegros fuera del proyecto, la reproducción fija. No contiene el adquirente de históricos, los archivos de mercado ni los diarios de la campaña. La ubicación fija para la reproducción se explica en la [guía de uso](quant-terminal-user-guide.md).

Conservá el ZIP y su archivo de control en la misma carpeta que la distribución descomprimida. Los recorridos de futuros se ejecutan sobre precios artificiales y el resumen público ya calculado. Solo comprueban el diálogo de reproducción cuando hay datos disponibles. El perfil de prueba no acepta ese diálogo. La matriz emula 1366×768 y 1920×1080 a 100 %, 125 % y 150 %. Usá subcarpetas nuevas.

```powershell
$qa = "$HOME\QuantBacktest\QuantTerminal-QA\0.28.0"
$exe = ".\dist\QuantTerminal\QuantTerminal.exe"
$archivo = ".\dist\QuantTerminal-0.28.0-windows-x64.zip"
.\.venv\Scripts\python.exe -m qa.futures "$qa\futuros-simple" --exe $exe --matrix
.\.venv\Scripts\python.exe -m qa.futures "$qa\futuros-avanzado" --exe $exe --matrix --advanced
.\.venv\Scripts\python.exe -m qa.futures "$qa\futuros-claro" --exe $exe --matrix --light
.\.venv\Scripts\python.exe -m qa.futures "$qa\futuros-accesible" --exe $exe --matrix --light --advanced --accessible
.\.venv\Scripts\python.exe -m qa.futures_window "$qa\zip-futuros" --archive $archivo
```

`qa.futures_window` compara cada archivo con el ZIP antes de iniciar la copia extraída. La abre con la acción predeterminada de Windows y prueba el ciclo de trabajo con un perfil temporal, sin Python en PATH. Minimiza, restaura, cierra, interrumpe la instancia de prueba, recupera, repite y cancela. Comprueba las vistas también sin originales, incluido el acceso a la guía, y al final altera el informe y la receta **solo en la extracción temporal**. Comprueba que la ventana rechaza el informe y el arranque se detiene con instrucciones para recuperar la carpeta completa si falla la integridad de la receta. La carpeta distribuida y las versiones anteriores se conservan.

### Regresión de contado

La receta usa `multiprocessing.freeze_support()` antes de importar la interfaz. Cada hijo usa el mismo EXE. La construcción comprueba la inclusión del árbol compilado, BLAS, la interfaz y las DLL de SQLite. Del directorio de scikit-learn conserva extensiones nativas, bibliotecas de Windows, recursos de presentación y licencias. El hook de origen también arrastra ejemplos de OpenML y código de compilación que aquí se excluyen. Se conservan los avisos de terceros. El verificador sigue rechazando otros CSV, comprimidos, diarios y preferencias.

El recorrido crea un perfil temporal vacío, usa exclusivamente datos inventados y rechaza destinos existentes. En la variante sin `--exe` corre el código fuente. Usá carpetas de salida fuera de Git y de OneDrive.

```powershell
$qa = "$HOME\QuantBacktest\QuantTerminal-QA\0.28.0"
$exe = ".\dist\QuantTerminal\QuantTerminal.exe"
.\.venv\Scripts\python.exe -m qa.discovery "$qa\simple" --exe $exe --matrix
.\.venv\Scripts\python.exe -m qa.discovery "$qa\avanzado" --exe $exe --matrix --advanced
.\.venv\Scripts\python.exe -m qa.discovery "$qa\claro" --exe $exe --matrix --light
.\.venv\Scripts\python.exe -m qa.discovery "$qa\claro-avanzado" --exe $exe --matrix --light --advanced
.\.venv\Scripts\python.exe -m qa.discovery "$qa\accesible" --exe $exe --matrix --accessible --advanced --scale 1.5
.\.venv\Scripts\python.exe -m qa.discovery_window .\dist\QuantTerminal-0.28.0-windows-x64.zip "$qa\recuperacion"
```

`qa.discovery_window` comprueba la huella y los miembros del ZIP antes de extraerlos en una carpeta temporal con espacios y acentos. Usa la [acción de apertura predeterminada de Windows](https://docs.python.org/3.11/library/os.html#os.startfile) para el arranque sin depuración. En otras instancias comprueba la minimización, la confirmación del cierre, la interrupción deliberada de su propia ventana, el fin de sus hijos, la recuperación y la igualdad de cada detalle al repetir. Todo el recorrido usa perfiles temporales y presupuestos finitos.

### Agente y compatibilidad

Los recorridos del agente utilizan perfiles efímeros. El observador usa transporte de prueba. El ensayo largo omite las esperas de la interfaz, reconcilia cada minuto y deja un resumen. Repetilo en otro destino y compará el campo `decisions_and_account` por caso. `--legacy` admite la copia preservada de 0.25.0 o 0.26.0 para comprobar que sobreviven tema e interfaz. Se puede omitir si no está disponible.

```powershell
$qa = "$HOME\QuantBacktest\QuantTerminal-QA\0.28.0"
$exe = ".\dist\QuantTerminal\QuantTerminal.exe"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle integration --scales --output "$qa\integration"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle visual --scales --output "$qa\visual"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle integration --scales --accessible --output "$qa\integracion-accesible"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle visual --scales --accessible --output "$qa\accesible"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle archive --scales --output "$qa\diario"
.\.venv\Scripts\python.exe -m qa.agent --exe $exe --cycle archive --scales --accessible --output "$qa\diario-accesible"
.\.venv\Scripts\python.exe -m qa.agent_window --exe $exe --legacy .\dist\QuantTerminal-0.26.0\QuantTerminal.exe --output "$qa\ventana"
.\.venv\Scripts\python.exe -m qa.agent_observer --output "$qa\observador"
.\.venv\Scripts\python.exe -m qa.agent_stress --output "$qa\estabilidad"
```

`--cycle archive` prepara un día sintético en el perfil temporal y verifica desde la ventana la lectura, la paginación, las exportaciones y el rechazo de una entrada por su costo al abrir. `qa.agent_window` interrumpe deliberadamente una instancia creada en un perfil temporal y comprueba la recuperación en otra. Se verifica el ejecutable desde un directorio separado y con solo Windows y System32 en PATH. Consultá la [validación del agente](ai-trader-validation.md) para distinguir las mediciones del motor de las de la ventana.

Los siguientes recorridos históricos de 0.26.0 quedan fuera de la verificación de Discovery Lab. Están preparados para el equipo que tiene las fuentes originales anteriores a 2025. Requieren los datos de minutos, interés abierto y los dos visores locales que se describen en la [guía](quant-terminal-user-guide.md). No descargan mercado. La prueba portable necesita el ZIP y su huella. La revisión interactiva y las capturas esperan el ejecutable en `dist`.

```powershell
.\.venv\Scripts\python.exe -m qa.portable dist\QuantTerminal-0.28.0-windows-x64.zip
.\.venv\Scripts\python.exe -m qa.exercise
.\.venv\Scripts\python.exe -m qa.coverage
.\.venv\Scripts\python.exe -m qa.review --all --extra --output "$HOME\QuantBacktest\QuantTerminal-QA\0.28.0\revision"
.\.venv\Scripts\python.exe -m qa.review --all --accessible --output "$HOME\QuantBacktest\QuantTerminal-QA\0.28.0\accesibilidad"
```

`qa.native` inicia el EXE sin depuración, comprueba ventana, procesos y puertos TCP en escucha y envía el cierre normal. Los demás recorridos conectan Playwright al control WebView2 del proceso de prueba usando temporalmente un puerto de depuración de bucle local y un perfil separado. No se inicia un navegador adicional. El binario de uso normal no habilita este puerto.

`qa.review` captura el contenido de la **ventana real** a tres resoluciones y tres escalas mediante emulación de métricas del control. Escribe PNG en píxeles CSS y `dimensiones.json` con tamaños lógicos, densidad, lienzos, controles recortados y etiquetas faltantes. No modifica el escalado de Windows. Guardá esta evidencia fuera de Git y de OneDrive por los gráficos del piloto externo y las rutas personales. Las imágenes públicas de esos recorridos están en el [informe de 0.26.0](informe-0.26.0.md).

## Diagnóstico

- Si la ventana no abre, conservá la carpeta completa, verificá los requisitos y revisá `%LOCALAPPDATA%\QuantTerminal\inicio.log` si existe.
- Si la compilación indica versiones incompatibles, verificá que usás el Python de `build\desktop`. Evitá mezclar bibliotecas del entorno de investigación.
- pywebview 6.2.1 busca los directorios de cargadores x64, x86 y ARM64 incluso al ejecutar x64. El verificador exige los tres. El producto generado sigue siendo x64.
- Si faltan históricos, usá la demostración sintética o localizá sus carpetas. Los originales externos, las capturas y las preferencias quedan separados del ZIP.
