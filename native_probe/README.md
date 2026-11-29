# Tecmo World Cup '98 — R01: diagnóstico nativo para MODE/CD

**Estado: el diagnóstico arranca desde CD en Mednafen y ejecuta dos rutinas SH-2 originales. El juego completo todavía no arranca.** El objetivo elegido es Saturn con MODE/CD. Esta prueba no requiere cartucho de expansión; la necesidad de RAM adicional para el port completo sigue sin determinarse.

## Qué ejecuta

El programa carga `MATINIT.BIN` y `FLAGSET.BIN` desde el sistema de archivos del CD. Son dos fragmentos completos del programa `epr20819.24` aportado por el usuario, con sus instrucciones y literales originales. La preparación comprueba la identidad del chip y de ambos fragmentos. El diagnóstico vuelve a comprobar tamaños y huellas antes de invocarlos.

La primera rutina crea una matriz identidad de 3 × 4 con números de punto fijo 16.16. La segunda establece el bit `0x8000` de un campo de estado; se prueba con cuatro valores de entrada. Un envoltorio SH-2 conserva el contexto del cargador y usa un pequeño espacio de memoria delimitado. Las rutinas se ejecutan como instrucciones SH-2 sobre la CPU Saturn emulada. El diagnóstico no contiene un intérprete de esas rutinas.

Al arrancar hace dos pasadas automáticas. Cada pasada vuelve a leer los dos archivos desde CD y realiza cinco llamadas: una a la matriz y cuatro al setter de flags. **A** repite la carga y la prueba; **START** solicita volver al reproductor de CD de Saturn. Los controles están implementados con las API del SDK; la captura automática no verifica pulsaciones de un mando físico.

## Resultado observado

En Mednafen 1.32.1, con BIOS USA/EU y sin cartucho de expansión:

- Arranque desde la imagen de CD y salida del emulador con código 0.
- Dos pasadas terminadas, diez llamadas originales en total.
- Última pasada: código 0, máscara de comprobaciones `0x1f`, cinco llamadas completadas.
- Matriz identidad y cuatro resultados de flags correctos, incluyendo sus retornos con extensión de signo.
- GBR, SP y SR restaurados en las cinco llamadas registradas.
- Instrucciones copiadas intactas y todas las zonas de protección de memoria intactas.
- Cuatro lecturas de archivos. Las estadísticas del SDK contabilizan 8.192 bytes de sectores; los datos útiles de las dos parejas suman 364 bytes.

La pantalla se ha contrastado con la memoria real guardada por el emulador. `tools/verify_execution.py` obtiene las direcciones del ELF e inspecciona tanto el informe como la matriz, los bytes de código y las zonas de protección; no se limita a leer el texto «PASS».

También se ha probado un disco separado con un único byte de `MATINIT.BIN` alterado. El cargador devuelve `BAD_FINGERPRINT` (código 3), completa cero llamadas originales y deja intacto el espacio de trabajo. La memoria final registra dos rechazos automáticos. El disco alterado no se incluye como imagen utilizable; se conservan su descripción, informe y captura.

Esto demuestra el camino de arranque de un CD, lectura de archivos y ejecución controlada de esos dos fragmentos. Quedan pendientes el arranque del programa completo, los servicios ST-V, el lector de recursos integrado en el juego, la protección, los gráficos, el audio, los controles de juego y los partidos. No se ha realizado una prueba en Saturn/MODE físico ni una medición del rendimiento del juego.

## Compilar desde el paquete

Ejecutar desde la raíz del paquete, usando Python 3, GNU make y un compilador C del sistema para las pruebas de host. Las rutas siguientes son ejemplos que se sustituyen por los archivos aportados:

```sh
python3 cd_environment/setup_sdk.py \
  --archive /ruta/joengine-2026.7.zip \
  --appimage /ruta/Mednafen.AppImage
python3 -m pip install --target cd_environment/python_deps pycdlib==1.22.0
python3 native_probe/tools/prepare_payloads.py /ruta/twcup98.zip \
  --output native_probe/cd \
  --manifest native_probe/build/payloads.json
python3 cd_environment/build_project.py native_probe
```

La herramienta de preparación también acepta el chip `epr20819.24` directamente. Puede recuperar su registro local completo del ZIP actual aunque falte el directorio final del ZIP. Nunca declara por ello válido el juego entero ni rellena el chip incompleto.

La salida de compilación es `native_probe/game.bin` y `native_probe/game.cue`; también se generan ISO, ELF, mapa de memoria y manifiestos. El disco ya compilado del paquete está en `disc/game.bin` y `disc/game.cue`. Mantener ambos juntos y seleccionar el CUE para la prueba. Los datos y código ejecutables son reproducibles a partir de las mismas entradas; las fechas del sistema de archivos ISO pueden hacer variar el hash de una nueva imagen.

El SDK se extrae sin modificar su código. El adaptador local usa PyCdlib para ISO9660 y las utilidades del SDK para los sectores MODE1/2352. No modifica firmware de MODE ni de la consola.

## Repetir la comprobación en el emulador

FFmpeg, `ffprobe` y `nm` deben estar disponibles para la captura y verificación. Usar un directorio nuevo en cada ejecución para evitar cargar un estado anterior:

```sh
python3 cd_environment/run_headless.py native_probe/game.cue \
  --bios /ruta/mpr-17933.bin \
  --out-dir native_probe/evidence/nueva_prueba \
  --seconds 18
python3 native_probe/tools/verify_execution.py \
  native_probe/evidence/nueva_prueba/emulator_state/mcs/*.mca \
  --output native_probe/evidence/nueva_prueba/verified_execution.json
```

La captura usa vídeo por software y sonido desactivado. El verificador espera exactamente las dos pasadas automáticas; una repetición manual con A cambia los contadores y requiere interpretar esa nueva prueba por separado.

## Pruebas de herramientas

```sh
TWC98_EPR=/ruta/epr20819.24 TWC98_ZIP=/ruta/twcup98.zip \
  python3 -m unittest discover -s native_probe/tests -v
cc -std=c99 -Wall -Wextra -Werror -I native_probe/components \
  native_probe/components/tests/test_checks.c \
  native_probe/components/twc_probe_checks.c -o /tmp/twc98-check-tests
/tmp/twc98-check-tests
python3 -m unittest discover -s cd_analysis -p 'test_*.py' -v
```

Resultados observados: cinco pruebas de preparación, dieciocho comprobaciones del verificador C y seis pruebas del catálogo aprobadas. Las pruebas del catálogo necesitan los chips individuales recuperados en `research_hw/recovered`; esa carpeta de datos de entrada no se incluye en el paquete. El análisis y la recuperación de R00 se conservan para poder recrearla.

## Trabajo que permite el catálogo

`../cd_analysis/README.md` y `reader_abi.json` documentan los lectores originales y las transacciones protegidas. Hay 235 registros: 198 recursos completos dentro de los chips verificados, uno parcial, 35 ausentes y un registro final sin tamaño independiente. Los hashes describen los bytes del cartucho; no prueban que un recurso protegido ya esté descifrado.

Se han identificado las entradas de `TECMO.DAT`, `TITLE_S.BIN` y `TITLE_W.BIN`, sus prefijos claros, sus destinos y las cantidades que el código solicita al dispositivo de protección. Es información suficiente para preparar el siguiente experimento de exportación y compararlo, pero todavía no se ha validado la salida del descifrador. `FBI.DAT`, solicitado por una llamada observada, está completamente en el chip ausente.

## Entrada pendiente

Se necesita una copia completa de **`mpr20824.15`**, o un `twcup98.zip` completo que lo contenga:

| Identidad esperada | Valor |
|---|---|
| Tamaño | 4.194.304 bytes |
| CRC32 | `4cf18a25` |
| SHA-1 | `310961a5f114fea8938a3f514dffd5231e910a5a` |

El ZIP actual mide 7.667.401 bytes y tiene SHA-256 `a187af597c2a5a294565a84c5f1e3a6e0f212b38305eab6eadc210be408ba939`. Le faltan 45.751 bytes del flujo comprimido declarado del último chip, además del final del ZIP. Los otros cuatro chips sí se han recuperado y verificado.

`stvbios.zip` es válido y sirve para investigar el entorno arcade. `segabill.zip` contiene el firmware del panel externo de VERSUS CITY y no completa los datos del juego. La procedencia y las pruebas están detalladas en los informes del paquete.
